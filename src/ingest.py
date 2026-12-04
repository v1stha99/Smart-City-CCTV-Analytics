"""
Video Ingestion module (Day 4).
Handles OpenCV video decoding, metadata validation (resolution, FPS, codec),
and frame streaming for the CCTV analytics pipeline.
"""

from __future__ import annotations
import os
import time
import json
import math
import cv2
import numpy as np
from typing import Generator, Tuple, Optional, List
from src.utils.logger import setup_logger

logger = setup_logger("ingest")


class VideoIngestion:
    """Wrapper around OpenCV VideoCapture for robust video reading and verification."""

    def __init__(self, source_path: str, rotation: int = 0):
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"Video file not found at: {source_path}")

        self.source_path = source_path
        self.rotation = int(rotation)
        self.cap = cv2.VideoCapture(source_path)

        if not self.cap.isOpened():
            raise RuntimeError(f"OpenCV failed to open video source: {source_path}")

        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if self.rotation in (90, 270):
            self.width, self.height = self.height, self.width

        self.fps = float(self.cap.get(cv2.CAP_PROP_FPS))
        if self.fps <= 0.0 or np.isnan(self.fps):
            self.fps = 30.0  # Fallback standard CCTV frame rate
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Retrieve FourCC codec representation
        fourcc_int = int(self.cap.get(cv2.CAP_PROP_FOURCC))
        self.codec = "".join([chr((fourcc_int >> 8 * i) & 0xFF) for i in range(4)])
        self.max_width = 960
        self.target_size: Optional[Tuple[int, int]] = None
        if self.width > self.max_width:
            scale = self.max_width / float(self.width)
            self.target_size = (self.max_width, int(self.height * scale))
            logger.info(f"Video resolution {self.width}x{self.height} scaled to {self.target_size[0]}x{self.target_size[1]} for optimal CPU inference speed.")
            self.width, self.height = self.target_size

        logger.info(
            f"Loaded video: {os.path.basename(source_path)} "
            f"[{self.width}x{self.height} @ {self.fps:.2f} FPS | Codec: '{self.codec}' | Rotation: {self.rotation}° | Frames: {self.total_frames}]"
        )

    def stream_frames(self) -> Generator[Tuple[int, np.ndarray], None, None]:
        """Yields (frame_id, frame_bgr) sequentially until video ends."""
        frame_id = 0
        while self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret or frame is None:
                break
            if self.rotation == 180:
                frame = cv2.rotate(frame, cv2.ROTATE_180)
            elif self.rotation == 90:
                frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
            elif self.rotation == 270:
                frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

            if self.target_size:
                frame = cv2.resize(frame, self.target_size)
            yield frame_id, frame
            frame_id += 1

    frames = stream_frames

    def release(self) -> None:
        """Releases the underlying OpenCV VideoCapture handle."""
        if self.cap and self.cap.isOpened():
            self.cap.release()
            logger.info("Video capture released.")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


def generate_synthetic_traffic_video(output_path: str, num_frames: int = 120, width: int = 640, height: int = 480) -> str:
    """
    Generates a synthetic traffic simulation video (road, moving rectangular vehicles & pedestrians)
    for automated tests and verification when external footage is not yet loaded.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    writer = cv2.VideoWriter(output_path, fourcc, 30.0, (width, height))

    logger.info(f"Generating synthetic traffic video: {output_path} ({num_frames} frames)...")

    for i in range(num_frames):
        # Gray asphalt background
        frame = np.full((height, width, 3), 60, dtype=np.uint8)

        # Draw road lane markings (yellow center line)
        cv2.line(frame, (width // 2, 0), (width // 2, height), (0, 220, 255), 4)

        # Draw left lane dashed markings
        for y in range(0, height, 40):
            cv2.line(frame, (width // 4, y), (width // 4, y + 20), (255, 255, 255), 2)
            cv2.line(frame, (3 * width // 4, y), (3 * width // 4, y + 20), (255, 255, 255), 2)

        # Vehicle 1: Downward-moving car on left lane
        v1_y = int((i * 4) % (height + 80)) - 60
        cv2.rectangle(frame, (100, v1_y), (160, v1_y + 90), (0, 0, 220), -1)  # Red car body
        cv2.putText(frame, "CAR", (105, v1_y + 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Vehicle 2: Upward-moving bus on right lane
        v2_y = height - int((i * 3) % (height + 120))
        cv2.rectangle(frame, (420, v2_y), (490, v2_y + 110), (0, 180, 0), -1)  # Green bus body
        cv2.putText(frame, "BUS", (425, v2_y + 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        # Pedestrian: Walking across top crosswalk
        ped_x = int((i * 2.5) % (width + 40)) - 20
        cv2.circle(frame, (ped_x, 80), 12, (200, 200, 50), -1)

        writer.write(frame)

    writer.release()
    logger.info(f"Synthetic traffic video generated successfully: {output_path}")
    return output_path


def generate_synthetic_telemetry(
    output_path: str = "data/output/synthetic_telemetry.jsonl",
    num_frames: int = 120
) -> str:
    """
    Generates a realistic multi-vehicle synthetic telemetry stream (.jsonl)
    simulating highway cruising, queue congestion buildup, and clearance.
    Used for offline dashboard replay, CI testing, and cloud stream mocking.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    t0 = time.time() - (num_frames * 0.1)
    records = []

    for f in range(num_frames):
        timestamp = t0 + f * 0.1
        fps = round(22.0 + 1.8 * math.sin(f / 10.0), 1)

        dets = []

        # Vehicle 1: Car in Lane L1 (X = 5.2m)
        # Approaches queue zone (Y >= 66m) around frame 35, slows down, queues, then accelerates after frame 75
        if f < 35:
            y1 = 12.0 + f * 1.5
            spd1 = 54.0 - (f / 35.0) * 12.0
        elif f < 75:
            y1 = 64.5 + (f - 35) * 0.15
            spd1 = 8.5 + 2.0 * math.sin(f)
        else:
            y1 = min(79.0, 70.5 + (f - 75) * 0.7)
            spd1 = 16.0 + (f - 75) * 0.9

        is_q1 = (y1 >= 66.0 and spd1 <= 25.0)
        dets.append({
            "frame_id": f,
            "timestamp": timestamp,
            "track_id": 1,
            "class_id": 2,
            "class_name": "car",
            "confidence": 0.94,
            "bbox": {"x1": 340.0, "y1": 210.0, "x2": 420.0, "y2": 290.0},
            "centroid": (380.0, 250.0),
            "world_coords": (5.2, round(y1, 2)),
            "speed_kmh": round(spd1, 1),
            "is_queued": is_q1,
            "lane_id": "L1",
            "direction": "Southbound ▼",
            "heading_deg": 180.0,
            "trajectory": [(380.0, 250.0)],
            "world_trajectory": [(5.2, round(max(0.0, y1 - k * 1.8), 2)) for k in range(5)]
        })

        # Vehicle 2: Bus in Lane L2 (X = 14.5m)
        if f >= 10:
            f_b = f - 10
            if f_b < 35:
                y2 = 8.0 + f_b * 1.6
                spd2 = 46.0
            elif f_b < 70:
                y2 = 64.0 + (f_b - 35) * 0.18
                spd2 = 6.0 + 1.5 * math.cos(f)
            else:
                y2 = min(79.0, 70.3 + (f_b - 70) * 0.6)
                spd2 = 20.0 + (f_b - 70) * 0.7
            is_q2 = (y2 >= 66.0 and spd2 <= 25.0)
            dets.append({
                "frame_id": f,
                "timestamp": timestamp,
                "track_id": 2,
                "class_id": 5,
                "class_name": "bus",
                "confidence": 0.91,
                "bbox": {"x1": 560.0, "y1": 220.0, "x2": 680.0, "y2": 350.0},
                "centroid": (620.0, 285.0),
                "world_coords": (14.5, round(y2, 2)),
                "speed_kmh": round(spd2, 1),
                "is_queued": is_q2,
                "lane_id": "L2",
                "direction": "Southbound ▼",
                "heading_deg": 180.0,
                "trajectory": [(620.0, 285.0)],
                "world_trajectory": [(14.5, round(max(0.0, y2 - k * 1.8), 2)) for k in range(5)]
            })

        # Vehicle 3: Delivery Truck in Lane L1 (X = 4.8m)
        if f >= 22:
            f_t = f - 22
            if f_t < 30:
                y3 = 6.0 + f_t * 1.5
                spd3 = 50.0
            elif f_t < 60:
                y3 = 51.0 + (f_t - 30) * 0.2
                spd3 = 5.0
            else:
                y3 = min(79.0, 57.0 + (f_t - 60) * 0.7)
                spd3 = 18.0 + (f_t - 60) * 0.8
            is_q3 = (y3 >= 66.0 and spd3 <= 25.0)
            dets.append({
                "frame_id": f,
                "timestamp": timestamp,
                "track_id": 3,
                "class_id": 7,
                "class_name": "truck",
                "confidence": 0.89,
                "bbox": {"x1": 310.0, "y1": 150.0, "x2": 410.0, "y2": 260.0},
                "centroid": (360.0, 205.0),
                "world_coords": (4.8, round(y3, 2)),
                "speed_kmh": round(spd3, 1),
                "is_queued": is_q3,
                "lane_id": "L1",
                "direction": "Southbound ▼",
                "heading_deg": 180.0,
                "trajectory": [(360.0, 205.0)],
                "world_trajectory": [(4.8, round(max(0.0, y3 - k * 1.6), 2)) for k in range(4)]
            })

        # Vehicle 4: Motorcycle in Lane L2 (X = 16.2m)
        if f >= 60:
            f_m = f - 60
            y4 = 10.0 + f_m * 2.2
            spd4 = 58.0 + 3.0 * math.sin(f)
            if y4 <= 80.0:
                dets.append({
                    "frame_id": f,
                    "timestamp": timestamp,
                    "track_id": 4,
                    "class_id": 3,
                    "class_name": "motorcycle",
                    "confidence": 0.95,
                    "bbox": {"x1": 690.0, "y1": 260.0, "x2": 730.0, "y2": 310.0},
                    "centroid": (710.0, 285.0),
                    "world_coords": (16.2, round(y4, 2)),
                    "speed_kmh": round(spd4, 1),
                    "is_queued": False,
                    "lane_id": "L2",
                    "direction": "Southbound ▼",
                    "heading_deg": 180.0,
                    "trajectory": [(710.0, 285.0)],
                    "world_trajectory": [(16.2, round(max(0.0, y4 - k * 2.0), 2)) for k in range(3)]
                })

        queue_count = sum(1 for d in dets if d.get("is_queued", False))
        avg_speed = round(sum(d["speed_kmh"] for d in dets) / len(dets), 1) if dets else 0.0

        if queue_count >= 2:
            congestion = "HIGH"
        elif queue_count == 1:
            congestion = "MODERATE"
        else:
            congestion = "LOW"

        incidents = []
        if 38 <= f <= 68:
            incidents.append({
                "type": "SUDDEN_DECELERATION",
                "description": "Track #1 heavy braking in Lane L1 (54 -> 8.5 km/h)",
                "severity": "WARNING",
                "frame_id": 40,
                "timestamp": t0 + 40 * 0.1
            })
        if 50 <= f <= 80:
            incidents.append({
                "type": "STALLED_VEHICLE",
                "description": "Track #2 crawling in queue zone at 6.0 km/h",
                "severity": "CRITICAL",
                "frame_id": 55,
                "timestamp": t0 + 55 * 0.1
            })

        co2_val = round(max(0.0, (f - 30) * 0.35), 2) if f >= 30 else 0.0

        lane_counts = {
            "L1": sum(1 for d in dets if d.get("lane_id") == "L1"),
            "L2": sum(1 for d in dets if d.get("lane_id") == "L2")
        }

        record = {
            "frame_id": f,
            "timestamp": timestamp,
            "fps": fps,
            "detection_count": len(dets),
            "avg_speed_kmh": avg_speed,
            "queue_length": queue_count,
            "congestion_level": congestion,
            "lane_counts": lane_counts,
            "lane_occupancy": {"L1": 35.0, "L2": 45.0},
            "corridor_occupancy_pct": 40.0,
            "detections": dets,
            "incident_alerts": incidents,
            "co2_excess_g": co2_val
        }
        records.append(record)

    with open(output_path, "w", encoding="utf-8") as f_out:
        for r in records:
            f_out.write(json.dumps(r) + "\n")

    logger.info(f"Synthetic telemetry stream generated: {output_path} ({len(records)} frames)")
    return output_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Test and inspect a video source.")
    parser.add_argument("--source", type=str, default="data/raw/sample_traffic.mp4")
    parser.add_argument("--generate", action="store_true", help="Generate synthetic traffic video")
    args = parser.parse_args()

    if args.generate or not os.path.exists(args.source):
        generate_synthetic_traffic_video(args.source)

    with VideoIngestion(args.source) as stream:
        print(f"Verified video: {stream.source_path}")
        print(f"Dimensions: {stream.width}x{stream.height} | FPS: {stream.fps:.2f} | Frames: {stream.total_frames}")
