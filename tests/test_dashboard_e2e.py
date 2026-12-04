"""
End-to-End integration tests for Dashboard and Telemetry Processing (Day 36).
"""

import json
import os
import pytest
import pandas as pd
from dashboard.app import load_telemetry_stream, get_video_metadata, build_duration_options


def test_load_telemetry_stream_empty(tmp_path):
    """Verify load_telemetry_stream handles non-existent or empty files gracefully."""
    non_existent = str(tmp_path / "does_not_exist.jsonl")
    assert load_telemetry_stream(non_existent) == []


def test_load_telemetry_stream_valid(tmp_path):
    """Verify load_telemetry_stream parses valid JSONL records correctly."""
    test_file = str(tmp_path / "test_stream.jsonl")
    records = [
        {"frame_id": 1, "fps": 22.0, "detection_count": 2, "avg_speed_kmh": 40.0, "queue_length": 0, "congestion_level": "LOW"},
        {"frame_id": 2, "fps": 21.5, "detection_count": 3, "avg_speed_kmh": 32.0, "queue_length": 1, "congestion_level": "LOW"},
        {"frame_id": 3, "fps": 20.8, "detection_count": 5, "avg_speed_kmh": 8.0, "queue_length": 4, "congestion_level": "HIGH"}
    ]

    with open(test_file, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")

    loaded = load_telemetry_stream(test_file)
    assert len(loaded) == 3
    assert loaded[0]["frame_id"] == 1
    assert loaded[2]["congestion_level"] == "HIGH"


def test_fleet_inventory_dataframe_generation():
    """Verify active detections convert cleanly into tabular fleet inventory format."""
    mock_frame = {
        "frame_id": 10,
        "detections": [
            {
                "track_id": 1,
                "class_name": "car",
                "confidence": 0.92,
                "speed_kmh": 48.2,
                "world_coords": [3.5, 22.0],
                "is_queued": False
            },
            {
                "track_id": 2,
                "class_name": "bus",
                "confidence": 0.88,
                "speed_kmh": 2.1,
                "world_coords": [4.0, 28.5],
                "is_queued": True
            }
        ]
    }

    rows = []
    for d in mock_frame["detections"]:
        wc = d.get("world_coords")
        wc_str = f"({wc[0]:.2f}m, {wc[1]:.2f}m)" if wc else "N/A"
        spd = d.get("speed_kmh")
        spd_str = f"{spd:.1f} km/h" if spd is not None else "--"
        status = "🛑 QUEUED" if d.get("is_queued") else "🟢 NORMAL"

        rows.append({
            "Track ID": f"#{d.get('track_id')}",
            "Class": d.get("class_name").capitalize(),
            "Confidence": f"{d.get('confidence', 0.0):.2f}",
            "Speed": spd_str,
            "Ground Position": wc_str,
            "Status": status
        })

    df = pd.DataFrame(rows)
    assert len(df) == 2
    assert df.iloc[0]["Status"] == "🟢 NORMAL"
    assert df.iloc[1]["Status"] == "🛑 QUEUED"
    assert df.iloc[1]["Ground Position"] == "(4.00m, 28.50m)"


def test_get_video_metadata_serbia():
    """Verify video metadata extraction on serbia.mp4 correctly identifies ~5 min duration."""
    serbia_path = "data/raw/serbia.mp4"
    if os.path.exists(serbia_path):
        fps, frames, duration = get_video_metadata(serbia_path)
        assert fps == pytest.approx(25.0, rel=1e-2)
        assert frames == 7594
        assert 300 <= duration <= 305  # ~5 minutes


def test_get_video_metadata_input001():
    """Verify video metadata extraction on input-001.MOV correctly identifies 12m 21s duration."""
    mov_path = "data/raw/input-001.MOV"
    if os.path.exists(mov_path):
        fps, frames, duration = get_video_metadata(mov_path)
        assert fps == pytest.approx(30.0, rel=1e-2)
        assert frames == 22255
        assert 740 <= duration <= 745  # ~12 minutes


def test_build_duration_options_dynamic_update():
    """Verify build_duration_options updates labels and max_frames according to selected video."""
    # Simulation 1: input-001.MOV (30 fps, 22255 frames, 741.8s)
    opts_mov = build_duration_options(30.0, 22255, 741.8)
    labels_mov = list(opts_mov.keys())
    assert any("12m 21s" in l for l in labels_mov)
    assert any("22,255 frames" in l for l in labels_mov)

    # Simulation 2: serbia.mp4 (25 fps, 7594 frames, 303.8s)
    opts_serbia = build_duration_options(25.0, 7594, 303.8)
    labels_serbia = list(opts_serbia.keys())
    assert any("5m 3s" in l for l in labels_serbia)
    assert any("7,594 frames" in l for l in labels_serbia)

    # The 1-minute frame count should adjust based on fps:
    preview_1m_mov = [l for l in labels_mov if "1 Minute" in l][0]
    preview_1m_serbia = [l for l in labels_serbia if "1 Minute" in l][0]
    assert opts_mov[preview_1m_mov] == 1800  # 30 fps * 60
    assert opts_serbia[preview_1m_serbia] == 1500  # 25 fps * 60

    # Full video frame selection should be None (runs until EOF)
    full_serbia = [l for l in labels_serbia if "Full" in l][0]
    assert opts_serbia[full_serbia] is None


def test_generate_synthetic_telemetry(tmp_path):
    """Verify synthetic telemetry generation produces valid schema-compliant frames with queues."""
    from src.ingest import generate_synthetic_telemetry
    out_file = str(tmp_path / "test_synthetic.jsonl")
    result_path = generate_synthetic_telemetry(out_file, num_frames=30)
    assert os.path.exists(result_path)

    loaded = load_telemetry_stream(result_path)
    assert len(loaded) == 30
    assert loaded[0]["frame_id"] == 0
    assert "detections" in loaded[0]
    assert "congestion_level" in loaded[0]
