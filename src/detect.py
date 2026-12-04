"""
Object Detection Engine (Days 5-7).
Runs YOLOv8 inference, restricts detections to traffic-relevant classes
(vehicles and pedestrians), tracks FPS performance, and outputs standardized telemetry.
"""

from __future__ import annotations
import os
import time
import yaml
import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple
from ultralytics import YOLO

from src.schema import BoundingBox, DetectionRecord, FrameTelemetry
from src.utils.logger import setup_logger

logger = setup_logger("detector")

# Default COCO target classes for traffic surveillance
DEFAULT_TARGET_CLASSES: Dict[int, str] = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# Distinct colors for drawing detections (BGR)
CLASS_COLORS = {
    "person": (255, 105, 180),      # Hot pink
    "bicycle": (255, 191, 0),       # Deep sky blue
    "car": (0, 255, 0),             # Green
    "motorcycle": (0, 165, 255),    # Orange
    "bus": (255, 255, 0),           # Cyan
    "truck": (0, 215, 255),         # Yellow / Gold
}


class TrafficDetector:
    """YOLOv8-based detector optimized for urban traffic analytics."""

    def __init__(
        self,
        weights: str = "models/yolov8n.pt",
        conf_threshold: float = 0.40,
        iou_threshold: float = 0.45,
        target_classes: Optional[Dict[int, str]] = None,
        device: str = "cpu"
    ):
        self.weights = weights
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.target_classes = target_classes or DEFAULT_TARGET_CLASSES
        self.device = device

        logger.info(f"Loading YOLO model weights from '{weights}' on device '{device}'...")
        os.makedirs(os.path.dirname(weights), exist_ok=True)
        self.model = YOLO(weights)
        self.class_indices = list(self.target_classes.keys())
        logger.info(
            f"Detector initialized. Restricted to {len(self.class_indices)} traffic classes: "
            f"{list(self.target_classes.values())} (conf >= {self.conf_threshold})"
        )

    @classmethod
    def from_config(cls, config_path: str = "configs/config.yaml") -> TrafficDetector:
        """Factory method to instantiate detector from YAML configuration."""
        if not os.path.exists(config_path):
            logger.warning(f"Config not found at {config_path}. Using default settings.")
            return cls()

        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        model_cfg = cfg.get("model", {})
        det_cfg = cfg.get("detection", {})

        target_classes = det_cfg.get("target_classes")
        if target_classes:
            # Ensure keys are integers
            target_classes = {int(k): str(v) for k, v in target_classes.items()}

        return cls(
            weights=model_cfg.get("weights", "models/yolov8n.pt"),
            conf_threshold=float(model_cfg.get("confidence_threshold", 0.40)),
            iou_threshold=float(model_cfg.get("iou_threshold", 0.45)),
            target_classes=target_classes,
            device=model_cfg.get("device", "cpu")
        )

    def detect_frame(self, frame_id: int, frame: np.ndarray) -> FrameTelemetry:
        """
        Runs inference on a single frame, parses target classes, and computes frame latency/FPS.
        """
        start_time = time.perf_counter()

        # Run YOLOv8 inference filtered by class IDs
        results = self.model.predict(
            source=frame,
            classes=self.class_indices,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            device=self.device,
            verbose=False
        )[0]

        latency = time.perf_counter() - start_time
        fps = round(1.0 / latency, 2) if latency > 0 else 0.0

        detections: List[DetectionRecord] = []
        if results.boxes is not None and len(results.boxes) > 0:
            for box in results.boxes:
                cls_id = int(box.cls[0].item())
                conf = float(box.conf[0].item())
                xyxy = box.xyxy[0].tolist()

                bbox = BoundingBox(
                    x1=round(xyxy[0], 1),
                    y1=round(xyxy[1], 1),
                    x2=round(xyxy[2], 1),
                    y2=round(xyxy[3], 1)
                )

                detections.append(DetectionRecord(
                    frame_id=frame_id,
                    timestamp=time.time(),
                    class_id=cls_id,
                    class_name=self.target_classes.get(cls_id, f"class_{cls_id}"),
                    confidence=round(conf, 3),
                    bbox=bbox,
                    centroid=bbox.centroid
                ))

        return FrameTelemetry(
            frame_id=frame_id,
            timestamp=time.time(),
            fps=fps,
            detection_count=len(detections),
            detections=detections
        )

    def annotate_frame(self, frame: np.ndarray, telemetry: FrameTelemetry) -> np.ndarray:
        """Draws bounding boxes, labels, and live FPS header onto the frame."""
        annotated = frame.copy()

        # Overlay FPS & Detection count header banner
        header = f"Frame: {telemetry.frame_id} | FPS: {telemetry.fps:.1f} | Detections: {telemetry.detection_count}"
        cv2.rectangle(annotated, (10, 10), (450, 45), (20, 20, 20), -1)
        cv2.putText(annotated, header, (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        # Draw detections
        for det in telemetry.detections:
            x1, y1, x2, y2 = map(int, det.bbox.to_xyxy())
            color = CLASS_COLORS.get(det.class_name, (0, 255, 0))

            # Bounding box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

            # Centroid point
            cx, cy = map(int, det.centroid)
            cv2.circle(annotated, (cx, cy), 4, (0, 0, 255), -1)

            # Label banner
            label = f"{det.class_name} {det.confidence:.2f}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            cv2.rectangle(annotated, (x1, max(0, y1 - 18)), (x1 + tw + 6, max(18, y1)), color, -1)
            cv2.putText(annotated, label, (x1 + 3, max(14, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)

        return annotated


def run_pipeline(
    source_video: str,
    output_video: Optional[str] = None,
    config_path: str = "configs/config.yaml",
    max_frames: Optional[int] = None
) -> List[FrameTelemetry]:
    """Runs end-to-end detection on a video stream."""
    from src.ingest import VideoIngestion, generate_synthetic_traffic_video

    if not os.path.exists(source_video):
        logger.warning(f"Video {source_video} does not exist. Creating synthetic simulation...")
        generate_synthetic_traffic_video(source_video)

    detector = TrafficDetector.from_config(config_path)
    telemetry_history: List[FrameTelemetry] = []

    with VideoIngestion(source_video) as stream:
        writer: Optional[cv2.VideoWriter] = None
        if output_video:
            os.makedirs(os.path.dirname(output_video), exist_ok=True)
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            writer = cv2.VideoWriter(output_video, fourcc, stream.fps, (stream.width, stream.height))

        logger.info(f"Starting inference on {source_video}...")
        total_dets = 0

        for frame_id, frame in stream.stream_frames():
            if max_frames and frame_id >= max_frames:
                break

            telemetry = detector.detect_frame(frame_id, frame)
            telemetry_history.append(telemetry)
            total_dets += telemetry.detection_count

            if frame_id % 30 == 0:
                logger.info(f"Frame {frame_id:04d} | FPS: {telemetry.fps:.1f} | Detections: {telemetry.detection_count}")

            if writer:
                annotated = detector.annotate_frame(frame, telemetry)
                writer.write(annotated)

        if writer:
            writer.release()
            logger.info(f"Annotated output saved to: {output_video}")

    logger.info(f"Processed {len(telemetry_history)} frames. Total detections: {total_dets}")
    return telemetry_history


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run traffic detection on video.")
    parser.add_argument("--source", type=str, default="data/raw/sample_traffic.mp4")
    parser.add_argument("--output", type=str, default="data/output/annotated_traffic.mp4")
    parser.add_argument("--config", type=str, default="configs/config.yaml")
    parser.add_argument("--max-frames", type=int, default=150)
    args = parser.parse_args()

    run_pipeline(args.source, args.output, args.config, args.max_frames)
