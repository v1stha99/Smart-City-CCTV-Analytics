"""
Spatial Calibration Engine (Days 14-17).
Computes the homography perspective transformation matrix H to map 2D camera pixel
coordinates into top-down real-world metric coordinates (meters).
"""

from __future__ import annotations
import math
from typing import List, Optional, Tuple
import cv2
import numpy as np

from src.utils.logger import setup_logger

logger = setup_logger("calibration")


class HomographyTransformer:
    """
    Transforms camera image coordinates (u, v) into planar real-world metric coordinates (X, Y).
    Uses cv2.getPerspectiveTransform with 4 reference ground control points.
    """

    def __init__(
        self,
        src_points: List[Tuple[float, float]],
        dst_points: List[Tuple[float, float]]
    ):
        """
        Args:
            src_points: 4 (x, y) pixel coordinates on the camera image plane.
                        Ordered: [top-left, top-right, bottom-right, bottom-left].
            dst_points: 4 (X, Y) metric coordinates in real-world meters.
                        Ordered identically to src_points.
        """
        if len(src_points) != 4 or len(dst_points) != 4:
            raise ValueError("Homography requires exactly 4 source and 4 destination points.")

        self.src_points = np.array(src_points, dtype=np.float32)
        self.dst_points = np.array(dst_points, dtype=np.float32)

        # Compute forward 3x3 homography matrix H
        self.H = cv2.getPerspectiveTransform(self.src_points, self.dst_points)
        # Compute inverse homography matrix H_inv (world -> pixels)
        ret, self.H_inv = cv2.invert(self.H)
        if not ret:
            raise RuntimeError("Failed to compute inverse homography matrix.")

        logger.info("Homography matrix H computed successfully:")
        for row in self.H:
            logger.info(f"  [{row[0]:+10.4f}, {row[1]:+10.4f}, {row[2]:+10.4f}]")

    def transform_point(self, u: float, v: float) -> Tuple[float, float]:
        """
        Transforms pixel coordinate (u, v) to real-world ground coordinate (X, Y) in meters.
        Homogeneous transformation: [x', y', w']^T = H * [u, v, 1]^T
        """
        pixel_vec = np.array([[[u, v]]], dtype=np.float32)
        world_vec = cv2.perspectiveTransform(pixel_vec, self.H)
        X = float(world_vec[0][0][0])
        Y = float(world_vec[0][0][1])
        return (round(X, 3), round(Y, 3))

    def inverse_transform_point(self, X: float, Y: float) -> Tuple[float, float]:
        """Maps real-world meter coordinate (X, Y) back to camera image pixel (u, v)."""
        world_vec = np.array([[[X, Y]]], dtype=np.float32)
        pixel_vec = cv2.perspectiveTransform(world_vec, self.H_inv)
        u = float(pixel_vec[0][0][0])
        v = float(pixel_vec[0][0][1])
        return (round(u, 1), round(v, 1))

    def compute_ground_distance(
        self,
        pt1: Tuple[float, float],
        pt2: Tuple[float, float]
    ) -> float:
        """
        Calculates real-world distance in meters between two camera pixel points (u, v).
        """
        w1 = self.transform_point(pt1[0], pt1[1])
        w2 = self.transform_point(pt2[0], pt2[1])
        return math.hypot(w2[0] - w1[0], w2[1] - w1[1])

    def verify_calibration(
        self,
        pt_a: Tuple[float, float],
        pt_b: Tuple[float, float],
        expected_distance_meters: float,
        tolerance_ratio: float = 0.05
    ) -> Tuple[float, float, bool]:
        """
        Day 16 Critical Verification:
        Measures known distance in video and compares against expected real-world ground truth.
        Returns: (measured_distance, percent_error, is_valid)
        """
        measured = self.compute_ground_distance(pt_a, pt_b)
        diff = abs(measured - expected_distance_meters)
        pct_error = (diff / expected_distance_meters) * 100.0 if expected_distance_meters > 0 else 0.0
        is_valid = pct_error <= (tolerance_ratio * 100.0)

        logger.info(
            f"Day 16 Verification | Expected: {expected_distance_meters:.2f}m, "
            f"Measured: {measured:.2f}m, Error: {pct_error:.2f}% | Valid: {is_valid}"
        )
        return (round(measured, 3), round(pct_error, 2), is_valid)

    def draw_calibration_zone(self, frame: np.ndarray, color: Tuple[int, int, int] = (0, 255, 255)) -> np.ndarray:
        """Draws the calibration polygon clipped cleanly to the visible camera frame."""
        h, w = frame.shape[:2]
        clipped = clip_polygon_to_frame(self.src_points, w, h)
        if len(clipped) > 0:
            cv2.polylines(frame, [clipped], isClosed=True, color=color, thickness=2)
            for pt in clipped:
                cv2.circle(frame, (int(pt[0]), int(pt[1])), 4, (0, 0, 255), -1)

        # Label P1 and P2 at top corners
        for i in range(min(2, len(self.src_points))):
            pt = self.src_points[i]
            px = int(np.clip(pt[0], 5, w - 35))
            py = int(np.clip(pt[1], 18, h - 10))
            cv2.putText(
                frame, f"P{i+1}", (px + 8, py - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1
            )
        return frame


def clip_polygon_to_frame(pts: np.ndarray | List[List[float]], w: int, h: int, margin: int = 2) -> np.ndarray:
    """Clips a 2D polygon against the visible image bounds [margin, margin, w-margin-1, h-margin-1]."""
    xmin, ymin = float(margin), float(margin)
    xmax, ymax = float(w - margin - 1), float(h - margin - 5)

    def clip_edge(poly, inside_fn, intersect_fn):
        if not poly:
            return []
        out = []
        s = poly[-1]
        for e in poly:
            if inside_fn(e):
                if not inside_fn(s):
                    out.append(intersect_fn(s, e))
                out.append(e)
            elif inside_fn(s):
                out.append(intersect_fn(s, e))
            s = e
        return out

    poly = [(float(p[0]), float(p[1])) for p in pts]
    poly = clip_edge(poly, lambda p: p[0] >= xmin, lambda s, e: (xmin, s[1] + (e[1] - s[1]) * (xmin - s[0]) / (e[0] - s[0])))
    poly = clip_edge(poly, lambda p: p[0] <= xmax, lambda s, e: (xmax, s[1] + (e[1] - s[1]) * (xmax - s[0]) / (e[0] - s[0])))
    poly = clip_edge(poly, lambda p: p[1] >= ymin, lambda s, e: (s[0] + (e[0] - s[0]) * (ymin - s[1]) / (e[1] - s[1]), ymin))
    poly = clip_edge(poly, lambda p: p[1] <= ymax, lambda s, e: (s[0] + (e[0] - s[0]) * (ymax - s[1]) / (e[1] - s[1]), ymax))
    if not poly:
        return np.empty((0, 2), dtype=np.int32)
    return np.array([[int(round(p[0])), int(round(p[1]))] for p in poly], dtype=np.int32)

