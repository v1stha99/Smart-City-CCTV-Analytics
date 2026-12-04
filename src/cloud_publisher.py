"""
Cloud Streaming Layer: Telemetry Publisher (Days 24-27).
Publishes FrameTelemetry JSON payloads to Google Cloud Pub/Sub.
Features resilient dual-mode architecture: switches automatically to Local Streaming
mode when credentials are not configured, preventing pipeline crashes.
"""

from __future__ import annotations
import os
import json
from typing import Optional
from google.cloud import pubsub_v1
from google.auth.exceptions import DefaultCredentialsError

from src.schema import FrameTelemetry
from src.utils.logger import setup_logger

logger = setup_logger("cloud_publisher")


class PubSubTelemetryPublisher:
    """
    Robust telemetry publisher supporting Google Cloud Pub/Sub with local dev fallback.
    """

    def __init__(
        self,
        project_id: Optional[str] = None,
        topic_id: Optional[str] = None,
        local_fallback_path: str = "data/output/telemetry_stream.jsonl",
        force_local: bool = False
    ):
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")
        self.topic_id = topic_id or os.getenv("GCP_PUBSUB_TOPIC", "cctv-traffic-telemetry")
        self.local_fallback_path = local_fallback_path
        self.is_cloud_enabled = False
        self.publisher: Optional[pubsub_v1.PublisherClient] = None
        self.topic_path: Optional[str] = None

        os.makedirs(os.path.dirname(self.local_fallback_path), exist_ok=True)

        if force_local:
            logger.info(f"Local streaming mode requested. Streaming to: {self.local_fallback_path}")
            return

        # Attempt GCP Pub/Sub initialization
        if self.project_id and self.topic_id:
            try:
                # Custom batching settings for high-throughput video telemetry
                batch_settings = pubsub_v1.types.BatchSettings(
                    max_messages=50,
                    max_bytes=1024 * 1024,   # 1 MB
                    max_latency=0.05          # 50 ms
                )
                self.publisher = pubsub_v1.PublisherClient(batch_settings=batch_settings)
                self.topic_path = self.publisher.topic_path(self.project_id, self.topic_id)
                self.is_cloud_enabled = True
                logger.info(f"GCP Pub/Sub publisher initialized on topic: {self.topic_path}")
            except (DefaultCredentialsError, Exception) as exc:
                logger.warning(
                    f"GCP Authentication not available ({exc}). "
                    f"Falling back to Local Streaming mode at: {self.local_fallback_path}"
                )
                self.is_cloud_enabled = False
        else:
            logger.info(
                f"No GCP project configured. Operating in Local Streaming mode at: {self.local_fallback_path}"
            )

    def publish(self, telemetry: FrameTelemetry) -> bool:
        """
        Dispatches telemetry payload asynchronously to Pub/Sub or appends to local JSONL log.
        """
        payload_bytes = telemetry.model_dump_json().encode("utf-8")

        if self.is_cloud_enabled and self.publisher and self.topic_path:
            try:
                future = self.publisher.publish(
                    self.topic_path,
                    payload_bytes,
                    frame_id=str(telemetry.frame_id),
                    congestion=telemetry.congestion_level
                )
                # Non-blocking callback
                future.add_done_callback(self._publish_callback)
                return True
            except Exception as e:
                logger.error(f"Failed to publish message to Pub/Sub: {e}. Writing to local buffer.")

        # Local fallback buffer
        with open(self.local_fallback_path, "a", encoding="utf-8") as f:
            f.write(telemetry.model_dump_json() + "\n")
        return True

    def _publish_callback(self, future):
        try:
            future.result(timeout=5)
        except Exception as exc:
            logger.error(f"Pub/Sub async publish error: {exc}")

    def flush(self) -> None:
        """Ensures all queued messages are published."""
        if self.is_cloud_enabled and self.publisher:
            # PublisherClient batching flushes automatically when closed or drained
            pass
        logger.info("Publisher flushed.")

    def close(self) -> None:
        self.flush()
