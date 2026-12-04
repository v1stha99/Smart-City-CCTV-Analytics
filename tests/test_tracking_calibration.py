"""
Unit tests for DeepSORT tracking, Homography spatial calibration, and Integrated Pipeline (Days 13, 16, 20).
"""

import pytest
import numpy as np
from src.schema import BoundingBox, DetectionRecord
from src.calibration import HomographyTransformer
from src.tracker import TrafficTracker
from src.pipeline import CCTVAnalyticsPipeline


def test_homography_exact_geometry():
    """Verify homography perspective transform, inverse transform, and metric distance."""
    # 100x200 pixel box mapped to 10m x 20m real-world ground plane
    src_points = [(0.0, 0.0), (100.0, 0.0), (100.0, 200.0), (0.0, 200.0)]
    dst_points = [(0.0, 0.0), (10.0, 0.0), (10.0, 20.0), (0.0, 20.0)]

    calibrator = HomographyTransformer(src_points, dst_points)

    # Test exact corner transformation
    assert calibrator.transform_point(0.0, 0.0) == (0.0, 0.0)
    assert calibrator.transform_point(100.0, 0.0) == (10.0, 0.0)
    assert calibrator.transform_point(100.0, 200.0) == (10.0, 20.0)
    assert calibrator.transform_point(0.0, 200.0) == (0.0, 20.0)

    # Test center point transformation
    assert calibrator.transform_point(50.0, 100.0) == (5.0, 10.0)

    # Test inverse transformation
    assert calibrator.inverse_transform_point(5.0, 10.0) == (50.0, 100.0)

    # Test ground distance calculation (Day 16 check)
    dist_m = calibrator.compute_ground_distance((0.0, 0.0), (100.0, 0.0))
    assert pytest.approx(dist_m, rel=1e-3) == 10.0

    # Test verification function
    measured, pct_err, is_valid = calibrator.verify_calibration((0.0, 0.0), (100.0, 0.0), 10.0)
    assert is_valid is True
    assert pct_err < 0.1


def test_tracker_initialization():
    """Verify DeepSORT tracker handles empty frames cleanly."""
    tracker = TrafficTracker(max_age=10, n_init=2)
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    tracked = tracker.update([], dummy_frame, frame_id=0)
    assert tracked == []


def test_tracker_persistent_id_assignment():
    """Verify tracker assigns and persists IDs across consecutive moving detections."""
    tracker = TrafficTracker(max_age=15, n_init=2, max_cosine_distance=0.5)
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Simulate a car moving along X axis over 5 consecutive frames
    assigned_ids = []
    for frame_id in range(5):
        x_offset = frame_id * 5.0
        det = DetectionRecord(
            frame_id=frame_id,
            class_id=2,
            class_name="car",
            confidence=0.90,
            bbox=BoundingBox(
                x1=100.0 + x_offset,
                y1=150.0,
                x2=160.0 + x_offset,
                y2=210.0
            )
        )
        tracked = tracker.update([det], dummy_frame, frame_id)
        if tracked:
            assigned_ids.append(tracked[0].track_id)

    # Track must be confirmed after n_init=2 frames
    assert len(assigned_ids) >= 3
    # Check that ID remained constant across consecutive frames
    assert len(set(assigned_ids)) == 1
    # Check trajectory history was populated
    tid = assigned_ids[0]
    traj = tracker.get_trajectory(tid)
    assert len(traj) >= 3


def test_integrated_pipeline_execution():
    """Verify CCTVAnalyticsPipeline processes frames and generates valid telemetry and BEV map."""
    pipeline = CCTVAnalyticsPipeline.from_config("configs/config.yaml")
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    telemetry = pipeline.process_frame(0, dummy_frame)
    assert telemetry.frame_id == 0
    assert telemetry.fps >= 0.0

    # Verify annotation and BEV mini-map drawing
    annotated = pipeline.annotate_frame(dummy_frame, telemetry)
    assert annotated.shape == dummy_frame.shape

    # Verify BEV mini-map renders independently
    bev_map = pipeline.render_bev_minimap(telemetry.detections)
    assert bev_map.shape == (220, 180, 3)

    # Verify annotation with toggles turned OFF
    clean_annotated = pipeline.annotate_frame(
        dummy_frame, telemetry, show_calibration=False, show_queue=False
    )
    assert clean_annotated.shape == dummy_frame.shape
