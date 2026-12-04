import os
import sys
import time
sys.path.insert(0, 'd:/Local Disk D_10620261653/TRAFFIC')

import cv2
import numpy as np
import yaml
from src.ingest import VideoIngestion
from src.detect import TrafficDetector
from src.tracker import TrafficTracker
from src.calibration import HomographyTransformer
from src.physics import SpeedEstimator, QueueEstimator, IncidentDetector
from src.schema import DetectionRecord, FrameTelemetry
from src.bev_visualizer import BEVVisualizer

# Load config
config_path = 'd:/Local Disk D_10620261653/TRAFFIC/configs/config.yaml'
with open(config_path, 'r') as f:
    cfg = yaml.safe_load(f)

# Initialize components (similar to pipeline)
detector = TrafficDetector.from_config(config_path)
tr_cfg = cfg.get('tracker', {})
tracker = TrafficTracker(
    max_age=int(tr_cfg.get('max_age', 30)),
    n_init=int(tr_cfg.get('n_init', 3)),
    nms_max_overlap=float(tr_cfg.get('nms_max_overlap', 1.0)),
    max_cosine_distance=float(tr_cfg.get('max_cosine_distance', 0.3)),
    nn_budget=int(tr_cfg.get('nn_budget', 100))
)

calib_cfg = cfg.get('calibration', {})
src_points = calib_cfg.get('src_points', [[180.0, 100.0], [460.0, 100.0], [580.0, 440.0], [60.0, 440.0]])
dst_points = calib_cfg.get('dst_points', [[0.0, 0.0], [7.0, 0.0], [7.0, 30.0], [0.0, 30.0]])
calibrator = HomographyTransformer(src_points, dst_points)

phys_cfg = cfg.get('physics', {})
spd_cfg = phys_cfg.get('speed', {})
speed_estimator = SpeedEstimator(
    min_window_frames=int(spd_cfg.get('min_window_frames', 3)),
    max_window_frames=int(spd_cfg.get('max_window_frames', 10)),
    ema_alpha=float(spd_cfg.get('ema_alpha', 0.35)),
    max_speed_kmh=float(spd_cfg.get('max_speed_kmh', 160.0))
)

q_cfg = phys_cfg.get('queue', {})
q_zone = q_cfg.get('zone_polygon_meters')
if q_zone:
    q_zone = [tuple(p) for p in q_zone]
queue_estimator = QueueEstimator(
    zone_polygon_meters=q_zone,
    speed_threshold_kmh=float(q_cfg.get('speed_threshold_kmh', 5.0)),
    moderate_threshold=int(q_cfg.get('moderate_threshold', 2)),
    high_threshold=int(q_cfg.get('high_threshold', 4))
)

incident_cfg = phys_cfg.get('incident', {})
incident_detector = IncidentDetector(
    ttc_threshold_seconds=float(incident_cfg.get('ttc_threshold_seconds', 1.5)),
    stalled_speed_threshold_kmh=float(incident_cfg.get('stalled_speed_threshold_kmh', 3.0)),
    stalled_time_threshold_seconds=float(incident_cfg.get('stalled_time_threshold_seconds', 3.0)),
    deceleration_threshold_mps2=float(incident_cfg.get('deceleration_threshold_mps2', 4.0)),
    idling_emission_rate_gps=float(incident_cfg.get('idling_emission_rate_gps', 0.5)),
    congestion_emission_factor=float(incident_cfg.get('congestion_emission_factor', 2.0))
)

# Create a simple pipeline-like class for testing
class TestPipeline:
    def __init__(self):
        self.detector = detector
        self.tracker = tracker
        self.calibrator = calibrator
        self.speed_estimator = speed_estimator
        self.queue_estimator = queue_estimator
        self.incident_detector = incident_detector
        self.bev_visualizer = BEVVisualizer(calibrator)

    def annotate_frame(self, frame, telemetry, show_calibration=None, show_queue=None):
        # Simplified version of the annotate_frame function for testing
        annotated = frame.copy()
        h, w = annotated.shape[:2]

        calib_cfg = {'show_calibration_lines': True, 'show_queue_zone': True}  # Defaults
        draw_calib = show_calibration if show_calibration is not None else calib_cfg.get('show_calibration_lines', True)
        draw_q = show_queue if show_queue is not None else calib_cfg.get('show_queue_zone', True)

        # 1. Draw Homography Calibration Polygon
        if draw_calib:
            try:
                self.calibrator.draw_calibration_zone(annotated)
            except Exception:
                pass

        # 2. Draw Projected Queue Zone on Camera Plane
        if draw_q:
            q_poly = self.queue_estimator.zone_polygon_meters
            if q_poly and len(q_poly) > 0:
                from src.calibration import clip_polygon_to_frame
                cam_q_pts = []
                for wx, wy in q_poly:
                    u, v = self.calibrator.inverse_transform_point(wx, wy)
                    cam_q_pts.append([int(u), int(v)])
                # Simple clipping - just check if points are within frame
                valid_pts = []
                for pt in cam_q_pts:
                    if 0 <= pt[0] < w and 0 <= pt[1] < h:
                        valid_pts.append(pt)
                if len(valid_pts) > 0:
                    pts_array = np.array(valid_pts, dtype=np.int32)
                    cv2.polylines(annotated, [pts_array], isClosed=True, color=(0, 255, 0), thickness=3)

        # 3. Draw Tracked Detections (simplified - just draw boxes if any)
        for det in telemetry.detections:
            if det.track_id is None:
                continue
            x1, y1, x2, y2 = map(int, det.bbox.to_xyxy())
            # Simple coloring
            color = (0, 255, 0)  # Green for all
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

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
        minimap = self.bev_visualizer.render_bev_minimap(telemetry.detections, map_w=180, map_h=220)
        mh, mw = minimap.shape[:2]
        annotated[10:10 + mh, w - mw - 10:w - 10] = minimap
        cv2.rectangle(annotated, (w - mw - 10, 10), (w - 10, 10 + mh), (255, 255, 255), 1)

        return annotated

# Test with a frame from the video
source_video = 'd:/Local Disk D_10620261653/TRAFFIC/data/raw/serbia.mp4'
pipeline = TestPipeline()

with VideoIngestion(source_video, rotation=180) as stream:
    for frame_id, frame in stream.stream_frames():
        if frame_id >= 30:  # Just check first 30 frames
            break

        # Process frame to get telemetry (simplified)
        raw_telemetry = detector.detect_frame(frame_id, frame)
        tracked_records = tracker.update(raw_telemetry.detections, frame, frame_id)

        # Simple telemetry (without full physics for speed)
        max_x_m = float(np.max(calibrator.dst_points[:, 0]))
        max_y_m = float(np.max(calibrator.dst_points[:, 1]))
        speeds = []
        world_coords_list = []
        for record in tracked_records:
            bbox = record.bbox
            foot_x = (bbox.x1 + bbox.x2) / 2.0
            foot_y = bbox.y2
            world_coords = calibrator.transform_point(foot_x, foot_y)
            world_coords_list.append(world_coords)
            record.world_coords = world_coords

            wx, wy = world_coords
            in_calibrated_corridor = (-1.5 <= wx <= max_x_m + 1.5) and (-2.0 <= wy <= max_y_m + 5.0)
            if record.track_id is not None and in_calibrated_corridor:
                # Just use a dummy speed for testing
                spd = 25.0
                if spd > 0.0:
                    speeds.append(spd)

        avg_speed = round(float(np.mean(speeds)), 1) if speeds else 0.0
        queue_count = 0  # Simplified
        congestion = 'LOW'

        telemetry = FrameTelemetry(
            frame_id=frame_id,
            timestamp=time.time(),  # Use current time
            fps=stream.fps,
            detection_count=len(tracked_records),
            avg_speed_kmh=avg_speed,
            queue_length=queue_count,
            congestion_level=congestion,
            detections=tracked_records,
            incident_alerts=[],
            co2_excess_g=0.0
        )

        # Generate annotated frame with overlays OFF (like base video)
        annotated_off = pipeline.annotate_frame(frame, telemetry, show_calibration=False, show_queue=False)

        # Generate annotated frame with overlays ON (like full video when checkboxes ON)
        annotated_on = pipeline.annotate_frame(frame, telemetry, show_calibration=True, show_queue=True)

        # Save first frame for inspection
        if frame_id == 0:
            cv2.imwrite('d:/Local Disk D_10620261653/TRAFFIC/data/output/test_base_annotated.jpg', annotated_off)
            cv2.imwrite('d:/Local Disk D_10620261653/TRAFFIC/data/output/test_overlay_annotated.jpg', annotated_on)

            # Also save the raw frame for comparison
            cv2.imwrite('d:/Local Disk D_10620261653/TRAFFIC/data/output/test_raw_frame.jpg', frame)

            print('Saved test frames:')
            print('  test_raw_frame.jpg - raw rotated frame from video')
            print('  test_base_annotated.jpg - with overlays OFF (like base video/live view)')
            print('  test_overlay_annotated.jpg - with overlays ON (like full video when checkboxes ON)')
            break

print('Done.')