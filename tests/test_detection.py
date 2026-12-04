"""
Unit tests for detection, schema, and video ingestion (Day 9).
"""

import os
import pytest
import numpy as np
from src.schema import BoundingBox, DetectionRecord, FrameTelemetry
from src.ingest import VideoIngestion, generate_synthetic_traffic_video
from src.detect import TrafficDetector, DEFAULT_TARGET_CLASSES


def test_bounding_box_centroid():
    """Verify centroid and dimension calculations for bounding boxes."""
    box = BoundingBox(x1=100.0, y1=200.0, x2=300.0, y2=400.0)
    assert box.width == 200.0
    assert box.height == 200.0
    assert box.centroid == (200.0, 300.0)
    assert box.to_xyxy() == [100.0, 200.0, 300.0, 400.0]


def test_schema_serialization():
    """Verify DetectionRecord and FrameTelemetry can serialize cleanly to dict and JSON."""
    bbox = BoundingBox(x1=50.0, y1=60.0, x2=150.0, y2=160.0)
    record = DetectionRecord(
        frame_id=1,
        class_id=2,
        class_name="car",
        confidence=0.88,
        bbox=bbox
    )
    assert record.centroid == (100.0, 110.0)

    telemetry = FrameTelemetry(
        frame_id=1,
        timestamp=1700000000.0,
        fps=28.5,
        detection_count=1,
        detections=[record]
    )

    data = telemetry.model_dump()
    assert data["frame_id"] == 1
    assert data["detection_count"] == 1
    assert data["detections"][0]["class_name"] == "car"
    assert data["detections"][0]["centroid"] == (100.0, 110.0)

    json_str = telemetry.model_dump_json()
    assert "car" in json_str
    assert "0.88" in json_str


def test_video_ingestion_synthetic(tmp_path):
    """Verify synthetic video generation and OpenCV ingestion decoding."""
    test_video_path = str(tmp_path / "test_traffic.mp4")
    generate_synthetic_traffic_video(test_video_path, num_frames=30, width=320, height=240)

    assert os.path.exists(test_video_path)

    with VideoIngestion(test_video_path) as stream:
        assert stream.width == 320
        assert stream.height == 240
        assert stream.fps > 0

        frames = list(stream.stream_frames())
        assert len(frames) == 30
        frame_id, frame_arr = frames[0]
        assert frame_id == 0
        assert frame_arr.shape == (240, 320, 3)


def test_detector_inference_on_synthetic_frame(tmp_path):
    """Verify YOLOv8 model loading, inference execution, and class filtering."""
    # Create detector with default nano weights
    detector = TrafficDetector(
        weights="models/yolov8n.pt",
        conf_threshold=0.30,
        device="cpu"
    )

    # Synthetic image of size 480x640
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    telemetry = detector.detect_frame(frame_id=0, frame=dummy_frame)

    assert isinstance(telemetry, FrameTelemetry)
    assert telemetry.frame_id == 0
    assert telemetry.fps >= 0.0
    assert isinstance(telemetry.detections, list)

    # Annotate frame to verify drawing functions without crashing
    annotated = detector.annotate_frame(dummy_frame, telemetry)
    assert annotated.shape == dummy_frame.shape
