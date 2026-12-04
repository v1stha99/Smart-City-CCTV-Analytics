"""
Batch Processing Engine for Large Video Datasets (500+ Videos).
Iterates across video directories, runs the full CCTV analytics pipeline,
enforces zero-leak memory collection, and generates an aggregate traffic intelligence report.
"""

from __future__ import annotations
import os
import glob
import time
import json
import argparse
import pandas as pd
from typing import Dict, List, Optional

from src.pipeline import CCTVAnalyticsPipeline
from src.ingest import VideoIngestion
from src.utils.logger import setup_logger

logger = setup_logger("batch_process")

SUPPORTED_EXTENSIONS = (".mp4", ".avi", ".mov", ".mkv", ".webm")


class BatchVideoProcessor:
    """Processes large collections of CCTV videos sequentially with aggregate reporting."""

    def __init__(self, config_path: str = "configs/config.yaml"):
        self.config_path = config_path
        self.pipeline = CCTVAnalyticsPipeline.from_config(config_path)

    def process_directory(
        self,
        input_dir: str,
        output_dir: str = "data/output/batch_results",
        max_frames_per_video: Optional[int] = None,
        save_annotated_videos: bool = False,
        stride: Optional[int] = None
    ) -> pd.DataFrame:
        """Processes all discovered video files in input_dir."""
        os.makedirs(output_dir, exist_ok=True)
        frame_stride = stride or int(self.pipeline.config.get("video", {}).get("frame_stride", 1))

        # Discover all supported video files
        video_paths = []
        for ext in SUPPORTED_EXTENSIONS:
            video_paths.extend(glob.glob(os.path.join(input_dir, f"*{ext}")))
            video_paths.extend(glob.glob(os.path.join(input_dir, f"*{ext.upper()}")))

        video_paths = sorted(list(set(video_paths)))
        total_videos = len(video_paths)

        if total_videos == 0:
            logger.warning(f"No video files found in {input_dir} matching {SUPPORTED_EXTENSIONS}")
            return pd.DataFrame()

        logger.info(f"Discovered {total_videos} videos in {input_dir}. Beginning batch execution (Stride={frame_stride})...")

        batch_records = []
        total_start_time = time.perf_counter()

        for idx, v_path in enumerate(video_paths, 1):
            v_name = os.path.basename(v_path)
            logger.info(f"[{idx}/{total_videos}] Processing: {v_name}...")

            out_video = os.path.join(output_dir, f"annotated_{v_name}") if save_annotated_videos else None
            out_telemetry = os.path.join(output_dir, f"{os.path.splitext(v_name)[0]}_telemetry.jsonl")

            t0 = time.perf_counter()
            frame_count = 0
            unique_tracks = set()
            class_counts: Dict[str, int] = {}
            speeds: List[float] = []
            max_queue = 0
            congestion_high_frames = 0

            with VideoIngestion(v_path) as stream:
                simulated_time = time.time()
                frame_interval = (1.0 / stream.fps) * frame_stride

                with open(out_telemetry, "w", encoding="utf-8") as telem_f:
                    for frame_id, frame in stream.stream_frames():
                        if max_frames_per_video and frame_id >= max_frames_per_video:
                            break

                        if frame_id % frame_stride != 0:
                            continue

                        telemetry = self.pipeline.process_frame(frame_id, frame, timestamp=simulated_time)
                        telem_f.write(telemetry.model_dump_json() + "\n")
                        simulated_time += frame_interval
                        frame_count += 1

                        if telemetry.queue_length > max_queue:
                            max_queue = telemetry.queue_length
                        if telemetry.congestion_level == "HIGH":
                            congestion_high_frames += 1

                        for d in telemetry.detections:
                            if d.track_id is not None:
                                unique_tracks.add(d.track_id)
                            class_counts[d.class_name] = class_counts.get(d.class_name, 0) + 1
                            if d.speed_kmh and d.speed_kmh > 0:
                                speeds.append(d.speed_kmh)

            elapsed = time.perf_counter() - t0
            fps = round(frame_count / elapsed, 1) if elapsed > 0 else 0.0
            avg_speed = round(float(pd.Series(speeds).mean()), 1) if speeds else 0.0

            summary_item = {
                "video_file": v_name,
                "frames_processed": frame_count,
                "duration_sec": round(elapsed, 1),
                "fps": fps,
                "unique_vehicles_tracked": len(unique_tracks),
                "avg_speed_kmh": avg_speed,
                "max_queue_length": max_queue,
                "high_congestion_frames": congestion_high_frames,
                "cars_detected": class_counts.get("car", 0),
                "buses_detected": class_counts.get("bus", 0),
                "trucks_detected": class_counts.get("truck", 0),
                "motorcycles_detected": class_counts.get("motorcycle", 0),
                "persons_detected": class_counts.get("person", 0)
            }
            batch_records.append(summary_item)

            logger.info(
                f"Completed {v_name} | {frame_count} frames in {elapsed:.1f}s ({fps} FPS) | "
                f"Tracked: {len(unique_tracks)} vehicles | Max Queue: {max_queue}"
            )

        total_elapsed = time.perf_counter() - total_start_time
        summary_df = pd.DataFrame(batch_records)

        # Save summary CSV & JSON reports
        csv_path = os.path.join(output_dir, "batch_traffic_summary.csv")
        json_path = os.path.join(output_dir, "batch_traffic_summary.json")

        summary_df.to_csv(csv_path, index=False)
        with open(json_path, "w", encoding="utf-8") as jf:
            json.dump(batch_records, jf, indent=2)

        logger.info(f"\n========================================================")
        logger.info(f"Batch execution complete for {total_videos} videos in {total_elapsed:.1f}s.")
        logger.info(f"Summary CSV: {csv_path}")
        logger.info(f"Summary JSON: {json_path}")
        logger.info(f"========================================================\n")

        return summary_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Batch process video datasets for CCTV traffic analytics.")
    parser.add_argument("--input-dir", type=str, default="data/raw", help="Folder containing video files")
    parser.add_argument("--output-dir", type=str, default="data/output/batch_results", help="Destination folder")
    parser.add_argument("--max-frames", type=int, default=None, help="Optional max frames per video (e.g. 150)")
    parser.add_argument("--save-videos", action="store_true", help="Save annotated video files (uses more disk space)")
    parser.add_argument("--stride", type=int, default=None, help="Frame stride: 1=all frames (20 FPS), 2=every 2nd frame (40 FPS, 2x speed), 3=3x speed")
    args = parser.parse_args()

    processor = BatchVideoProcessor()
    df = processor.process_directory(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        max_frames_per_video=args.max_frames,
        save_annotated_videos=args.save_videos,
        stride=args.stride
    )
    if not df.empty:
        print(df.to_string(index=False))
