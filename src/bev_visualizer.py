"""
Bird's-Eye View (BEV) Visualizer for Smart City CCTV Analytics.
Renders a top-down representation of the road scene with realistic geometry,
vehicle representations, and interactive capabilities.
"""

from __future__ import annotations
import math
from typing import Dict, List, Tuple, Optional, Any
import numpy as np
import cv2

from src.calibration import HomographyTransformer
from src.schema import DetectionRecord


class BEVVisualizer:
    """
    Renders a top-down Bird's-Eye View (BEV) of the traffic scene.
    """

    def __init__(
        self,
        calibrator: HomographyTransformer,
        bev_width: int = 600,
        bev_height: int = 400,
        meters_per_pixel: Optional[float] = None
    ):
        """
        Initialize the BEV visualizer.

        Args:
            calibrator: HomographyTransformer for coordinate conversion
            bev_width: Width of BEV canvas in pixels
            bev_height: Height of BEV canvas in pixels
            meters_per_pixel: Scale factor (if None, derived from calibration)
        """
        self.calibrator = calibrator
        self.bev_width = bev_width
        self.bev_height = bev_height

        # Calculate scale from calibration if not provided
        max_x = float(np.max(calibrator.dst_points[:, 0]))
        max_y = float(np.max(calibrator.dst_points[:, 1]))
        if meters_per_pixel is None:
            self.meters_per_pixel_x = max_x / max(1, (bev_width - 40))
            self.meters_per_pixel_y = max_y / max(1, (bev_height - 40))
            self.meters_per_pixel = max(self.meters_per_pixel_x, self.meters_per_pixel_y)
        else:
            self.meters_per_pixel = meters_per_pixel
            self.meters_per_pixel_x = meters_per_pixel
            self.meters_per_pixel_y = meters_per_pixel

        # Calculate BEV boundaries in world coordinates
        self.bev_origin_x = 20  # pixels from left
        self.bev_origin_y = 20  # pixels from top
        self.bev_world_width = max_x
        self.bev_world_height = max_y

        # Colors (BGR format for OpenCV) - Modern Professional Theme
        self.colors = {
            'road': (30, 30, 40),        # Dark slate blue
            'lane_marker': (100, 100, 120), # Muted slate
            'road_boundary': (60, 60, 80),   # Deep slate
            'vehicle_normal': (0, 180, 255),  # Electric blue
            'vehicle_queued': (0, 100, 255),  # Deep blue
            'vehicle_selected': (0, 255, 180), # Vibrant cyan
            'vehicle_followed': (255, 100, 0), # Orange accent
            'trajectory': (100, 200, 255),    # Light blue
            'heading_line': (255, 255, 255),  # White
            'background': (15, 15, 25),       # Almost black
            'grid': (40, 40, 50),             # Dark slate
            'text': (220, 220, 255),          # Soft white
            'accent': (0, 255, 150),          # Neon cyan
            'dark_accent': (0, 150, 100),     # Deep teal
        }

        # Vehicle dimensions (meters)
        self.vehicle_length = 4.5  # Average vehicle length
        self.vehicle_width = 2.0   # Average vehicle width

        # Color palette for uniform vehicle drawing (avoid recreation every frame)
        self.PALETTE = [
            (230, 25, 75), (60, 180, 75), (255, 225, 25), (0, 130, 200),
            (245, 130, 48), (145, 30, 180), (70, 240, 240), (240, 50, 230),
            (210, 245, 60), (250, 190, 212), (0, 128, 128), (220, 190, 255)
        ]

        # View state (for potential future use or legacy compatibility)
        self.view_offset_x: float = 0.0  # World coordinate offset for panning
        self.view_offset_y: float = 0.0
        self.zoom_level: float = 1.0     # Zoom factor (1.0 = no zoom)

        # Texture optimization: update noise less frequently for performance
        self._texture_frame_counter = 0
        self._texture_update_interval = 5  # Update texture every 5 frames
        self._road_texture = None

    def _add_enhanced_road_texture(self, bev_canvas: np.ndarray) -> None:
        """Add realistic asphalt texture with wear patterns."""
        h, w = bev_canvas.shape[:2]

        # Create base noise
        noise = np.random.randint(0, 25, (h, w, 3), dtype=np.uint8)

        # Add directional wear patterns (simulating tire marks)
        for _ in range(3):
            y_start = np.random.randint(0, h)
            length = np.random.randint(20, min(50, w//2))
            thickness = np.random.randint(1, 3)
            brightness = np.random.randint(5, 15)

            # Horizontal wear marks
            if y_start + thickness < h:
                bev_canvas[y_start:y_start+thickness, :length] = np.clip(
                    bev_canvas[y_start:y_start+thickness, :length].astype(np.int16) - brightness,
                    0, 255
                ).astype(np.uint8)

        # Apply with low opacity
        texture_overlay = (noise.astype(np.float32) * 0.08)
        bev_canvas[:] = np.clip(bev_canvas.astype(np.float32) + texture_overlay, 0, 255).astype(np.uint8)

    def _get_lane_count(self) -> int:
        """Determine lane count from calibration points or use default."""
        # Estimate lane count based on road width in world coordinates
        road_width_meters = float(np.max(self.calibrator.dst_points[:, 0]) -
                                 np.min(self.calibrator.dst_points[:, 0]))

        # Standard lane width is ~3.5 meters, but we'll use 3.0 for tighter urban roads
        estimated_lanes = max(1, int(road_width_meters / 3.0))

        # Cap at reasonable maximum and ensure minimum
        return min(max(estimated_lanes, 2), 6)  # Between 2 and 6 lanes

    def _draw_lane_dividers(self, bev_canvas: np.ndarray, lane_x_world: float) -> None:
        """Draw realistic lane divider markings with wear and reflectivity."""
        h, w = bev_canvas.shape[:2]

        # Standard lane markings: 3m line, 3m gap, 3m line, 9m gap
        line_length_world = 3.0  # meters
        gap_length_world = 3.0   # meters

        y = 0
        while y < self.bev_world_height:
            y_end = min(y + line_length_world, self.bev_world_height)

            # Convert to BEV pixels
            x1, y1_px = self.world_to_bev(lane_x_world, y)
            x2, y2_px = self.world_to_bev(lane_x_world, y_end)

            # Only draw if within reasonable bounds
            if (0 <= x1 < w and 0 <= x2 < w and
                0 <= y1_px < h and 0 <= y2_px < h):

                # Main line with reflective properties
                cv2.line(bev_canvas, (x1, y1_px), (x2, y2_px),
                        self.colors['lane_marker'], 2)

                # Add reflective edge (simulates cat's eyes/reflective paint)
                if np.random.random() > 0.7:  # Random reflective spots
                    refl_x = int((x1 + x2) / 2)
                    refl_y = int((y1_px + y2_px) / 2)
                    cv2.circle(bev_canvas, (refl_x, refl_y), 2, (220, 220, 255), -1)

            y = y_end + gap_length_world

    def world_to_bev(self, world_x: float, world_y: float) -> Tuple[int, int]:
        """
        Convert world coordinates to BEV pixel coordinates.

        Args:
            world_x: X coordinate in meters (world)
            world_y: Y coordinate in meters (world)

        Returns:
            (pixel_x, pixel_y) in BEV canvas coordinates
        """
        # Apply view offset and zoom
        adjusted_x = (world_x - self.view_offset_x) * self.zoom_level
        adjusted_y = (world_y - self.view_offset_y) * self.zoom_level

        # Convert to BEV pixel coordinates (origin at top-left)
        pixel_x = int(self.bev_origin_x + (adjusted_x / self.meters_per_pixel_x))
        pixel_y = int(self.bev_origin_y + (adjusted_y / self.meters_per_pixel_y))

        return (pixel_x, pixel_y)

    def bev_to_world(self, pixel_x: int, pixel_y: int) -> Tuple[float, float]:
        """
        Convert BEV pixel coordinates to world coordinates.

        Args:
            pixel_x: X coordinate in BEV canvas pixels
            pixel_y: Y coordinate in BEV canvas pixels

        Returns:
            (world_x, world_y) in meters
        """
        # Convert from BEV pixel to world coordinates
        world_x = ((pixel_x - self.bev_origin_x) * self.meters_per_pixel_x / self.zoom_level) + self.view_offset_x
        world_y = ((pixel_y - self.bev_origin_y) * self.meters_per_pixel_y / self.zoom_level) + self.view_offset_y

        return (world_x, world_y)

    def draw_road_geometry(self, bev_canvas: np.ndarray) -> None:
        """
        Draw road boundaries and lane markings on the BEV canvas.
        Modern professional styling with enhanced textured appearance.

        Args:
            bev_canvas: The BEV image to draw on
        """
        h, w = bev_canvas.shape[:2]

        # Fill background with very dark slate
        bev_canvas[:] = self.colors['background']

        # Add enhanced asphalt texture with wear patterns
        self._add_enhanced_road_texture(bev_canvas)

        # Draw road boundaries using transformed calibration points
        # Get the four corners of the calibration area in world coordinates
        world_corners = []
        for src_pt in self.calibrator.src_points:
            # Transform the source points to world coordinates
            world_pt = self.calibrator.transform_point(src_pt[0], src_pt[1])
            world_corners.append(world_pt)

        # Convert world corners to BEV pixels
        bev_corners = []
        for wx, wy in world_corners:
            bev_x, bev_y = self.world_to_bev(wx, wy)
            bev_corners.append([bev_x, bev_y])

        # Draw filled road area with subtle gradient effect
        if len(bev_corners) >= 3:
            # Create a slightly darker fill for the road surface
            road_overlay = bev_canvas.copy()
            cv2.fillPoly(
                road_overlay,
                [np.array(bev_corners, dtype=np.int32)],
                self.colors['road']
            )
            # Blend for subtle effect
            cv2.addWeighted(bev_canvas, 0.7, road_overlay, 0.3, 0, bev_canvas)

            # Draw road boundary with enhanced styling
            cv2.polylines(
                bev_canvas,
                [np.array(bev_corners, dtype=np.int32)],
                isClosed=True,
                color=self.colors['road_boundary'],
                thickness=3
            )

            # Add inner glow effect to boundary
            cv2.polylines(
                bev_canvas,
                [np.array(bev_corners, dtype=np.int32)],
                isClosed=True,
                color=self.colors['dark_accent'],
                thickness=1
            )

        # Draw lane markings with modern styling
        # Get actual lane count from calibration if possible, otherwise default
        num_lanes = self._get_lane_count()
        lane_width = self.bev_world_width / num_lanes

        for i in range(1, num_lanes):
            lane_x_world = i * lane_width

            # Draw solid lane lines with modern styling
            # Convert world coordinate to BEV pixels for full height
            x1_px, y1_px = self.world_to_bev(lane_x_world, 0)
            x2_px, y2_px = self.world_to_bev(lane_x_world, self.bev_world_height)

            # Main lane line
            cv2.line(
                bev_canvas,
                (x1_px, y1_px),
                (x2_px, y2_px),
                self.colors['lane_marker'],
                thickness=2
            )

            # Add subtle accent to lane lines
            cv2.line(
                bev_canvas,
                (x1_px, y1_px),
                (x2_px, y2_px),
                self.colors['accent'],
                thickness=1
            )

            # Add dashed center line effect for multi-lane roads
            if num_lanes > 2:
                self._draw_lane_dividers(bev_canvas, lane_x_world)

    def draw_vehicle(
        self,
        bev_canvas: np.ndarray,
        detection: DetectionRecord,
        is_selected: bool = False,
        is_followed: bool = False
    ) -> None:
        """
        Draw a single vehicle on the BEV canvas with modern styling.

        Args:
            bev_canvas: The BEV image to draw on
            detection: DetectionRecord containing vehicle data
            is_selected: Whether this vehicle is currently selected
            is_followed: Whether this vehicle is being followed
        """
        if not detection.world_coords or detection.track_id is None:
            return

        wx, wy = detection.world_coords

        # Check if vehicle is within BEV view bounds
        bev_x, bev_y = self.world_to_bev(wx, wy)
        if not (0 <= bev_x < self.bev_width and 0 <= bev_y < self.bev_height):
            return

        # Determine color and styling based on state
        if is_followed:
            color = self.colors['vehicle_followed']
            glow_color = self.colors['accent']
            is_highlighted = True
        elif is_selected:
            color = self.colors['vehicle_selected']
            glow_color = self.colors['dark_accent']
            is_highlighted = True
        elif detection.is_queued:
            color = self.colors['vehicle_queued']
            glow_color = (0, 80, 200)  # Darker blue for queued
            is_highlighted = False
        else:
            color = self.colors['vehicle_normal']
            glow_color = (0, 150, 255)  # Lighter blue for normal
            is_highlighted = False

        # Calculate vehicle dimensions in pixels
        length_px = max(4, int(self.vehicle_length / self.meters_per_pixel))
        width_px = max(3, int(self.vehicle_width / self.meters_per_pixel))

        # Create a more realistic vehicle shape (rectangle with rounded ends)
        self._draw_modern_vehicle(
            bev_canvas, bev_x, bev_y, length_px, width_px,
            detection.heading_deg, color, glow_color, is_highlighted,
            detection.track_id, getattr(detection, 'class_name', None)
        )

        # Draw enhanced trajectory if available
        if detection.world_trajectory and len(detection.world_trajectory) > 1:
            self._draw_enhanced_trajectory(bev_canvas, detection.world_trajectory)

    def get_vehicle_color(self, detection: DetectionRecord, is_selected: bool, is_followed: bool) -> Tuple[Tuple[int, int, int], bool]:
        """Get vehicle color based on state and behavior."""
        if is_followed:
            return self.colors['vehicle_followed'], True
        elif is_selected:
            return self.colors['vehicle_selected'], True
        elif detection.is_queued:
            # Different shades of red based on queue duration
            base_color = self.colors['vehicle_queued']
            # Could add pulsing effect for long queues
            return base_color, False
        else:
            # Color based on speed (green=fast, yellow=medium, red=slow)
            speed = detection.speed_kmh or 0
            if speed > 30:
                color = (0, 200, 0)  # Green - free flow
            elif speed > 10:
                color = (0, 165, 255)  # Orange - moderate
            else:
                color = (0, 100, 255)  # Red/orange - slow
            return color, speed < 15  # Highlight slow vehicles

    def draw_vehicle_uniform(
        self,
        bev_canvas: np.ndarray,
        detection: DetectionRecord
    ) -> None:
        """
        Draw a single vehicle on the BEV canvas with uniform styling (no selection/follow mode).
        Similar to the pipeline minimap style.

        Args:
            bev_canvas: The BEV image to draw on
            detection: DetectionRecord containing vehicle data
        """
        if not detection.world_coords or detection.track_id is None:
            return

        wx, wy = detection.world_coords

        # Check if vehicle is within BEV view bounds
        bev_x, bev_y = self.world_to_bev(wx, wy)
        if not (0 <= bev_x < self.bev_width and 0 <= bev_y < self.bev_height):
            return

        # Use behavioral color coding: green=fast, yellow=medium, red=slow
        color, is_highlighted = self.get_vehicle_color(detection, False, False)

        # Calculate vehicle dimensions in pixels
        length_px = max(4, int(self.vehicle_length / self.meters_per_pixel))
        width_px = max(3, int(self.vehicle_width / self.meters_per_pixel))

        # Determine heading for vehicle orientation
        heading_deg = detection.heading_deg if hasattr(detection, 'heading_deg') else None

        # Create a more realistic vehicle shape with heading
        if heading_deg is not None:
            self._draw_modern_vehicle(
                bev_canvas, bev_x, bev_y, length_px, width_px,
                heading_deg, color, self.colors['accent'], is_highlighted,
                detection.track_id, getattr(detection, 'class_name', None)
            )
        else:
            # Fallback to circle if no heading
            radius = max(3, int(min(length_px, width_px) / 2))
            cv2.circle(bev_canvas, (bev_x, bev_y), radius, color, -1)
            if is_highlighted:
                cv2.circle(bev_canvas, (bev_x, bev_y), radius + 2, self.colors['accent'], 2)

        # Draw track ID next to the vehicle
        if detection.track_id is not None:
            if heading_deg is not None:
                # Position ID at rear of vehicle for better visibility
                heading_rad = math.radians(heading_deg)
                cos_h = math.cos(heading_rad)
                sin_h = math.sin(heading_rad)
                offset = length_px // 2 + 5
                id_x = int(bev_x - offset * cos_h)
                id_y = int(bev_y - offset * sin_h)
            else:
                id_x, id_y = bev_x, bev_y - 10

            # Draw background for better readability
            text = str(detection.track_id)
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.4
            thickness = 1
            (text_width, text_height), baseline = cv2.getTextSize(text, font, font_scale, thickness)

            cv2.rectangle(
                bev_canvas,
                (id_x - 2, id_y - text_height - 2),
                (id_x + text_width + 2, id_y + 2),
                (0, 0, 0),
                -1
            )
            cv2.putText(
                bev_canvas,
                text,
                (id_x, id_y),
                font,
                font_scale,
                self.colors['text'],
                thickness,
                cv2.LINE_AA
            )

        # Draw enhanced trajectory if available (simplified)
        if detection.world_trajectory and len(detection.world_trajectory) > 1:
            self._draw_enhanced_trajectory_uniform(bev_canvas, detection.world_trajectory)

    def _draw_enhanced_trajectory_uniform(
        self,
        bev_canvas: np.ndarray,
        world_trajectory: List[Tuple[float, float]]
    ) -> None:
        """Draw enhanced trajectory with uniform styling."""
        if len(world_trajectory) < 2:
            return

        # Convert world points to BEV pixels
        bev_points = []
        for wx, wy in world_trajectory:
            bev_x, bev_y = self.world_to_bev(wx, wy)
            if 0 <= bev_x < self.bev_width and 0 <= bev_y < self.bev_height:
                bev_points.append([bev_x, bev_y])

        if len(bev_points) < 2:
            return

        points = np.array(bev_points, dtype=np.int32)

        # Draw trajectory with consistent styling
        # Pre-compute points as tuples for faster access
        point_tuples = [tuple(point) for point in points]

        for i in range(1, len(point_tuples)):
            cv2.line(
                bev_canvas,
                point_tuples[i-1],
                point_tuples[i],
                (100, 200, 255),  # Light blue like trajectory color
                1,
                cv2.LINE_AA
            )

    def _draw_modern_vehicle(
        self,
        bev_canvas: np.ndarray,
        center_x: int,
        center_y: int,
        length_px: int,
        width_px: int,
        heading_deg: Optional[float],
        color: Tuple[int, int, int],
        glow_color: Tuple[int, int, int],
        is_highlighted: bool,
        track_id: int,
        class_name: Optional[str] = None
    ) -> None:
        """Draw a modern styled vehicle with enhanced visual appeal."""
        # Create vehicle body as an elongated rectangle
        if heading_deg is not None:
            heading_rad = math.radians(heading_deg)
            cos_h = math.cos(heading_rad)
            sin_h = math.sin(heading_rad)

            # Calculate the four corners of the vehicle
            half_length = length_px // 2
            half_width = width_px // 2

            # Front points
            front_x1 = int(center_x + (-half_length * cos_h - half_width * sin_h))
            front_y1 = int(center_y + (-half_length * sin_h + half_width * cos_h))
            front_x2 = int(center_x + (-half_length * cos_h + half_width * sin_h))
            front_y2 = int(center_y + (-half_length * sin_h - half_width * cos_h))

            # Rear points
            rear_x1 = int(center_x + (half_length * cos_h - half_width * sin_h))
            rear_y1 = int(center_y + (half_length * sin_h + half_width * cos_h))
            rear_x2 = int(center_x + (half_length * cos_h + half_width * sin_h))
            rear_y2 = int(center_y + (half_length * sin_h - half_width * cos_h))

            # Create the vehicle polygon
            vehicle_points = np.array([
                [front_x1, front_y1],
                [front_x2, front_y2],
                [rear_x2, rear_y2],
                [rear_x1, rear_y1]
            ], dtype=np.int32)

            # Draw the vehicle body
            cv2.fillPoly(bev_canvas, [vehicle_points], color)

            # 3D effect with shading for highlighted vehicles
            if is_highlighted:
                # Add subtle gradient shading for premium look
                overlay = bev_canvas.copy()
                cv2.fillPoly(overlay, [vehicle_points], (255, 255, 255, 15))
                cv2.addWeighted(bev_canvas, 0.95, overlay, 0.05, 0, bev_canvas)

            # Add wheel details (makes vehicles look more realistic)
            wheel_radius = max(1, int(0.3 / self.meters_per_pixel))
            wheel_spacing = length_px * 0.25

            # Calculate wheel positions
            fl_wheel = (
                int(center_x + ((-half_length + wheel_spacing) * cos_h - (half_width + 2) * sin_h)),
                int(center_y + ((-half_length + wheel_spacing) * sin_h + (half_width + 2) * cos_h))
            )
            fr_wheel = (
                int(center_x + ((-half_length + wheel_spacing) * cos_h - (half_width + 2) * sin_h)),
                int(center_y + ((-half_length + wheel_spacing) * sin_h - (half_width + 2) * cos_h))
            )
            rl_wheel = (
                int(center_x + ((half_length - wheel_spacing) * cos_h - (half_width + 2) * sin_h)),
                int(center_y + ((half_length - wheel_spacing) * sin_h + (half_width + 2) * cos_h))
            )
            rr_wheel = (
                int(center_x + ((half_length - wheel_spacing) * cos_h - (half_width + 2) * sin_h)),
                int(center_y + ((half_length - wheel_spacing) * sin_h - (half_width + 2) * cos_h))
            )

            # Draw wheels
            for wheel_pos in [fl_wheel, fr_wheel, rl_wheel, rr_wheel]:
                cv2.circle(bev_canvas, wheel_pos, wheel_radius, (20, 20, 20), -1)
                cv2.circle(bev_canvas, wheel_pos, wheel_radius - 1, (50, 50, 50), -1)
                # Add rim detail
                cv2.circle(bev_canvas, wheel_pos, max(1, wheel_radius - 2), (100, 100, 100), -1)

            # Add roof antenna for certain vehicle types
            if class_name in ['bus', 'truck']:
                antenna_length = int(1.5 / self.meters_per_pixel)
                ant_x = int(center_x - antenna_length * sin_h)
                ant_y = int(center_y + antenna_length * cos_h)
                cv2.line(bev_canvas, (center_x, center_y), (ant_x, ant_y), (100, 100, 100), 2)
                cv2.circle(bev_canvas, (ant_x, ant_y), 2, (200, 200, 200), -1)

            # Add highlights for modern look
            if is_highlighted:
                # Outer glow effect
                glow_points = vehicle_points.astype(np.float32)
                # Expand points slightly for glow
                center_point = np.array([center_x, center_y], dtype=np.float32)
                glow_points = center_point + (glow_points - center_point) * 1.2
                glow_points = glow_points.astype(np.int32)
                cv2.polylines(bev_canvas, [glow_points], True, glow_color, 2)

                # Inner highlight
                highlight_points = vehicle_points.astype(np.float32)
                highlight_points = center_point + (highlight_points - center_point) * 0.7
                highlight_points = highlight_points.astype(np.int32)
                cv2.polylines(bev_canvas, [highlight_points], False, (255, 255, 255, 30), 2)

            # Draw heading indicator (more modern)
            if heading_deg is not None:
                # Front indicator (triangle pointing forward)
                front_length = length_px // 2 + 2
                front_x = int(center_x + front_length * cos_h)
                front_y = int(center_y + front_length * sin_h)

                # Draw a small triangle at front
                triangle_size = max(3, width_px // 2)
                tri_points = np.array([
                    [front_x, front_y],
                    [int(front_x - triangle_size * sin_h), int(front_y + triangle_size * cos_h)],
                    [int(front_x + triangle_size * sin_h), int(front_y - triangle_size * cos_h)]
                ], dtype=np.int32)
                cv2.fillPoly(bev_canvas, [tri_points], self.colors['heading_line'])

            # Draw track ID with modern styling
            self._draw_track_id_modern(
                bev_canvas, center_x, center_y, track_id,
                length_px, width_px, heading_deg
            )
        else:
            # Fallback to circle if no heading
            radius = max(3, int(min(length_px, width_px) / 2))
            cv2.circle(bev_canvas, (center_x, center_y), radius, color, -1)
            if is_highlighted:
                cv2.circle(bev_canvas, (center_x, center_y), radius + 2, glow_color, 2)
            cv2.putText(
                bev_canvas,
                str(track_id),
                (center_x - radius//2, center_y + radius//2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                self.colors['text'],
                1
            )

    def _draw_track_id_modern(
        self,
        bev_canvas: np.ndarray,
        center_x: int,
        center_y: int,
        track_id: int,
        length_px: int,
        width_px: int,
        heading_deg: Optional[float]
    ) -> None:
        """Draw track ID with modern styling."""
        # Position ID at the rear of the vehicle for better visibility
        if heading_deg is not None:
            heading_rad = math.radians(heading_deg)
            cos_h = math.cos(heading_rad)
            sin_h = math.sin(heading_rad)

            # Position at rear-center
            offset = length_px // 2 + 5
            id_x = int(center_x - offset * cos_h)
            id_y = int(center_y - offset * sin_h)
        else:
            id_x, id_y = center_x, center_y - 10

        # Create background for better readability
        text = str(track_id)
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.5
        thickness = 1
        (text_width, text_height), baseline = cv2.getTextSize(text, font, font_scale, thickness)

        # Background rectangle
        padding = 2
        cv2.rectangle(
            bev_canvas,
            (id_x - padding, id_y - text_height - padding),
            (id_x + text_width + padding, id_y + padding),
            (0, 0, 0),
            -1
        )
        cv2.rectangle(
            bev_canvas,
            (id_x - padding, id_y - text_height - padding),
            (id_x + text_width + padding, id_y + padding),
            (40, 40, 60),
            1
        )

        # Text with modern styling
        cv2.putText(
            bev_canvas,
            text,
            (id_x, id_y),
            font,
            font_scale,
            self.colors['text'],
            thickness,
            cv2.LINE_AA
        )

    def _draw_enhanced_trajectory(
        self,
        bev_canvas: np.ndarray,
        world_trajectory: List[Tuple[float, float]]
    ) -> None:
        """Draw enhanced trajectory with modern styling."""
        if len(world_trajectory) < 2:
            return

        # Convert world points to BEV pixels
        bev_points = []
        for wx, wy in world_trajectory:
            bev_x, bev_y = self.world_to_bev(wx, wy)
            if 0 <= bev_x < self.bev_width and 0 <= bev_y < self.bev_height:
                bev_points.append([bev_x, bev_y])

        if len(bev_points) < 2:
            return

        points = np.array(bev_points, dtype=np.int32)

        # Pre-compute colors and thicknesses for efficiency
        colors = []
        thicknesses = []
        for i in range(1, len(points)):
            # Calculate alpha based on position in trajectory (newer = more visible)
            alpha = i / len(points)
            intensity = int(100 + 155 * alpha)  # 100 to 255

            # Create color with varying intensity
            traj_color = (
                min(255, int(self.colors['trajectory'][0] * intensity / 255)),
                min(255, int(self.colors['trajectory'][1] * intensity / 255)),
                min(255, int(self.colors['trajectory'][2] * intensity / 255))
            )

            # Vary thickness based on recency
            thickness = 1 + int(2 * alpha)  # 1 to 3 pixels

            colors.append(traj_color)
            thicknesses.append(thickness)

        # Draw trajectory with pre-computed values
        for i in range(1, len(points)):
            cv2.line(
                bev_canvas,
                tuple(points[i-1]),
                tuple(points[i]),
                colors[i-1],
                thicknesses[i-1],
                cv2.LINE_AA
            )

    def _draw_professional_overlay(self, bev_canvas: np.ndarray, detections: List[DetectionRecord]):
        """Draw professional-grade information overlay."""
        h, w = bev_canvas.shape[:2]

        # Semi-transparent background for stats
        stats_overlay = bev_canvas.copy()
        cv2.rectangle(stats_overlay, (10, 10), (200, 80), (0, 0, 0), -1)
        cv2.addWeighted(bev_canvas, 0.7, stats_overlay, 0.3, 0, bev_canvas)

        # Title
        cv2.putText(bev_canvas, "TRAFFIC MONITOR", (15, 25),
                    cv2.FONT_HERSHEY_DUPLEX, 0.5, self.colors['accent'], 1)

        # Stats
        stats = [
            f"VEHICLES: {len(detections):02d}",
            f"AVG SPEED: {np.mean([d.speed_kmh or 0 for d in detections]):.1f} KM/H",
            f"DENSITY: {len(detections) / ((self.bev_world_width * self.bev_world_height) / 10000):.1f}/HA"
        ]

        for i, stat in enumerate(stats):
            cv2.putText(bev_canvas, stat, (15, 40 + i * 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, self.colors['text'], 1)

        # Compass/North indicator
        compass_size = 20
        compass_x, compass_y = w - 30, 30
        cv2.circle(bev_canvas, (compass_x, compass_y), compass_size, (40, 40, 50), -1)
        cv2.circle(bev_canvas, (compass_x, compass_y), compass_size, (80, 80, 100), 2)
        cv2.line(bev_canvas, (compass_x, compass_y - compass_size),
                 (compass_x, compass_y - compass_size//2), (220, 220, 255), 2)
        cv2.putText(bev_canvas, "N", (compass_x - 4, compass_y + 6),
                    cv2.FONT_HERSHEY_DUPLEX, 0.4, (220, 220, 255), 1)

        # Scale bar (50 meters)
        scale_length = int(50 / self.meters_per_pixel)
        scale_x, scale_y = w - 60, h - 25
        cv2.line(bev_canvas, (scale_x, scale_y), (scale_x + scale_length, scale_y),
                 (220, 220, 255), 3)
        cv2.putText(bev_canvas, "50m", (scale_x + scale_length//2 - 10, scale_y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (220, 220, 255), 1)

    def render_bev(
        self,
        detections: List[DetectionRecord],
        show_lane_metrics: Dict[str, Dict[str, Any]] = None
    ) -> np.ndarray:
        """
        Render the complete BEV scene showing all vehicles uniformly.

        Args:
            detections: List of DetectionRecord objects for current frame
            show_lane_metrics: Optional dictionary of per-lane metrics to display

        Returns:
            BEV image as numpy array
        """
        # Create BEV canvas
        bev_canvas = np.zeros((self.bev_height, self.bev_width, 3), dtype=np.uint8)

        # Draw road geography with modern styling
        self.draw_road_geometry(bev_canvas)

        # Draw all vehicles uniformly (no selection/follow mode)
        for detection in detections:
            self.draw_vehicle_uniform(bev_canvas, detection)

        # Add professional information overlay
        self._draw_professional_overlay(bev_canvas, detections)

        # Add enhanced lane metrics if provided
        if show_lane_metrics:
            self._draw_modern_lane_metrics(bev_canvas, show_lane_metrics)

        return bev_canvas

    def _draw_modern_legend(self, bev_canvas: np.ndarray) -> None:
        """Draw modern legend explaining symbols and colors."""
        h, w = bev_canvas.shape[:2]
        legend_width = 180
        legend_height = 120
        legend_x = w - legend_width - 10
        legend_y = h - legend_height - 10

        # Legend background with gradient effect
        legend_overlay = bev_canvas.copy()
        cv2.rectangle(
            legend_overlay,
            (legend_x, legend_y),
            (legend_x + legend_width, legend_y + legend_height),
            (0, 0, 0),
            -1
        )
        cv2.addWeighted(bev_canvas, 0.6, legend_overlay, 0.4, 0, bev_canvas)

        # Border
        cv2.rectangle(
            bev_canvas,
            (legend_x, legend_y),
            (legend_x + legend_width, legend_y + legend_height),
            (40, 40, 60),
            1
        )

        # Legend title with modern styling
        cv2.putText(
            bev_canvas,
            "LEGEND",
            (legend_x + 10, legend_y + 25),
            cv2.FONT_HERSHEY_DUPLEX,
            0.6,
            self.colors['accent'],
            1
        )

        # Legend items with modern icons
        legend_items = [
            ("●", self.colors['vehicle_normal'], "Normal Vehicle"),
            ("■", self.colors['vehicle_queued'], "Queued Vehicle"),
            ("◆", self.colors['vehicle_selected'], "Selected Vehicle"),
            ("◇", self.colors['vehicle_followed'], "Followed Vehicle"),
            ("▶", self.colors['heading_line'], "Heading"),
            ("~", self.colors['trajectory'], "Trajectory"),
        ]

        for i, (symbol, color, label) in enumerate(legend_items):
            y_offset = legend_y + 45 + (i * 20)

            # Symbol with modern styling
            cv2.putText(
                bev_canvas,
                symbol,
                (legend_x + 15, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1,
                cv2.LINE_AA
            )

            # Label
            cv2.putText(
                bev_canvas,
                label,
                (legend_x + 35, y_offset + 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                self.colors['text'],
                1,
                cv2.LINE_AA
            )

    def _draw_modern_lane_metrics(
        self,
        bev_canvas: np.ndarray,
        lane_metrics: Dict[str, Dict[str, Any]]
    ) -> None:
        """Draw per-lane metrics above the BEV with modern card styling."""
        h, w = bev_canvas.shape[:2]
        metrics_padding = 15
        metrics_width = w - 2 * metrics_padding
        metrics_height = 50
        metrics_x = metrics_padding
        metrics_y = metrics_padding

        # Metrics background with modern card styling
        metrics_overlay = bev_canvas.copy()
        cv2.rectangle(
            metrics_overlay,
            (metrics_x, metrics_y),
            (metrics_x + metrics_width, metrics_y + metrics_height),
            (0, 0, 0),
            -1
        )
        cv2.addWeighted(bev_canvas, 0.7, metrics_overlay, 0.3, 0, bev_canvas)

        # Border
        cv2.rectangle(
            bev_canvas,
            (metrics_x, metrics_y),
            (metrics_x + metrics_width, metrics_y + metrics_height),
            (40, 40, 60),
            1
        )

        # Title
        cv2.putText(
            bev_canvas,
            "LANE METRICS",
            (metrics_x + 10, metrics_y + 20),
            cv2.FONT_HERSHEY_DUPLEX,
            0.5,
            self.colors['accent'],
            1
        )

        # Metrics content - distributed horizontally
        if lane_metrics:
            # Calculate space per lane
            lane_count = len(lane_metrics)
            if lane_count > 0:
                space_per_lane = metrics_width // lane_count
                x_pos = metrics_x + 10

                for lane_id, metrics in lane_metrics.items():
                    count = metrics.get('count', 0)
                    occupancy = metrics.get('occupancy', 0.0)
                    queue = metrics.get('queue', 0)

                    # Create metric text
                    metric_text = f"{lane_id}: {count}"

                    # Draw lane ID
                    cv2.putText(
                        bev_canvas,
                        f"{lane_id}:",
                        (x_pos, metrics_y + 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4,
                        self.colors['text'],
                        1
                    )

                    # Draw count with color coding
                    count_color = self.colors['vehicle_normal']
                    if queue > 0:
                        count_color = self.colors['vehicle_queued']  # Red if queued
                    elif occupancy > 70:
                        count_color = self.colors['vehicle_followed']  # Orange if congested

                    cv2.putText(
                        bev_canvas,
                        f" {count}",
                        (x_pos + 30, metrics_y + 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.4,
                        count_color,
                        1
                    )

                    # Add occupancy bar underneath
                    bar_y = metrics_y + 35
                    bar_width = 40
                    bar_height = 4
                    bar_fill = int((occupancy / 100.0) * bar_width)

                    # Background bar
                    cv2.rectangle(
                        bev_canvas,
                        (x_pos, bar_y),
                        (x_pos + bar_width, bar_y + bar_height),
                        (30, 30, 40),
                        -1
                    )
                    # Fill bar
                    cv2.rectangle(
                        bev_canvas,
                        (x_pos, bar_y),
                        (x_pos + bar_fill, bar_y + bar_height),
                        count_color,
                        -1
                    )

                    x_pos += space_per_lane

    def set_selection(self, track_id: Optional[int]) -> None:
        """Set the selected track ID.
        Note: Selection functionality has been removed for automatic BEV updates.
        This method is kept for backward compatibility but no longer has any effect.
        """
        # Selection state removed - BEV now shows all vehicles automatically
        pass

    def set_follow_mode(self, enabled: bool) -> None:
        """Enable or disable follow mode.
        Note: Follow mode functionality has been removed for automatic BEV updates.
        This method is kept for backward compatibility but no longer has any effect.
        """
        # Follow mode and selection state removed - BEV now shows all vehicles automatically
        pass

    def handle_click(self, bev_x: int, bev_y: int, detections: List[DetectionRecord]) -> Optional[int]:
        """
        Handle a click on the BEV canvas and return the clicked track ID.

        Args:
            bev_x: X coordinate of click in BEV pixels
            bev_y: Y coordinate of click in BEV pixels
            detections: List of current detections for hit testing

        Returns:
            Track ID of clicked vehicle, or None if no vehicle clicked
        """
        # Convert BEV click to world coordinates
        world_x, world_y = self.bev_to_world(bev_x, bev_y)

        # Find closest vehicle within a threshold
        min_distance = float('inf')
        closest_track_id = None
        threshold_meters = 2.5  # 2.5 meter threshold for clicking (increased for better usability)

        for detection in detections:
            if not detection.world_coords or detection.track_id is None:
                continue

            wx, wy = detection.world_coords
            distance = math.hypot(world_x - wx, world_y - wy)

            if distance < min_distance and distance < threshold_meters:
                min_distance = distance
                closest_track_id = detection.track_id

        return closest_track_id