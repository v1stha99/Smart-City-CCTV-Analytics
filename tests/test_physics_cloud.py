"""
Unit tests for Physics Engine, Cloud Streaming, and Memory Leak Audit (Days 22, 27, 29).
"""

import os
import pytest
import numpy as np
from src.schema import BoundingBox, DetectionRecord, FrameTelemetry
from src.physics import SpeedEstimator, QueueEstimator
from src.cloud_publisher import PubSubTelemetryPublisher
from src.cloud_subscriber import PubSubTelemetrySubscriber
from src.pipeline import CCTVAnalyticsPipeline


def test_speed_estimator_linear_motion():
    """Verify velocity computation on known ground-truth motion (10 m/s = 36.0 km/h)."""
    estimator = SpeedEstimator(min_window_frames=3, max_window_frames=5, ema_alpha=0.5)

    # 10 m/s: every 0.1s vehicle moves 1.0 meter forward
    t = 1000.0
    y = 0.0
    speed = 0.0
    for i in range(10):
        speed = estimator.update_speed(track_id=1, world_coords=(3.5, y), timestamp=t)
        t += 0.1
        y += 1.0

    # Expected ~36.0 km/h
    assert pytest.approx(speed, abs=2.0) == 36.0


def test_speed_estimator_ema_noise_smoothing():
    """Verify that EMA filter suppresses frame-to-frame noise spikes."""
    estimator = SpeedEstimator(min_window_frames=3, max_window_frames=5, ema_alpha=0.3)

    # Steady speed 40 km/h with 1 noisy spike frame
    t = 1000.0
    for i in range(6):
        estimator.update_speed(track_id=2, world_coords=(3.5, float(i * 1.11)), timestamp=t)
        t += 0.1

    # Inject sudden 1-frame position jump
    noisy_speed = estimator.update_speed(track_id=2, world_coords=(3.5, float(6 * 1.11 + 2.5)), timestamp=t)

    # Smoothed speed should dampen the spike well below the raw jump speed
    assert noisy_speed < 120.0


def test_queue_estimator_zone_and_congestion():
    """Verify point-in-polygon queue detection and congestion classification."""
    queue_zone = [(0.0, 10.0), (7.0, 10.0), (7.0, 25.0), (0.0, 25.0)]
    estimator = QueueEstimator(zone_polygon_meters=queue_zone, speed_threshold_kmh=5.0)

    # Vehicle 1: In zone, stopped (2.0 km/h) -> QUEUED
    det1 = DetectionRecord(
        frame_id=1,
        track_id=1,
        class_name="car",
        confidence=0.9,
        bbox=BoundingBox(x1=100, y1=100, x2=150, y2=150),
        world_coords=(3.5, 18.0),
        speed_kmh=2.0
    )

    # Vehicle 2: In zone, moving normally (35.0 km/h) -> NOT queued
    det2 = DetectionRecord(
        frame_id=1,
        track_id=2,
        class_name="car",
        confidence=0.9,
        bbox=BoundingBox(x1=200, y1=100, x2=250, y2=150),
        world_coords=(3.5, 20.0),
        speed_kmh=35.0
    )

    # Vehicle 3: Outside zone, stopped (0.0 km/h) -> NOT queued in this zone
    det3 = DetectionRecord(
        frame_id=1,
        track_id=3,
        class_name="truck",
        confidence=0.85,
        bbox=BoundingBox(x1=300, y1=100, x2=350, y2=150),
        world_coords=(3.5, 5.0),
        speed_kmh=0.0
    )

    queue_count, congestion = estimator.evaluate([det1, det2, det3])
    assert det1.is_queued is True
    assert det2.is_queued is False
    assert det3.is_queued is False
    assert queue_count == 1
    assert congestion == "LOW"


def test_cloud_streaming_publisher_and_subscriber(tmp_path):
    """Verify local streaming publisher dispatch and subscriber consumption."""
    stream_file = str(tmp_path / "telemetry_test.jsonl")

    publisher = PubSubTelemetryPublisher(local_fallback_path=stream_file, force_local=True)
    telemetry = FrameTelemetry(
        frame_id=42,
        fps=25.0,
        detection_count=2,
        avg_speed_kmh=32.4,
        queue_length=1,
        congestion_level="LOW"
    )

    # Publish message
    assert publisher.publish(telemetry) is True
    assert os.path.exists(stream_file)

    # Subscribe and verify
    received = []
    subscriber = PubSubTelemetrySubscriber(local_stream_path=stream_file)
    subscriber.listen(callback=lambda t: received.append(t), max_messages=1)

    assert len(received) == 1
    assert received[0].frame_id == 42
    assert received[0].avg_speed_kmh == 32.4
    assert received[0].queue_length == 1


def test_memory_leak_audit():
    """Day 29 Memory Leak Audit: confirm data structures remain bounded over 300 simulated frames."""
    estimator = SpeedEstimator(max_window_frames=10)

    # Simulate 300 sequential frames with ephemeral track IDs
    for frame_id in range(300):
        # Active track IDs for this frame (simulate vehicles entering and leaving)
        active_ids = [frame_id, frame_id + 1]
        for tid in active_ids:
            estimator.update_speed(tid, (3.5, 10.0 + (frame_id % 20)), timestamp=frame_id * 0.033)

        estimator.prune(active_ids)

    # Ensure position history does not grow unbounded
    assert len(estimator.position_history) <= 250
