"""Base collector interface."""

from abc import ABC, abstractmethod
from typing import Any, Generator
import pandas as pd

from app.models import DataSourceConfig


class BaseCollector(ABC):
    """Abstract base class for data collectors."""

    def __init__(self, config: DataSourceConfig):
        self.config = config
        self._connected = False

    @abstractmethod
    def connect(self) -> None:
        """Connect to data source."""
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """Disconnect from data source."""
        pass

    @abstractmethod
    def collect_sample(self, size: int = 1000) -> pd.DataFrame:
        """Collect a sample of data for analysis."""
        pass

    @abstractmethod
    def collect_stats(self) -> dict[str, Any]:
        """Collect statistics about the data source."""
        pass

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()

    def health_check(self) -> bool:
        """Check if data source is healthy."""
        try:
            self.connect()
            self.disconnect()
            return True
        except Exception:
            return False
