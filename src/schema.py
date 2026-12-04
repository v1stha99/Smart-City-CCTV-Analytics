"""
Standardized telemetry and detection schema for Smart City CCTV Analytics.
Designed per Blueprint Day 8 & Day 23 to standardize downstream Pub/Sub and dashboard consumption.
"""

from __future__ import annotations
import time
from typing import List, Optional, Tuple
from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    """Normalized or pixel coordinates for detected objects."""
    x1: float = Field(..., description="Top-left X coordinate")
    y1: float = Field(..., description="Top-left Y coordinate")
    x2: float = Field(..., description="Bottom-right X coordinate")
    y2: float = Field(..., description="Bottom-right Y coordinate")

    @property
    def centroid(self) -> Tuple[float, float]:
        """Calculates (cx, cy) centroid. Storing only centroids prevents memory leaks."""
        return (round((self.x1 + self.x2) / 2.0, 2), round((self.y1 + self.y2) / 2.0, 2))

    @property
    def bottom_center(self) -> Tuple[float, float]:
        """Ground contact point for homography perspective calibration."""
        return (round((self.x1 + self.x2) / 2.0, 2), round(self.y2, 2))

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    def to_xyxy(self) -> List[float]:
        return [self.x1, self.y1, self.x2, self.y2]


class DetectionRecord(BaseModel):
    """Single detected and tracked object record within a video frame."""
    frame_id: int
    timestamp: float = Field(default_factory=time.time)
    track_id: Optional[int] = Field(default=None, description="Persistent tracking ID (assigned by DeepSORT)")
    class_id: int = Field(default=0, description="COCO class identifier")
    class_name: str = Field(..., description="Readable class name (e.g. car, bus, truck, person, motorcycle)")
    confidence: float = Field(..., ge=0.0, le=1.0)
    bbox: BoundingBox
    centroid: Tuple[float, float] = Field(default=(0.0, 0.0))
    world_coords: Optional[Tuple[float, float]] = Field(default=None, description="Homography real-world (X, Y) in meters")
    speed_kmh: Optional[float] = Field(default=None, description="Smoothed velocity in km/h (Days 21-22)")
    is_queued: bool = Field(default=False, description="Whether vehicle is stationary in queue zone (Day 23)")
    lane_id: Optional[str] = Field(default=None, description="Assigned highway lane (L1, L2, L3, R1, R2, R3)")
    direction: Optional[str] = Field(default=None, description="Movement direction (Southbound ▼ or Northbound ▲)")
    heading_deg: Optional[float] = Field(default=None, description="Top-down heading angle in degrees")
    trajectory: List[Tuple[float, float]] = Field(default_factory=list, description="Recent camera pixel trajectory")
    world_trajectory: List[Tuple[float, float]] = Field(default_factory=list, description="Recent metric (X, Y) trajectory")

    def model_post_init(self, __context) -> None:
        if self.centroid == (0.0, 0.0) and self.bbox:
            self.centroid = self.bbox.centroid


class FrameTelemetry(BaseModel):
    """Aggregate telemetry payload for a processed video frame published to Pub/Sub."""
    frame_id: int
    timestamp: float = Field(default_factory=time.time)
    fps: float = Field(default=0.0, description="Processing throughput FPS")
    detection_count: int = Field(default=0, description="Total active confirmed tracks")
    avg_speed_kmh: float = Field(default=0.0, description="Average speed across active vehicles")
    queue_length: int = Field(default=0, description="Count of stopped/crawling vehicles in queue zone")
    congestion_level: str = Field(default="LOW", description="Traffic congestion status: LOW, MODERATE, HIGH")
    lane_counts: dict = Field(default_factory=dict, description="Per-lane vehicle counts (L1..L3, R1..R3)")
    lane_occupancy: dict = Field(default_factory=dict, description="Per-lane spatial occupancy percentage")
    corridor_occupancy_pct: float = Field(default=0.0, description="Overall corridor spatial occupancy percentage")
    detections: List[DetectionRecord] = Field(default_factory=list)
    incident_alerts: List[dict] = Field(default_factory=list, description="Highway safety incident alerts (TTC, stalled, deceleration)")
    co2_excess_g: float = Field(default=0.0, description="Estimated excess CO2 emissions in grams due to congestion/idling")

