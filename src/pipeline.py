"""
Core Integrated Pipeline with Physics & Cloud Streaming (Days 18-29).
Combines Video Ingestion -> Object Detection (YOLOv8) -> Multi-Object Tracking (DeepSORT)
-> Spatial Calibration (Homography Matrix) -> Physics Engine (Speed & Queue Estimation)
-> Cloud Streaming (Google Cloud Pub/Sub with resilient local fallback) -> BEV Mini-Map.
"""

from __future__ import annotations
import os
import time
import yaml
import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple

from src.ingest import VideoIngestion, generate_synthetic_traffic_video
from src.detect import TrafficDetector
from src.tracker import TrafficTracker
from src.calibration import HomographyTransformer
from src.physics import SpeedEstimator, QueueEstimator, IncidentDetector
from src.cloud_publisher import PubSubTelemetryPublisher
from src.schema import DetectionRecord, FrameTelemetry
from src.utils.logger import setup_logger
from src.bev_visualizer import BEVVisualizer

logger = setup_logger("pipeline")

PALETTE = [
    (230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200),
    (245, 130, 48), (145, 30, 180), (70, 240, 240), (240, 50, 230),
    (210, 245, 60), (250, 190, 212), (0, 128, 128), (220, 190, 255)
]


class CCTVAnalyticsPipeline:
    """
    Complete end-to-end Smart City CCTV analytics pipeline.
    """

    def __init__(
        self,
        detector: TrafficDetector,
        tracker: TrafficTracker,
        calibrator: HomographyTransformer,
        speed_estimator: SpeedEstimator,
        queue_estimator: QueueEstimator,
        publisher: Optional[PubSubTelemetryPublisher] = None,
        config: Optional[Dict] = None,
        incident_detector: Optional[IncidentDetector] = None
    ):
        self.detector = detector
        self.tracker = tracker
        self.calibrator = calibrator
        self.speed_estimator = speed_estimator
        self.queue_estimator = queue_estimator
        self.incident_detector = incident_detector or IncidentDetector()
        self.publisher = publisher
        self.config = config or {}
        # Initialize BEV visualizer
        self.bev_visualizer = BEVVisualizer(calibrator)

    @classmethod
    def from_config(cls, config_path: str = "configs/config.yaml") -> CCTVAnalyticsPipeline:
        """Instantiates all components from a unified YAML configuration."""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Configuration file not found: {config_path}")

        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        # 1. Detector
        detector = TrafficDetector.from_config(config_path)

        # 2. Tracker
        tr_cfg = cfg.get("tracker", {})
        tracker = TrafficTracker(
            max_age=int(tr_cfg.get("max_age", 30)),
            n_init=int(tr_cfg.get("n_init", 3)),
            nms_max_overlap=float(tr_cfg.get("nms_max_overlap", 1.0)),
            max_cosine_distance=float(tr_cfg.get("max_cosine_distance", 0.3)),
            nn_budget=int(tr_cfg.get("nn_budget", 100))
        )

        # 3. Spatial Calibration
        calib_cfg = cfg.get("calibration", {})
        src_points = calib_cfg.get("src_points", [
            [180.0, 100.0], [460.0, 100.0], [580.0, 440.0], [60.0, 440.0]
        ])
        dst_points = calib_cfg.get("dst_points", [
            [0.0, 0.0], [7.0, 0.0], [7.0, 30.0], [0.0, 30.0]
        ])
        calibrator = HomographyTransformer(src_points, dst_points)

        # 4. Physics Engine
        phys_cfg = cfg.get("physics", {})
        spd_cfg = phys_cfg.get("speed", {})
        speed_estimator = SpeedEstimator(
            min_window_frames=int(spd_cfg.get("min_window_frames", 3)),
            max_window_frames=int(spd_cfg.get("max_window_frames", 10)),
            ema_alpha=float(spd_cfg.get("ema_alpha", 0.35)),
            max_speed_kmh=float(spd_cfg.get("max_speed_kmh", 160.0))
        )

        q_cfg = phys_cfg.get("queue", {})
        q_zone = q_cfg.get("zone_polygon_meters")
        if q_zone:
            q_zone = [tuple(p) for p in q_zone]
        queue_estimator = QueueEstimator(
            zone_polygon_meters=q_zone,
            speed_threshold_kmh=float(q_cfg.get("speed_threshold_kmh", 5.0)),
            moderate_threshold=int(q_cfg.get("moderate_threshold", 2)),
            high_threshold=int(q_cfg.get("high_threshold", 4))
        )

        # 4b. Incident Detection Engine
        incident_cfg = phys_cfg.get("incident", {})
        incident_detector = IncidentDetector(
            ttc_threshold_seconds=float(incident_cfg.get("ttc_threshold_seconds", 1.5)),
            stalled_speed_threshold_kmh=float(incident_cfg.get("stalled_speed_threshold_kmh", 3.0)),
            stalled_time_threshold_seconds=float(incident_cfg.get("stalled_time_threshold_seconds", 3.0)),
            deceleration_threshold_mps2=float(incident_cfg.get("deceleration_threshold_mps2", 4.0)),
            idling_emission_rate_gps=float(incident_cfg.get("idling_emission_rate_gps", 0.5)),
            congestion_emission_factor=float(incident_cfg.get("congestion_emission_factor", 2.0))
        )

        # 5. Cloud Publisher
        cloud_cfg = cfg.get("cloud", {})
        publisher = None
        if cloud_cfg.get("enabled", True):
            publisher = PubSubTelemetryPublisher(
                project_id=cloud_cfg.get("project_id"),
                topic_id=cloud_cfg.get("topic_id", "cctv-traffic-telemetry"),
                local_fallback_path=cloud_cfg.get("local_stream_path", "data/output/telemetry_stream.jsonl")
            )

        return cls(
            detector,
            tracker,
            calibrator,
            speed_estimator,
            queue_estimator,
            publisher,
            cfg,
            incident_detector=incident_detector
        )

    def process_frame(self, frame_id: int, frame: np.ndarray, timestamp: Optional[float] = None) -> FrameTelemetry:
        """
        Processes a single frame:
        Inference -> Tracking -> Homography -> Speed (EMA) -> Queue Evaluation -> Cloud Publish.
        """
        start_time = time.perf_counter()
        now = timestamp or time.time()

        # Step 1: Object Detection (YOLOv8)
        raw_telemetry = self.detector.detect_frame(frame_id, frame)

        # Step 2: Multi-Object Tracking (DeepSORT)
        tracked_records = self.tracker.update(raw_telemetry.detections, frame, frame_id)

        # Step 3: Spatial Calibration (Homography Matrix)
        max_x_m = float(np.max(self.calibrator.dst_points[:, 0]))
        max_y_m = float(np.max(self.calibrator.dst_points[:, 1]))
        speeds: List[float] = []
        for record in tracked_records:
            bbox = record.bbox
            foot_x = (bbox.x1 + bbox.x2) / 2.0
            foot_y = bbox.y2
            world_coords = self.calibrator.transform_point(foot_x, foot_y)
            record.world_coords = world_coords

            # Step 4: Speed Calculation with EMA Smoothing (Days 21-22)
            # Only compute calibrated speed when the vehicle is within/near the calibrated roadway
            wx, wy = world_coords
            in_calibrated_corridor = (-1.5 <= wx <= max_x_m + 1.5) and (-2.0 <= wy <= max_y_m + 5.0)
            if record.track_id is not None and in_calibrated_corridor:
                spd = self.speed_estimator.update_speed(record.track_id, world_coords, now)
                if len(self.speed_estimator.position_history[record.track_id]) >= self.speed_estimator.min_window_frames:
                    record.speed_kmh = spd
                    if spd > 0.0:
                        speeds.append(spd)

        # Step 5: Queue Length & Congestion Evaluation (Day 23)
        queue_count, congestion = self.queue_estimator.evaluate(tracked_records)
        avg_speed = round(float(np.mean(speeds)), 1) if speeds else 0.0

        # Step 5b: Incident Detection (Highway Safety)
        incident_results = self.incident_detector.evaluate(tracked_records, frame_id)

        # Memory Cleanup (Day 29 - bounded memory audit)
        active_ids = [r.track_id for r in tracked_records if r.track_id is not None]
        self.speed_estimator.prune(active_ids)

        latency = time.perf_counter() - start_time
        fps = round(1.0 / latency, 2) if latency > 0 else 0.0

        telemetry = FrameTelemetry(
            frame_id=frame_id,
            timestamp=now,
            fps=fps,
            detection_count=len(tracked_records),
            avg_speed_kmh=avg_speed,
            queue_length=queue_count,
            congestion_level=congestion,
            detections=tracked_records,
            incident_alerts=incident_results.get('incidents', []),
            co2_excess_g=incident_results.get('co2_excess_g', 0.0)
        )

        # Step 6: Cloud Streaming Publish (Days 24-27)
        if self.publisher:
            self.publisher.publish(telemetry)

        return telemetry

    def render_bev_minimap(
        self,
        detections: List[DetectionRecord],
        map_w: int = 180,
        map_h: int = 220
    ) -> np.ndarray:
        """
        Renders a top-down Bird's-Eye View (BEV) radar mini-map with real-world queue zone overlay.
        """
        minimap = np.full((map_h, map_w, 3), 30, dtype=np.uint8)

        max_x_m = float(np.max(self.calibrator.dst_points[:, 0]))
        max_y_m = float(np.max(self.calibrator.dst_points[:, 1]))

        # 1. Draw Queue Zone polygon in BEV (Gold box)
        q_poly = self.queue_estimator.zone_polygon_meters
        q_pts = []
        for qx, qy in q_poly:
            px = int(10 + np.clip(qx / max_x_m, 0.0, 1.0) * (map_w - 20))
            py = int(10 + np.clip(qy / max_y_m, 0.0, 1.0) * (map_h - 20))
            q_pts.append([px, py])
        cv2.polylines(minimap, [np.array(q_pts, dtype=np.int32)], isClosed=True, color=(0, 215, 255), thickness=1)

        # 2. Road boundaries, center lane, and title
        cv2.rectangle(minimap, (10, 10), (map_w - 10, map_h - 10), (80, 80, 80), 1)
        cv2.line(minimap, (map_w // 2, 10), (map_w // 2, map_h - 10), (0, 200, 200), 1)
        cv2.putText(minimap, "TOP-DOWN BEV", (15, map_h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (150, 150, 150), 1)

        # 3. Plot only vehicles inside the calibrated BEV bounds (avoids edge pile-up)
        for det in detections:
            if not det.world_coords or det.track_id is None:
                continue
            wx, wy = det.world_coords
            if not (0.0 <= wx <= max_x_m and 0.0 <= wy <= max_y_m):
                continue
            px = int(10 + (wx / max_x_m) * (map_w - 20))
            py = int(10 + (wy / max_y_m) * (map_h - 20))

            color = (0, 0, 255) if det.is_queued else PALETTE[det.track_id % len(PALETTE)]
            cv2.circle(minimap, (px, py), 4, color, -1)
            cv2.putText(minimap, str(det.track_id), (px + 5, py + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (235, 235, 235), 1)

        return minimap

    def annotate_frame(
        self,
        frame: np.ndarray,
        telemetry: FrameTelemetry,
        show_calibration: Optional[bool] = None,
        show_queue: Optional[bool] = None
    ) -> np.ndarray:
        """
        Draws bounding boxes, motion trails, speed badges, queue zone, and BEV mini-map.
        """
        annotated = frame.copy()
        h, w = annotated.shape[:2]

        calib_cfg = self.config.get("calibration", {})
        draw_calib = show_calibration if show_calibration is not None else calib_cfg.get("show_calibration_lines", True)
        draw_q = show_queue if show_queue is not None else calib_cfg.get("show_queue_zone", True)

        # 1. Draw Homography Calibration Polygon
        calibration_drew_successfully = False
        if draw_calib:
            try:
                self.calibrator.draw_calibration_zone(annotated)
                calibration_drew_successfully = True
            except Exception as e:
                # Draw error indicator: red dot if calibration drawing fails
                cv2.circle(annotated, (15, 35), 5, (0, 0, 255), -1)
                cv2.putText(annotated, "CAL_ERR", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 255), 1)

        # 2. Draw Projected Queue Zone on Camera Plane
        queue_drew_successfully = False
        if draw_q:
            q_poly = self.queue_estimator.zone_polygon_meters
            if not q_poly or len(q_poly) == 0:
                # Draw error indicator: red dot if queue zone polygon is empty
                cv2.circle(annotated, (15, 15), 5, (0, 0, 255), -1)
                cv2.putText(annotated, "QZ ERR", (20, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 255), 1)
            else:
                from src.calibration import clip_polygon_to_frame
                cam_q_pts = []
                for wx, wy in q_poly:
                    u, v = self.calibrator.inverse_transform_point(wx, wy)
                    cam_q_pts.append([int(u), int(v)])
                clipped_q = clip_polygon_to_frame(cam_q_pts, w, h)
                if len(clipped_q) > 0:
                    cv2.polylines(annotated, [clipped_q], isClosed=True, color=(0, 255, 0), thickness=3)
                    top_pt = min(clipped_q, key=lambda p: (p[1], p[0]))
                    cv2.putText(annotated, "QUEUE ZONE", (int(top_pt[0]) + 8, int(top_pt[1]) + 18),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2, cv2.LINE_AA)
                    queue_drew_successfully = True
                else:
                    # Draw error indicator: red dot if queue zone clipped to nothing
                    cv2.circle(annotated, (15, 15), 5, (0, 0, 255), -1)
                    cv2.putText(annotated, "QZ CLIP", (20, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 255), 1)

        # Draw queue zone status indicator in top-left if drawing was attempted but failed
        if draw_q and not queue_drew_successfully:
            # Already drew error indicators above, but ensure visibility
            pass

        # Draw calibration zone status indicator in top-left if drawing was attempted but failed
        if draw_calib and not calibration_drew_successfully:
            # Already drew error indicators above, but ensure visibility
            pass

        # 3. Draw Tracked Detections with Clutter-Free HUD Styling
        for det in telemetry.detections:
            if det.track_id is None:
                continue

            x1, y1, x2, y2 = map(int, det.bbox.to_xyxy())
            box_w = x2 - x1

            # Determine if vehicle is in the calibrated zone and large enough for a label
            is_foreground = (det.speed_kmh is not None) and (box_w >= 26) and (y2 >= 80)

            # Speed status color
            if det.is_queued:
                box_color = (0, 0, 255)  # Red: Stopped / Queued
                status_tag = " [Q]"
            elif is_foreground and det.speed_kmh and det.speed_kmh < 15.0:
                box_color = (0, 215, 255)  # Yellow: Slow / Crawling
                status_tag = ""
            else:
                box_color = (0, 230, 118)  # Clean Emerald Green: Flowing
                status_tag = ""

            if not is_foreground:
                # Distant background vehicle: thin subtle box only (no overlapping text banner or long trail)
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 180, 90), 1)
                continue

            cv2.rectangle(annotated, (x1, y1), (x2, y2), box_color, 2)

            # Short, jump-filtered motion trajectory trail (last 7 points)
            trail = self.tracker.get_trajectory(det.track_id)[-7:]
            if len(trail) > 1:
                for p1, p2 in zip(trail[:-1], trail[1:]):
                    if (p2[0] - p1[0]) ** 2 + (p2[1] - p1[1]) ** 2 <= 60 ** 2:
                        cv2.line(annotated, (int(p1[0]), int(p1[1])), (int(p2[0]), int(p2[1])), box_color, 2)

            # Compact semi-transparent speed pill
            spd_str = f" {det.speed_kmh:.0f}km/h" if (det.speed_kmh and det.speed_kmh > 0.0) else ""
            label = f"[{det.class_name}]#{det.track_id}{spd_str}{status_tag}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.36, 1)

            bx1 = max(0, x1)
            by1 = max(0, y1 - th - 8)
            bx2 = min(w, bx1 + tw + 8)
            by2 = max(th + 8, y1)

            roi = annotated[by1:by2, bx1:bx2]
            if roi.size > 0:
                dark_bg = np.full_like(roi, 20)
                cv2.addWeighted(dark_bg, 0.72, roi, 0.28, 0, roi)
                annotated[by1:by2, bx1:bx2] = roi

            cv2.rectangle(annotated, (bx1, by1), (bx2, by2), box_color, 1)
            cv2.putText(annotated, label, (bx1 + 4, by2 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.36, box_color, 1, cv2.LINE_AA)

        # 4. Telemetry Header Banner
        header = (
            f"Frame: {telemetry.frame_id:04d} | "
            f"FPS: {telemetry.fps:.1f} | "
            f"Active: {telemetry.detection_count} | "
            f"Avg Speed: {telemetry.avg_speed_kmh:.1f} km/h | "
            f"Queue: {telemetry.queue_length} ({telemetry.congestion_level})"
        )
        (hw, _), _ = cv2.getTextSize(header, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
        cv2.rectangle(annotated, (10, 10), (min(w - 200, hw + 26), 42), (15, 15, 15), -1)
        cv2.putText(annotated, header, (16, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 255), 1, cv2.LINE_AA)

        # 5. Overlay BEV Mini-Map (Top Right)
        h, w = annotated.shape[:2]
        minimap = self.render_bev_minimap(telemetry.detections)
        mh, mw = minimap.shape[:2]
        annotated[10:10 + mh, w - mw - 10:w - 10] = minimap
        cv2.rectangle(annotated, (w - mw - 10, 10), (w - 10, 10 + mh), (255, 255, 255), 1)

        return annotated


def convert_to_h264(video_path: str) -> None:
    """Converts output video to H.264 so it can be played in any browser."""
    try:
        import imageio_ffmpeg
        import subprocess
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        tmp_h264 = video_path.replace(".mp4", "_h264.mp4")
        cmd = [
            ffmpeg_exe, "-y", "-i", video_path,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
            tmp_h264
        ]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0 and os.path.exists(tmp_h264):
            os.replace(tmp_h264, video_path)
            logger.info(f"Video converted to browser-compatible H.264: {video_path}")
    except Exception as e:
        logger.warning(f"H.264 conversion skipped: {e}")


def render_video_with_overlays(
    base_video_path: str = "data/output/base_pipeline_traffic.mp4",
    output_video_path: str = "data/output/full_pipeline_traffic.mp4",
    config_path: str = "configs/config.yaml",
    show_calibration: bool = True,
    show_queue: bool = True
) -> Optional[str]:
    """
    Renders the processed video with the requested Calibration Trapezoid and Queue Zone
    overlay settings without needing to re-run YOLOv8/DeepSORT inference.
    """
    if not os.path.exists(base_video_path):
        return output_video_path if os.path.exists(output_video_path) else None

    if not show_calibration and not show_queue:
        import shutil
        if os.path.abspath(base_video_path) != os.path.abspath(output_video_path):
            shutil.copy2(base_video_path, output_video_path)
        return output_video_path

    from src.calibration import clip_polygon_to_frame
    with open(config_path, "r") as f:
        cfg = yaml.safe_load(f)

    calib_cfg = cfg.get("calibration", {})
    src_points = calib_cfg.get("src_points", [
        [180.0, 100.0], [460.0, 100.0], [580.0, 440.0], [60.0, 440.0]
    ])
    dst_points = calib_cfg.get("dst_points", [
        [0.0, 0.0], [7.0, 0.0], [7.0, 30.0], [0.0, 30.0]
    ])
    calibrator = HomographyTransformer(src_points, dst_points)

    q_poly = cfg.get("physics", {}).get("queue", {}).get("zone_polygon_meters", [
        [0.0, 15.0], [7.0, 15.0], [7.0, 30.0], [0.0, 30.0]
    ])

    cap = cv2.VideoCapture(base_video_path)
    if not cap.isOpened():
        return None

    fps = cap.get(cv2.CAP_PROP_FPS) or 12.5
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    cam_q_pts = [list(calibrator.inverse_transform_point(wx, wy)) for wx, wy in q_poly]
    clipped_q = clip_polygon_to_frame(cam_q_pts, w, h)

    os.makedirs(os.path.dirname(output_video_path), exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    writer = cv2.VideoWriter(output_video_path, fourcc, fps, (w, h))

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Preserve HUD banner and top-right BEV minimap so overlays stay underneath them
        minimap_roi = frame[10:232, max(0, w - 192):w - 8].copy()

        if show_calibration:
            calibrator.draw_calibration_zone(frame)

        if show_queue and len(clipped_q) > 0:
            cv2.polylines(frame, [clipped_q], isClosed=True, color=(0, 165, 255), thickness=2)
            top_pt = min(clipped_q, key=lambda p: (p[1], p[0]))
            cv2.putText(frame, "QUEUE ZONE", (int(top_pt[0]) + 8, int(top_pt[1]) + 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 165, 255), 1, cv2.LINE_AA)

        frame[10:232, max(0, w - 192):w - 8] = minimap_roi
        writer.write(frame)

    cap.release()
    writer.release()
    convert_to_h264(output_video_path)
    return output_video_path


def run_full_pipeline(
    source_video: str,
    output_video: Optional[str] = "data/output/full_pipeline_traffic.mp4",
    config_path: str = "configs/config.yaml",
    max_frames: Optional[int] = None,
    stride: Optional[int] = None,
    rotation: Optional[int] = None,
    show_calibration: Optional[bool] = None,
    show_queue: Optional[bool] = None
) -> List[FrameTelemetry]:
    """Runs end-to-end CCTV analytics pipeline with Physics & Streaming."""
    if not os.path.exists(source_video):
        logger.warning(f"Video {source_video} not found. Creating synthetic traffic video...")
        generate_synthetic_traffic_video(source_video)

    pipeline = CCTVAnalyticsPipeline.from_config(config_path)
    telemetry_history: List[FrameTelemetry] = []
    frame_stride = stride or int(pipeline.config.get("video", {}).get("frame_stride", 1))
    rot = rotation if rotation is not None else int(pipeline.config.get("video", {}).get("rotation", 0))

    base_video_path = "data/output/base_pipeline_traffic.mp4"

    with VideoIngestion(source_video, rotation=rot) as stream:
        writer: Optional[cv2.VideoWriter] = None
        base_writer: Optional[cv2.VideoWriter] = None
        if output_video:
            os.makedirs(os.path.dirname(output_video), exist_ok=True)
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            writer = cv2.VideoWriter(output_video, fourcc, stream.fps / frame_stride, (stream.width, stream.height))
            base_writer = cv2.VideoWriter(base_video_path, fourcc, stream.fps / frame_stride, (stream.width, stream.height))

        logger.info(f"Processing stream with Physics & Cloud Streaming: {source_video} (Stride={frame_stride}, Rot={rot}°)...")

        frame_interval_sec = (1.0 / stream.fps) * frame_stride
        simulated_time = time.time()

        for frame_id, frame in stream.stream_frames():
            if max_frames and frame_id >= max_frames:
                break

            if frame_id % frame_stride != 0:
                continue

            telemetry = pipeline.process_frame(frame_id, frame, timestamp=simulated_time)
            telemetry_history.append(telemetry)
            simulated_time += frame_interval_sec

            if frame_id % 30 == 0:
                logger.info(
                    f"Frame {frame_id:04d} | FPS: {telemetry.fps:.1f} | "
                    f"Active: {telemetry.detection_count} | "
                    f"Avg Speed: {telemetry.avg_speed_kmh:.1f} km/h | "
                    f"Queue: {telemetry.queue_length} ({telemetry.congestion_level})"
                )

            annotated = pipeline.annotate_frame(
                frame,
                telemetry,
                show_calibration=show_calibration,
                show_queue=show_queue
            )
            base_annotated = pipeline.annotate_frame(
                frame,
                telemetry,
                show_calibration=False,
                show_queue=False
            )
            if frame_id % 5 == 0:
                cv2.imwrite("data/output/latest_frame.jpg", annotated)
                cv2.imwrite("data/output/latest_clean_frame.jpg", frame)

            if writer:
                writer.write(annotated)
            if base_writer:
                base_writer.write(base_annotated)

        if writer:
            writer.release()
            logger.info(f"Annotated video saved to: {output_video}")
            convert_to_h264(output_video)
        if base_writer:
            base_writer.release()
            convert_to_h264(base_video_path)
            # Clear cached overlay variants so they regenerate from the new base video
            for c_flag in (0, 1):
                for q_flag in (0, 1):
                    variant = f"data/output/video_calib_{c_flag}_queue_{q_flag}.mp4"
                    if os.path.exists(variant):
                        try:
                            os.remove(variant)
                        except OSError:
                            pass

        if pipeline.publisher:
            pipeline.publisher.flush()

    return telemetry_history


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run complete CCTV analytics pipeline.")
    parser.add_argument("--source", type=str, default="data/raw/serbia.mp4")
    parser.add_argument("--output", type=str, default="data/output/full_pipeline_traffic.mp4")
    parser.add_argument("--config", type=str, default="configs/config.yaml")
    parser.add_argument("--max-frames", type=int, default=None, help="Max frames to process (leave blank for entire video)")
    parser.add_argument("--stride", type=int, default=None, help="Frame stride: 1=all frames, 2=2x speed, 3=3x speed")
    parser.add_argument("--rotation", type=int, default=None, help="Rotation in degrees (0, 90, 180, 270)")
    parser.add_argument("--show-calibration", dest="show_calibration", action="store_true", default=None, help="Force enable calibration trapezoid overlay")
    parser.add_argument("--no-calibration", dest="show_calibration", action="store_false", help="Hide calibration trapezoid overlay")
    parser.add_argument("--show-queue", dest="show_queue", action="store_true", default=None, help="Force enable queue zone box overlay")
    parser.add_argument("--no-queue", dest="show_queue", action="store_false", help="Hide queue zone box overlay")
    args = parser.parse_args()

    run_full_pipeline(
        source_video=args.source,
        output_video=args.output,
        config_path=args.config,
        max_frames=args.max_frames,
        stride=args.stride,
        rotation=args.rotation,
        show_calibration=args.show_calibration,
        show_queue=args.show_queue
    )
