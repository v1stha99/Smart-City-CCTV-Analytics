"""
Performance Profiling & Benchmark Tool (Day 37).
Profiles frame-by-frame latency breakdown across each stage of the CCTV analytics pipeline:
Video Decoding -> Detection -> Tracking -> Homography -> Physics -> Cloud Streaming.
"""

from __future__ import annotations
import os
import time
import json
import argparse
import numpy as np
from typing import Dict, List

from src.ingest import VideoIngestion, generate_synthetic_traffic_video
from src.pipeline import CCTVAnalyticsPipeline
from src.utils.logger import setup_logger

logger = setup_logger("benchmark")


class PipelineBenchmark:
    """Measures granular latency and identifies computational bottlenecks."""

    def __init__(self, config_path: str = "configs/config.yaml"):
        self.pipeline = CCTVAnalyticsPipeline.from_config(config_path)

    def run(self, video_path: str, max_frames: int = 60) -> Dict:
        if not os.path.exists(video_path):
            generate_synthetic_traffic_video(video_path, num_frames=max_frames)

        stage_timings: Dict[str, List[float]] = {
            "ingest_ms": [],
            "detect_ms": [],
            "track_ms": [],
            "homography_ms": [],
            "physics_ms": [],
            "stream_ms": [],
            "total_ms": []
        }

        with VideoIngestion(video_path) as stream:
            logger.info(f"Starting performance benchmark across {max_frames} frames...")
            frame_id = 0

            for frame_id, frame in stream.stream_frames():
                if frame_id >= max_frames:
                    break

                t_total_start = time.perf_counter()

                # Stage 1: Detection
                t0 = time.perf_counter()
                raw_telemetry = self.pipeline.detector.detect_frame(frame_id, frame)
                t_detect = (time.perf_counter() - t0) * 1000.0

                # Stage 2: Tracking
                t0 = time.perf_counter()
                tracked_records = self.pipeline.tracker.update(raw_telemetry.detections, frame, frame_id)
                t_track = (time.perf_counter() - t0) * 1000.0

                # Stage 3: Homography
                t0 = time.perf_counter()
                speeds = []
                now = time.time()
                for rec in tracked_records:
                    foot_x = (rec.bbox.x1 + rec.bbox.x2) / 2.0
                    foot_y = rec.bbox.y2
                    rec.world_coords = self.pipeline.calibrator.transform_point(foot_x, foot_y)
                t_homography = (time.perf_counter() - t0) * 1000.0

                # Stage 4: Physics
                t0 = time.perf_counter()
                for rec in tracked_records:
                    if rec.track_id is not None and rec.world_coords:
                        spd = self.pipeline.speed_estimator.update_speed(rec.track_id, rec.world_coords, now)
                        rec.speed_kmh = spd
                        if spd > 0.0:
                            speeds.append(spd)
                queue_count, congestion = self.pipeline.queue_estimator.evaluate(tracked_records)
                t_physics = (time.perf_counter() - t0) * 1000.0

                # Stage 5: Streaming Dispatch
                t0 = time.perf_counter()
                if self.pipeline.publisher:
                    self.pipeline.publisher.publish(raw_telemetry)
                t_stream = (time.perf_counter() - t0) * 1000.0

                t_total = (time.perf_counter() - t_total_start) * 1000.0

                stage_timings["detect_ms"].append(t_detect)
                stage_timings["track_ms"].append(t_track)
                stage_timings["homography_ms"].append(t_homography)
                stage_timings["physics_ms"].append(t_physics)
                stage_timings["stream_ms"].append(t_stream)
                stage_timings["total_ms"].append(t_total)

        # Compute summary statistics
        summary = {}
        for stage, times in stage_timings.items():
            if times:
                summary[stage] = {
                    "mean_ms": round(float(np.mean(times)), 2),
                    "median_ms": round(float(np.median(times)), 2),
                    "p95_ms": round(float(np.percentile(times, 95)), 2),
                    "min_ms": round(float(np.min(times)), 2),
                    "max_ms": round(float(np.max(times)), 2),
                }

        total_mean = summary.get("total_ms", {}).get("mean_ms", 1.0)
        fps = round(1000.0 / total_mean, 1) if total_mean > 0 else 0.0
        summary["throughput_fps"] = fps

        return summary


def print_benchmark_report(summary: Dict, output_json: str = "data/output/benchmark_results.json"):
    """Prints a formatted report table and saves metrics."""
    os.makedirs(os.path.dirname(output_json), exist_ok=True)
    with open(output_json, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 65)
    print(" ⚡ SMART CITY CCTV ANALYTICS — PERFORMANCE PROFILING REPORT")
    print("=" * 65)
    print(f"{'Pipeline Stage':<22} | {'Mean (ms)':<10} | {'Median (ms)':<12} | {'P95 (ms)':<10}")
    print("-" * 65)
    for stage, metrics in summary.items():
        if stage == "throughput_fps":
            continue
        print(f"{stage:<22} | {metrics['mean_ms']:<10.2f} | {metrics['median_ms']:<12.2f} | {metrics['p95_ms']:<10.2f}")
    print("=" * 65)
    print(f" 🚀 Overall System Throughput: {summary.get('throughput_fps', 0.0)} FPS")
    print(f" 📁 Benchmark JSON saved to: {output_json}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Profile pipeline latency breakdown.")
    parser.add_argument("--source", type=str, default="data/raw/sample_traffic.mp4")
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--output", type=str, default="data/output/benchmark_results.json")
    args = parser.parse_args()

    bench = PipelineBenchmark()
    res = bench.run(args.source, max_frames=args.frames)
    print_benchmark_report(res, args.output)
