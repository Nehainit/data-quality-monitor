"""Database collector for SQL sources."""

from typing import Any
from datetime import datetime, timedelta
import pandas as pd
from sqlalchemy import create_engine, text, inspect

from .base import BaseCollector
from app.models import DataSourceConfig


class DatabaseCollector(BaseCollector):
    """Collect data from SQL databases."""

    def __init__(self, config: DataSourceConfig):
        super().__init__(config)
        self._engine = None
        self._connection = None

    def connect(self) -> None:
        """Connect to database."""
        if not self.config.connection_string:
            raise ValueError("Connection string required")
        self._engine = create_engine(self.config.connection_string)
        self._connection = self._engine.connect()
        self._connected = True

    def disconnect(self) -> None:
        """Disconnect from database."""
        if self._connection:
            self._connection.close()
        if self._engine:
            self._engine.dispose()
        self._connected = False

    def collect_sample(self, size: int = 1000) -> pd.DataFrame:
        """Collect a sample of data."""
        if not self._connected:
            self.connect()

        if self.config.query:
            query = self.config.query
        elif self.config.table_name:
            query = f"SELECT * FROM {self.config.table_name}"
        else:
            raise ValueError("Either query or table_name required")

        # Add limit
        query = f"SELECT * FROM ({query}) AS subq LIMIT {size}"

        return pd.read_sql(text(query), self._connection)

    def collect_stats(self) -> dict[str, Any]:
        """Collect database statistics."""
        if not self._connected:
            self.connect()

        stats = {
            "collected_at": datetime.now().isoformat(),
            "source": self.config.name,
        }

        if self.config.table_name:
            # Row count
            result = self._connection.execute(
                text(f"SELECT COUNT(*) FROM {self.config.table_name}")
            )
            stats["row_count"] = result.scalar()

            # Column stats
            inspector = inspect(self._engine)
            columns = inspector.get_columns(self.config.table_name)
            stats["column_count"] = len(columns)
            stats["columns"] = [c["name"] for c in columns]

            # Null counts per column
            null_counts = {}
            for col in columns:
                col_name = col["name"]
                result = self._connection.execute(
                    text(f"SELECT COUNT(*) FROM {self.config.table_name} WHERE {col_name} IS NULL")
                )
                null_counts[col_name] = result.scalar()
            stats["null_counts"] = null_counts

            # Duplicate count (if primary key exists)
            pk = inspector.get_pk_constraint(self.config.table_name)
            if pk and pk.get("constrained_columns"):
                pk_cols = ", ".join(pk["constrained_columns"])
                result = self._connection.execute(text(f"""
                    SELECT COUNT(*) FROM (
                        SELECT {pk_cols}, COUNT(*) as cnt
                        FROM {self.config.table_name}
                        GROUP BY {pk_cols}
                        HAVING COUNT(*) > 1
                    ) AS dups
                """))
                stats["duplicate_keys"] = result.scalar()

        return stats

    def collect_column_stats(self, column: str) -> dict[str, Any]:
        """Collect detailed stats for a specific column."""
        if not self._connected:
            self.connect()

        table = self.config.table_name
        stats = {"column": column}

        # Basic stats
        result = self._connection.execute(text(f"""
            SELECT
                COUNT(*) as total,
                COUNT({column}) as non_null,
                COUNT(DISTINCT {column}) as unique_count
            FROM {table}
        """))
        row = result.fetchone()
        stats["total_rows"] = row[0]
        stats["non_null_count"] = row[1]
        stats["null_count"] = row[0] - row[1]
        stats["null_rate"] = (row[0] - row[1]) / row[0] * 100 if row[0] > 0 else 0
        stats["unique_count"] = row[2]

        # Try numeric stats
        try:
            result = self._connection.execute(text(f"""
                SELECT
                    MIN({column}::numeric),
                    MAX({column}::numeric),
                    AVG({column}::numeric),
                    STDDEV({column}::numeric)
                FROM {table}
                WHERE {column} IS NOT NULL
            """))
            row = result.fetchone()
            stats["min"] = float(row[0]) if row[0] else None
            stats["max"] = float(row[1]) if row[1] else None
            stats["avg"] = float(row[2]) if row[2] else None
            stats["stddev"] = float(row[3]) if row[3] else None
        except Exception:
            pass

        return stats

    def collect_recent_data(
        self,
        timestamp_column: str,
        minutes: int = 60
    ) -> pd.DataFrame:
        """Collect data from recent time window."""
        if not self._connected:
            self.connect()

        table = self.config.table_name
        cutoff = datetime.now() - timedelta(minutes=minutes)

        query = f"""
            SELECT * FROM {table}
            WHERE {timestamp_column} >= '{cutoff.isoformat()}'
        """

        return pd.read_sql(text(query), self._connection)

    def get_row_count_history(
        self,
        timestamp_column: str,
        days: int = 7,
        interval: str = "1 hour"
    ) -> pd.DataFrame:
        """Get historical row counts."""
        if not self._connected:
            self.connect()

        table = self.config.table_name

        query = f"""
            SELECT
                date_trunc('hour', {timestamp_column}) as time_bucket,
                COUNT(*) as row_count
            FROM {table}
            WHERE {timestamp_column} >= NOW() - INTERVAL '{days} days'
            GROUP BY 1
            ORDER BY 1
        """

        return pd.read_sql(text(query), self._connection)
