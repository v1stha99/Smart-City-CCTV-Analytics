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
from src.schema import DetectionRecord, FrameTelemetry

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

# Create a simple test class
class TestPipeline:
    def __init__(self):
        self.detector = detector
        self.tracker = tracker
        self.calibrator = calibrator

    def annotate_frame_simple(self, frame, telemetry, show_calibration=None, show_queue=None):
        # Very simplified version - just draws basic elements
        annotated = frame.copy()
        h, w = annotated.shape[:2]

        # Defaults for overlay settings
        draw_calib = show_calibration if show_calibration is not None else True
        draw_q = show_queue if show_queue is not None else True

        # 1. Draw Homography Calibration Polygon (simplified)
        if draw_calib:
            try:
                # Just draw a rectangle as placeholder
                cv2.rectangle(annotated, (50, 50), (200, 200), (0, 255, 255), 2)
                cv2.putText(annotated, "CALIB", (55, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            except Exception:
                pass

        # 2. Draw Projected Queue Zone (simplified)
        if draw_q:
            try:
                # Just draw a rectangle as placeholder
                cv2.rectangle(annotated, (w-200, 50), (w-50, 200), (0, 165, 255), 2)
                cv2.putText(annotated, "QUEUE", (w-195, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 1)
            except Exception:
                pass

        # 3. Draw Tracked Detections (simplified - just draw boxes if any)
        for det in telemetry.detections:
            if det.track_id is None:
                continue
            x1, y1, x2, y2 = map(int, det.bbox.to_xyxy())
            # Simple coloring - green for all
            color = (0, 255, 0)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            cv2.putText(annotated, f"ID:{det.track_id}", (x1, y1-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        # 4. Simple Telemetry Header
        header = (
            f"Frm: {telemetry.frame_id} | "
            f"Det: {telemetry.detection_count} | "
            f"Spd: {telemetry.avg_speed_kmh:.1f} | "
            f"Q: {telemetry.queue_length}"
        )
        cv2.rectangle(annotated, (10, 10), (300, 40), (0, 0, 0), -1)
        cv2.putText(annotated, header, (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)

        return annotated

# Test with a frame from the video
source_video = 'd:/Local Disk D_10620261653/TRAFFIC/data/raw/serbia.mp4'
pipeline = TestPipeline()

with VideoIngestion(source_video, rotation=180) as stream:
    for frame_id, frame in stream.stream_frames():
        if frame_id >= 10:  # Just check first 10 frames
            break

        # Process frame to get telemetry (simplified)
        raw_telemetry = detector.detect_frame(frame_id, frame)
        tracked_records = tracker.update(raw_telemetry.detections, frame, frame_id)

        # Simple telemetry
        telemetry = FrameTelemetry(
            frame_id=frame_id,
            timestamp=time.time(),
            fps=stream.fps,
            detection_count=len(tracked_records),
            avg_speed_kmh=0.0,  # Simplified
            queue_length=0,     # Simplified
            congestion_level='LOW',
            detections=tracked_records,
            incident_alerts=[],
            co2_excess_g=0.0
        )

        # Generate annotated frame with overlays OFF
        annotated_off = pipeline.annotate_frame_simple(frame, telemetry, show_calibration=False, show_queue=False)

        # Generate annotated frame with overlays ON
        annotated_on = pipeline.annotate_frame_simple(frame, telemetry, show_calibration=True, show_queue=True)

        # Save first frame for inspection
        if frame_id == 0:
            cv2.imwrite('d:/Local Disk D_10620261653/TRAFFIC/data/output/test_base_simple.jpg', annotated_off)
            cv2.imwrite('d:/Local Disk D_10620261653/TRAFFIC/data/output/test_overlay_simple.jpg', annotated_on)

            # Also save the raw frame for comparison
            cv2.imwrite('d:/Local Disk D_10620261653/TRAFFIC/data/output/test_raw_simple.jpg', frame)

            print('Saved simple test frames:')
            print('  test_raw_simple.jpg - raw rotated frame from video')
            print('  test_base_simple.jpg - with overlays OFF')
            print('  test_overlay_simple.jpg - with overlays ON')
            break

print('Done.')