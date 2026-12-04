"""
Multi-Object Tracking Engine (Days 11-13).
Integrates DeepSORT with YOLOv8 detections to provide persistent tracking IDs,
smooth bounding box trajectories, and handle temporary occlusions.
"""

from __future__ import annotations
import collections
from typing import Dict, List, Optional, Tuple, Deque
import numpy as np
from deep_sort_realtime.deepsort_tracker import DeepSort

from src.schema import BoundingBox, DetectionRecord
from src.utils.logger import setup_logger

logger = setup_logger("tracker")


class TrafficTracker:
    """
    DeepSORT tracker wrapper configured for urban traffic surveillance.
    Assigns persistent track IDs and maintains bounded centroid trajectories.
    """

    def __init__(
        self,
        max_age: int = 30,
        n_init: int = 3,
        nms_max_overlap: float = 1.0,
        max_cosine_distance: float = 0.3,
        nn_budget: int = 100,
        max_history_len: int = 30
    ):
        self.max_history_len = max_history_len
        # Bounded trajectory history per track ID: {track_id: deque([(cx, cy), ...])}
        self.trajectories: Dict[int, Deque[Tuple[float, float]]] = collections.defaultdict(
            lambda: collections.deque(maxlen=self.max_history_len)
        )
        # Bounded ground-contact trajectory history per track ID: {track_id: deque([(foot_x, foot_y), ...])}
        self.ground_trajectories: Dict[int, Deque[Tuple[float, float]]] = collections.defaultdict(
            lambda: collections.deque(maxlen=self.max_history_len)
        )

        logger.info(
            f"Initializing DeepSORT tracker: max_age={max_age}, n_init={n_init}, "
            f"max_cosine_dist={max_cosine_distance}, nn_budget={nn_budget}"
        )
        self.tracker = DeepSort(
            max_age=max_age,
            n_init=n_init,
            nms_max_overlap=nms_max_overlap,
            max_cosine_distance=max_cosine_distance,
            nn_budget=nn_budget,
            embedder="mobilenet"
        )

    def update(
        self,
        detections: List[DetectionRecord],
        frame: np.ndarray,
        frame_id: int
    ) -> List[DetectionRecord]:
        """
        Updates DeepSORT tracks with current frame detections.
        Returns a list of confirmed DetectionRecord objects with assigned track_id.
        """
        # Convert DetectionRecord to DeepSORT format:
        # ([left, top, w, h], confidence, class_name)
        raw_dets = []
        for det in detections:
            bbox = det.bbox
            raw_dets.append(([bbox.x1, bbox.y1, bbox.width, bbox.height], det.confidence, det.class_name))

        tracks = self.tracker.update_tracks(raw_dets, frame=frame)
        tracked_records: List[DetectionRecord] = []

        for track in tracks:
            if not track.is_confirmed() or track.time_since_update > 1:
                continue

            track_id = int(track.track_id)
            ltrb = track.to_ltrb()  # [left, top, right, bottom]
            class_name = track.get_det_class() or "vehicle"
            conf = track.get_det_conf() or 0.80

            bbox = BoundingBox(
                x1=round(float(ltrb[0]), 1),
                y1=round(float(ltrb[1]), 1),
                x2=round(float(ltrb[2]), 1),
                y2=round(float(ltrb[3]), 1)
            )

            # Record centroid and ground-contact point into trajectory history
            centroid = bbox.centroid
            self.trajectories[track_id].append(centroid)
            self.ground_trajectories[track_id].append(bbox.bottom_center)

            record = DetectionRecord(
                frame_id=frame_id,
                track_id=track_id,
                class_id=0,  # generic or mapped
                class_name=class_name,
                confidence=round(float(conf), 3),
                bbox=bbox,
                centroid=centroid,
                trajectory=list(self.trajectories[track_id])[-12:]
            )
            tracked_records.append(record)

        self._cleanup_inactive_tracks([t.track_id for t in tracks if t.is_confirmed()])
        return tracked_records

    def get_trajectory(self, track_id: int) -> List[Tuple[float, float]]:
        """Returns the recent centroid history for a given track ID."""
        return list(self.trajectories.get(track_id, []))

    def get_ground_trajectory(self, track_id: int) -> List[Tuple[float, float]]:
        """Returns the recent ground-contact (bottom-center) history for a given track ID."""
        return list(self.ground_trajectories.get(track_id, []))

    def _cleanup_inactive_tracks(self, active_track_ids: List[int]) -> None:
        """Removes stale trajectories to guarantee zero memory growth (Day 29 guideline)."""
        active_set = set(map(int, active_track_ids))
        all_ids = list(self.trajectories.keys())
        for tid in all_ids:
            if tid not in active_set and len(self.trajectories[tid]) > 0:
                # Retain for brief period, but cap total dictionary size
                if len(self.trajectories) > 200:
                    del self.trajectories[tid]
                    self.ground_trajectories.pop(tid, None)

