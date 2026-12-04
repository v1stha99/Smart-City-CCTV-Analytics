"""
Physics Engine (Days 21-23).
Computes metric ground speeds with Exponential Moving Average (EMA) smoothing
and evaluates queue lengths within defined spatial zones.
"""

from __future__ import annotations
import collections
import math
from typing import Dict, List, Optional, Tuple, Deque
import cv2
import numpy as np

from src.schema import DetectionRecord, FrameTelemetry
from src.utils.logger import setup_logger

logger = setup_logger("physics")


class SpeedEstimator:
    """
    Computes real-world vehicle velocities (km/h) from consecutive homography coordinates.
    Employs an Exponential Moving Average (EMA) filter to suppress frame-to-frame pixel jitter.
    """

    def __init__(
        self,
        min_window_frames: int = 3,
        max_window_frames: int = 10,
        ema_alpha: float = 0.35,
        max_speed_kmh: float = 160.0
    ):
        self.min_window_frames = min_window_frames
        self.max_window_frames = max_window_frames
        self.ema_alpha = ema_alpha
        self.max_speed_kmh = max_speed_kmh

        # History per track_id: deque of (X_m, Y_m, timestamp)
        self.position_history: Dict[int, Deque[Tuple[float, float, float]]] = collections.defaultdict(
            lambda: collections.deque(maxlen=self.max_window_frames)
        )
        # Smoothed speed memory: {track_id: smoothed_kmh}
        self.smoothed_speeds: Dict[int, float] = {}

    def update_speed(
        self,
        track_id: int,
        world_coords: Tuple[float, float],
        timestamp: float
    ) -> float:
        """
        Calculates and updates the smoothed speed in km/h for a given tracked object.
        """
        history = self.position_history[track_id]
        history.append((world_coords[0], world_coords[1], timestamp))

        if len(history) < self.min_window_frames:
            return 0.0

        # Calculate delta between earliest and latest in the window
        x0, y0, t0 = history[0]
        xk, yk, tk = history[-1]

        dt = tk - t0
        if dt <= 0.001:
            return self.smoothed_speeds.get(track_id, 0.0)

        distance_m = math.hypot(xk - x0, yk - y0)
        speed_mps = distance_m / dt
        speed_kmh = speed_mps * 3.6

        # Outlier rejection for sudden jumps or edge artifacts
        if speed_kmh > self.max_speed_kmh:
            speed_kmh = self.smoothed_speeds.get(track_id, 0.0)

        # Apply Exponential Moving Average (EMA) filter
        if track_id in self.smoothed_speeds:
            smoothed = (self.ema_alpha * speed_kmh) + ((1.0 - self.ema_alpha) * self.smoothed_speeds[track_id])
        else:
            smoothed = speed_kmh

        self.smoothed_speeds[track_id] = round(smoothed, 1)
        return self.smoothed_speeds[track_id]

    def prune(self, active_track_ids: List[int]) -> None:
        """Removes stale history to maintain bounded memory (Day 29)."""
        active_set = set(active_track_ids)
        for tid in list(self.position_history.keys()):
            if tid not in active_set and len(self.position_history) > 200:
                del self.position_history[tid]
                self.smoothed_speeds.pop(tid, None)


class QueueEstimator:
    """
    Evaluates vehicle queue formation in designated metric road zones.
    Flags stopped or crawling vehicles (v < speed_threshold) situated inside the zone.
    """

    def __init__(
        self,
        zone_polygon_meters: Optional[List[Tuple[float, float]]] = None,
        speed_threshold_kmh: float = 5.0,
        moderate_threshold: int = 2,
        high_threshold: int = 4
    ):
        # Default: 7m wide road x 15m waiting zone (e.g. Y from 15m to 30m)
        self.zone_polygon_meters = zone_polygon_meters or [
            (0.0, 15.0),
            (7.0, 15.0),
            (7.0, 30.0),
            (0.0, 30.0)
        ]
        self.speed_threshold_kmh = speed_threshold_kmh
        self.moderate_threshold = moderate_threshold
        self.high_threshold = high_threshold

        self.np_polygon = np.array(self.zone_polygon_meters, dtype=np.float32).reshape((-1, 1, 2))

    def is_inside_zone(self, world_coords: Tuple[float, float]) -> bool:
        """Point-in-polygon test using OpenCV."""
        pt = (float(world_coords[0]), float(world_coords[1]))
        res = cv2.pointPolygonTest(self.np_polygon, pt, measureDist=False)
        return res >= 0

    def evaluate(self, detections: List[DetectionRecord]) -> Tuple[int, str]:
        """
        Evaluates active detections, flags queued vehicles, and returns:
        (queue_count, congestion_level)
        """
        queue_count = 0

        for det in detections:
            if not det.world_coords or det.speed_kmh is None:
                continue

            in_zone = self.is_inside_zone(det.world_coords)
            is_slow = det.speed_kmh < self.speed_threshold_kmh

            if in_zone and is_slow:
                det.is_queued = True
                queue_count += 1
            else:
                det.is_queued = False

        # Classify congestion
        if queue_count >= self.high_threshold:
            congestion = "HIGH"
        elif queue_count >= self.moderate_threshold:
            congestion = "MODERATE"
        else:
            congestion = "LOW"

        return queue_count, congestion


class IncidentDetector:
    """
    Detects highway safety incidents including:
    - Time-to-Collision (TTC) & Tailgating
    - Stalled / Stationary Vehicle Hazards
    - Sudden Braking / Shockwave Anomalies
    - Environmental Emission Index (CO2 estimation)
    """

    def __init__(
        self,
        ttc_threshold_seconds: float = 1.5,
        stalled_speed_threshold_kmh: float = 3.0,
        stalled_time_threshold_seconds: float = 3.0,
        deceleration_threshold_mps2: float = 4.0,
        idling_emission_rate_gps: float = 0.5,  # grams CO2 per second per idling vehicle
        congestion_emission_factor: float = 2.0  # multiplier for stop-and-go vs smooth flow
    ):
        self.ttc_threshold_seconds = ttc_threshold_seconds
        self.stalled_speed_threshold_kmh = stalled_speed_threshold_kmh
        self.stalled_time_threshold_seconds = stalled_time_threshold_seconds
        self.deceleration_threshold_mps2 = deceleration_threshold_mps2
        self.idling_emission_rate_gps = idling_emission_rate_gps
        self.congestion_emission_factor = congestion_emission_factor

        # History for tracking vehicle states over time
        # {track_id: {
        #   'positions': deque of (timestamp, x, y),
        #   'speeds': deque of (timestamp, speed_kmh),
        #   'stalled_start': timestamp when stalled state began (or None),
        #   'last_speed': last known speed in m/s
        # }}
        self.vehicle_history: Dict[int, Dict] = {}

        # Lane mapping for organizing vehicles by lane/direction
        # Using lane_id from DetectionRecord when available

    def _get_vehicle_lane(self, det: DetectionRecord) -> Optional[str]:
        """Extract lane identifier from detection, defaulting to unknown."""
        return det.lane_id or "unknown"

    def _is_same_lane_and_direction(self, det1: DetectionRecord, det2: DetectionRecord) -> bool:
        """Check if two vehicles are in the same lane and moving in same direction."""
        lane1 = self._get_vehicle_lane(det1)
        lane2 = self._get_vehicle_lane(det2)

        # Must be in same lane
        if lane1 != lane2:
            return False

        # Check direction compatibility (both moving same way)
        dir1 = det1.direction or "unknown"
        dir2 = det2.direction or "unknown"

        # If either direction is unknown, we can't confirm same direction
        if dir1 == "unknown" or dir2 == "unknown":
            return lane1 == lane2  # At least same lane

        # Both known directions - check if they're compatible
        # Normalize to Northbound/Southbound or similar
        return (dir1.startswith("N") and dir2.startswith("N")) or \
               (dir1.startswith("S") and dir2.startswith("S")) or \
               (dir1 == dir2)  # Exact match fallback

    def compute_ttc(self, detections: List[DetectionRecord]) -> List[Dict]:
        """
        Compute Time-to-Collision for vehicles in same lane/direction.
        Returns list of TTC incidents with details.
        """
        incidents = []

        # Group vehicles by lane/direction
        lane_groups: Dict[str, List[DetectionRecord]] = {}
        for det in detections:
            if not det.world_coords or det.speed_kmh is None or det.track_id is None:
                continue

            lane_key = self._get_vehicle_lane(det)
            if lane_key not in lane_groups:
                lane_groups[lane_key] = []
            lane_groups[lane_key].append(det)

        # Process each lane group
        for lane_key, vehicles in lane_groups.items():
            # Sort by position along the lane (using Y coordinate for simplicity)
            # In highway scenes, vehicles moving same direction should have ordered Y positions
            vehicles_sorted = sorted(vehicles, key=lambda v: v.world_coords[1] if v.world_coords else 0)

            # Check each pair of consecutive vehicles (following relationships)
            for i in range(len(vehicles_sorted) - 1):
                lead_vehicle = vehicles_sorted[i]      # Ahead vehicle
                follow_vehicle = vehicles_sorted[i + 1]  # Behind vehicle

                # Only check if following vehicle is actually behind (not applicable for opposite directions)
                if not self._is_same_lane_and_direction(lead_vehicle, follow_vehicle):
                    continue

                # Calculate headway distance (2D distance in world coordinates)
                if lead_vehicle.world_coords and follow_vehicle.world_coords:
                    lead_x, lead_y = lead_vehicle.world_coords
                    follow_x, follow_y = follow_vehicle.world_coords

                    # For highway following, we care more about longitudinal distance
                    # Assuming Y is the direction of travel (adjust based on your coordinate system)
                    headway_distance = abs(follow_y - lead_y)  # Simplified - could use actual path distance

                    # Relative closing speed (negative if following faster = closing gap)
                    lead_speed_mps = (lead_vehicle.speed_kmh or 0) / 3.6
                    follow_speed_mps = (follow_vehicle.speed_kmh or 0) / 3.6
                    relative_speed = follow_speed_mps - lead_speed_mps  # Positive = closing gap

                    # Avoid division by zero or negative relative speed (diverging)
                    if relative_speed > 0.1:  # Meaningful closing speed
                        ttc = headway_distance / relative_speed

                        if ttc < self.ttc_threshold_seconds:
                            incidents.append({
                                'type': 'TTC_TAILGATING',
                                'severity': 'CRITICAL' if ttc < 1.0 else 'WARNING',
                                'frame_id': follow_vehicle.frame_id,
                                'timestamp': follow_vehicle.timestamp,
                                'track_id': follow_vehicle.track_id,
                                'lead_track_id': lead_vehicle.track_id,
                                'ttc_seconds': round(ttc, 2),
                                'headway_distance_m': round(headway_distance, 2),
                                'relative_speed_mps': round(relative_speed, 2),
                                'follow_speed_kmh': follow_vehicle.speed_kmh,
                                'lead_speed_kmh': lead_vehicle.speed_kmh,
                                'description': f'Vehicle {follow_vehicle.track_id} approaching vehicle {lead_vehicle.track_id} with TTC {ttc:.2f}s',
                                'lane': lane_key
                            })

        return incidents

    def detect_stalled_vehicles(self, detections: List[DetectionRecord], frame_id: int) -> List[Dict]:
        """
        Detect vehicles that have stalled (< 3 km/h for > 3 seconds) in active travel lanes.
        """
        incidents = []
        current_time = detections[0].timestamp if detections else 0

        for det in detections:
            if det.track_id is None or det.world_coords is None or det.speed_kmh is None:
                continue

            # Only consider vehicles in active travel lanes (not queued/jammed)
            # For now, we'll check all non-queued vehicles - could refine with zone checking
            is_queued = getattr(det, 'is_queued', False)
            speed_kmh = det.speed_kmh or 0

            # Initialize history for new tracks
            if det.track_id not in self.vehicle_history:
                self.vehicle_history[det.track_id] = {
                    'positions': collections.deque(maxlen=30),
                    'speeds': collections.deque(maxlen=30),
                    'stalled_start': None,
                    'last_speed': speed_kmh / 3.6  # Convert to m/s
                }

            history = self.vehicle_history[det.track_id]
            history['positions'].append((current_time, det.world_coords[0], det.world_coords[1]))
            history['speeds'].append((current_time, speed_kmh))

            # Check if vehicle is stalled (below threshold)
            is_currently_stalled = speed_kmh < self.stalled_speed_threshold_kmh

            if is_currently_stalled and not is_queued:
                # Vehicle is stalled - check if it's been stalled long enough
                if history['stalled_start'] is None:
                    # Just started stalling
                    history['stalled_start'] = current_time
                elif (current_time - history['stalled_start']) > self.stalled_time_threshold_seconds:
                    # Has been stalled long enough - report incident
                    incidents.append({
                        'type': 'STALLED_VEHICLE',
                        'severity': 'WARNING',
                        'frame_id': frame_id,
                        'timestamp': current_time,
                        'track_id': det.track_id,
                        'stalled_duration_seconds': round(current_time - history['stalled_start'], 2),
                        'speed_kmh': round(speed_kmh, 2),
                        'world_coords': det.world_coords,
                        'description': f'Vehicle {det.track_id} stalled for {current_time - history["stalled_start"]:.1f}s at {speed_kmh:.1f} km/h',
                        'lane': self._get_vehicle_lane(det)
                    })
            else:
                # Vehicle is moving or queued - reset stalled timer
                history['stalled_start'] = None

            history['last_speed'] = speed_kmh / 3.6  # Store in m/s for deceleration calc

        # Clean up history for tracks no longer present
        active_track_ids = {det.track_id for det in detections if det.track_id is not None}
        for track_id in list(self.vehicle_history.keys()):
            if track_id not in active_track_ids:
                del self.vehicle_history[track_id]

        return incidents

    def detect_rapid_deceleration(self, detections: List[DetectionRecord]) -> List[Dict]:
        """
        Detect vehicles decelerating at > 4.0 m/s² (emergency braking event).
        """
        incidents = []

        for det in detections:
            if det.track_id is None or det.speed_kmh is None:
                continue

            # Initialize history if needed
            if det.track_id not in self.vehicle_history:
                self.vehicle_history[det.track_id] = {
                    'positions': collections.deque(maxlen=30),
                    'speeds': collections.deque(maxlen=30),
                    'stalled_start': None,
                    'last_speed': det.speed_kmh / 3.6
                }

            history = self.vehicle_history[det.track_id]
            current_speed_mps = det.speed_kmh / 3.6
            last_speed_mps = history.get('last_speed', current_speed_mps)

            # We need time delta to compute acceleration
            # For simplicity, using last speed from history (assumes ~constant frame rate)
            # A better approach would store timestamps with speeds
            if len(history['speeds']) >= 2:
                # Get two most recent speed readings with timestamps
                recent_speeds = list(history['speeds'])[-2:]
                if len(recent_speeds) == 2:
                    (t1, s1_kmh), (t2, s2_kmh) = recent_speeds
                    dt = t2 - t1
                    if dt > 0.001:  # Avoid division by zero
                        s1_mps = s1_kmh / 3.6
                        s2_mps = s2_kmh / 3.6
                        deceleration = (s2_mps - s1_mps) / dt  # Negative = deceleration

                        if deceleration < -self.deceleration_threshold_mps2:  # Strong deceleration
                            incidents.append({
                                'type': 'RAPID_DECELERATION',
                                'severity': 'CRITICAL' if deceleration < -6.0 else 'WARNING',
                                'frame_id': det.frame_id,
                                'timestamp': det.timestamp,
                                'track_id': det.track_id,
                                'deceleration_mps2': round(deceleration, 2),
                                'speed_start_kmh': round(s1_kmh, 2),
                                'speed_end_kmh': round(s2_kmh, 2),
                                'world_coords': det.world_coords,
                                'description': f'Vehicle {det.track_id} braking hard at {abs(deceleration):.1f} m/s²',
                                'lane': self._get_vehicle_lane(det)
                            })

            # Update last speed
            history['last_speed'] = current_speed_mps

        return incidents

    def estimate_carbon_emissions(self, queued_count: int, duration_seconds: float) -> float:
        """
        Estimate excess grams of CO2 emitted due to stop-and-go congestion and idling vehicles.
        Returns estimated excess CO2 in grams.
        """
        # Base emissions from idling vehicles in queue
        idling_emissions = queued_count * self.idling_emission_rate_gps * duration_seconds

        # Additional emissions from stop-and-go acceleration/deceleration cycles
        # Simplified model: congestion increases emissions by factor
        congestion_emissions = idling_emissions * (self.congestion_emission_factor - 1)

        total_excess_emissions = idling_emissions + congestion_emissions
        return round(total_excess_emissions, 2)

    def evaluate(self, detections: List[DetectionRecord], frame_id: int) -> Dict:
        """
        Main evaluation method that runs all incident detection algorithms.
        Returns dictionary with all incidents and CO2 estimate.
        """
        # Run all detection algorithms
        ttc_incidents = self.compute_ttc(detections)
        stalled_incidents = self.detect_stalled_vehicles(detections, frame_id)
        deceleration_incidents = self.detect_rapid_deceleration(detections)

        # Combine all incidents
        all_incidents = ttc_incidents + stalled_incidents + deceleration_incidents

        # Estimate CO2 emissions (need queue count from somewhere - we'll get it from detections)
        queued_count = sum(1 for det in detections if getattr(det, 'is_queued', False))
        # Estimate duration based on frame rate - assuming ~20 FPS, so ~0.05s per frame
        # In reality, we'd want actual time duration, but this is a rough estimate
        frame_duration = 0.05  # seconds per frame at 20 FPS
        co2_estimate = self.estimate_carbon_emissions(queued_count, frame_duration)

        return {
            'incidents': all_incidents,
            'co2_excess_g': co2_estimate,
            'queued_count': queued_count,
            'ttc_count': len(ttc_incidents),
            'stalled_count': len(stalled_incidents),
            'deceleration_count': len(deceleration_incidents)
        }


# Updated QueueEstimator to work with new DetectionRecord structure (already compatible)
# SpeedEstimator also remains compatible

