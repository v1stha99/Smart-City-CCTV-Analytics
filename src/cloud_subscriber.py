"""
Cloud Streaming Layer: Telemetry Subscriber (Day 28).
Consumes streaming FrameTelemetry packets from Google Cloud Pub/Sub or local stream.
Serves as the testing consumer and foundation for the Week 7 Streamlit dashboard.
"""

from __future__ import annotations
import os
import sys
import time
import json
from typing import Optional, Callable
from google.cloud import pubsub_v1
from google.auth.exceptions import DefaultCredentialsError

from src.schema import FrameTelemetry
from src.utils.logger import setup_logger

logger = setup_logger("cloud_subscriber")


class PubSubTelemetrySubscriber:
    """
    Subscribes to telemetry stream from GCP Pub/Sub or reads local JSONL stream.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        subscription_id: Optional[str] = None,
        local_stream_path: str = "data/output/telemetry_stream.jsonl"
    ):
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        self.subscription_id = subscription_id or os.getenv("GCP_PUBSUB_SUB", "cctv-traffic-telemetry-sub")
        self.local_stream_path = local_stream_path
        self.subscriber: Optional[pubsub_v1.SubscriberClient] = None
        self.subscription_path: Optional[str] = None
        self.is_cloud_enabled = False

        if self.project_id and self.subscription_id:
            try:
                self.subscriber = pubsub_v1.SubscriberClient()
                self.subscription_path = self.subscriber.subscription_path(self.project_id, self.subscription_id)
                self.is_cloud_enabled = True
                logger.info(f"Connected to GCP Pub/Sub subscription: {self.subscription_path}")
            except (DefaultCredentialsError, Exception) as exc:
                logger.warning(f"GCP Auth not available ({exc}). Falling back to local stream listener.")
                self.is_cloud_enabled = False

    def listen(self, callback: Optional[Callable[[FrameTelemetry], None]] = None, max_messages: Optional[int] = None):
        """Starts listening for streaming telemetry messages."""
        if callback is None:
            callback = self._default_display_callback

        if self.is_cloud_enabled and self.subscriber and self.subscription_path:
            def _pubsub_wrapper(message):
                try:
                    payload = json.loads(message.data.decode("utf-8"))
                    telemetry = FrameTelemetry.model_validate(payload)
                    callback(telemetry)
                    message.ack()
                except Exception as e:
                    logger.error(f"Error parsing Pub/Sub message: {e}")
                    message.nack()

            logger.info("Listening on Google Cloud Pub/Sub...")
            future = self.subscriber.subscribe(self.subscription_path, callback=_pubsub_wrapper)
            try:
                future.result()
            except KeyboardInterrupt:
                future.cancel()
                logger.info("Subscriber stopped.")
        else:
            self._listen_local(callback, max_messages)

    def _listen_local(self, callback: Callable[[FrameTelemetry], None], max_messages: Optional[int] = None):
        """Reads local JSONL stream file."""
        if not os.path.exists(self.local_stream_path):
            logger.warning(f"Local stream file {self.local_stream_path} does not exist yet.")
            return

        logger.info(f"Reading from local stream: {self.local_stream_path}")
        count = 0
        with open(self.local_stream_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line.strip())
                    telemetry = FrameTelemetry.model_validate(data)
                    callback(telemetry)
                    count += 1
                    if max_messages and count >= max_messages:
                        break
                except Exception as exc:
                    logger.error(f"Failed to parse line: {exc}")

        logger.info(f"Read {count} telemetry messages from local stream.")

    def _default_display_callback(self, telemetry: FrameTelemetry):
        print(
            f"[STREAM RECV] Frame: {telemetry.frame_id:04d} | "
            f"FPS: {telemetry.fps:.1f} | "
            f"Active: {telemetry.detection_count} | "
            f"Avg Speed: {telemetry.avg_speed_kmh:.1f} km/h | "
            f"Queue: {telemetry.queue_length} ({telemetry.congestion_level})"
        )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Consume telemetry stream.")
    parser.add_argument("--local", action="store_true", default=True, help="Force local stream reading")
    parser.add_argument("--max-messages", type=int, default=10, help="Max messages to consume")
    args = parser.parse_args()

    sub = PubSubTelemetrySubscriber()
    sub.listen(max_messages=args.max_messages)
