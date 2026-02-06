"""Stream collector for real-time data sources."""

from typing import Any, Generator
from datetime import datetime
import json
import pandas as pd

from .base import BaseCollector
from app.models import DataSourceConfig


class StreamCollector(BaseCollector):
    """Collect data from streaming sources like Kafka or Redis."""

    def __init__(self, config: DataSourceConfig):
        super().__init__(config)
        self._consumer = None
        self._buffer: list[dict] = []
        self._buffer_size = 1000

    def connect(self) -> None:
        """Connect to stream."""
        if "kafka" in self.config.type.lower():
            self._connect_kafka()
        elif "redis" in self.config.type.lower():
            self._connect_redis()
        else:
            raise ValueError(f"Unsupported stream type: {self.config.type}")

        self._connected = True

    def _connect_kafka(self) -> None:
        """Connect to Kafka."""
        try:
            from kafka import KafkaConsumer
        except ImportError:
            raise ImportError("kafka-python required for Kafka streams")

        from app.config import get_settings
        settings = get_settings()

        self._consumer = KafkaConsumer(
            self.config.table_name,  # topic name
            bootstrap_servers=settings.kafka_bootstrap_servers,
            auto_offset_reset="latest",
            value_deserializer=lambda x: json.loads(x.decode("utf-8")),
            consumer_timeout_ms=5000,
        )

    def _connect_redis(self) -> None:
        """Connect to Redis stream."""
        try:
            import redis
        except ImportError:
            raise ImportError("redis required for Redis streams")

        from app.config import get_settings
        settings = get_settings()

        self._consumer = redis.from_url(settings.redis_url)

    def disconnect(self) -> None:
        """Disconnect from stream."""
        if self._consumer:
            if hasattr(self._consumer, "close"):
                self._consumer.close()
        self._connected = False

    def collect_sample(self, size: int = 1000) -> pd.DataFrame:
        """Collect a sample from the stream buffer."""
        if not self._connected:
            self.connect()

        # Consume messages
        messages = []
        if "kafka" in self.config.type.lower():
            for msg in self._consumer:
                messages.append(msg.value)
                if len(messages) >= size:
                    break
        elif "redis" in self.config.type.lower():
            # Read from Redis stream
            stream_name = self.config.table_name
            result = self._consumer.xread(
                {stream_name: "0"},
                count=size,
                block=1000
            )
            if result:
                for stream, entries in result:
                    for entry_id, data in entries:
                        messages.append(data)

        if messages:
            return pd.DataFrame(messages)
        return pd.DataFrame()

    def collect_stats(self) -> dict[str, Any]:
        """Collect stream statistics."""
        stats = {
            "collected_at": datetime.now().isoformat(),
            "source": self.config.name,
            "type": self.config.type,
            "buffer_size": len(self._buffer),
        }

        if "kafka" in self.config.type.lower() and self._consumer:
            # Get Kafka topic info
            stats["topics"] = list(self._consumer.topics())

        return stats

    def stream_messages(self, batch_size: int = 100) -> Generator[pd.DataFrame, None, None]:
        """Stream messages as DataFrames."""
        if not self._connected:
            self.connect()

        batch = []

        if "kafka" in self.config.type.lower():
            for msg in self._consumer:
                batch.append(msg.value)
                if len(batch) >= batch_size:
                    yield pd.DataFrame(batch)
                    batch = []

        # Yield remaining
        if batch:
            yield pd.DataFrame(batch)

    def add_to_buffer(self, data: dict) -> None:
        """Add data to internal buffer."""
        self._buffer.append(data)
        if len(self._buffer) > self._buffer_size:
            self._buffer = self._buffer[-self._buffer_size:]

    def get_buffer_as_dataframe(self) -> pd.DataFrame:
        """Get buffer contents as DataFrame."""
        if self._buffer:
            return pd.DataFrame(self._buffer)
        return pd.DataFrame()
