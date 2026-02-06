"""Anomaly detection for data quality monitoring."""

import uuid
from datetime import datetime
from typing import Any
import pandas as pd
import numpy as np
from scipy import stats

from app.models import Anomaly, Severity, MetricTimeSeries
from app.config import get_settings


class AnomalyDetector:
    """Detect anomalies in data metrics."""

    def __init__(self):
        self.settings = get_settings()
        self._history: dict[str, list[float]] = {}
        self._history_limit = 1000

    def detect_statistical_anomalies(
        self,
        df: pd.DataFrame,
        source_name: str,
    ) -> list[Anomaly]:
        """Detect statistical anomalies in numeric columns."""
        anomalies = []

        for col in df.select_dtypes(include=[np.number]).columns:
            col_anomalies = self._analyze_column(df[col], source_name, col)
            anomalies.extend(col_anomalies)

        return anomalies

    def _analyze_column(
        self,
        series: pd.Series,
        source: str,
        column: str,
    ) -> list[Anomaly]:
        """Analyze a single column for anomalies."""
        anomalies = []
        values = series.dropna().values

        if len(values) < 10:
            return anomalies

        # Z-score based detection
        z_scores = np.abs(stats.zscore(values))
        threshold = self.settings.anomaly_threshold

        outlier_indices = np.where(z_scores > threshold)[0]

        for idx in outlier_indices[:10]:  # Limit to 10 anomalies per column
            value = values[idx]
            z = z_scores[idx]

            anomalies.append(Anomaly(
                id=str(uuid.uuid4()),
                source=source,
                column=column,
                anomaly_type="statistical_outlier",
                severity=self._get_severity(z),
                current_value=float(value),
                expected_value=float(np.mean(values)),
                deviation=float(z),
            ))

        # Check for sudden changes in distribution
        if len(values) >= 100:
            recent = values[-50:]
            historical = values[:-50]

            # Two-sample t-test
            t_stat, p_value = stats.ttest_ind(recent, historical)

            if p_value < 0.01:  # Significant difference
                anomalies.append(Anomaly(
                    id=str(uuid.uuid4()),
                    source=source,
                    column=column,
                    anomaly_type="distribution_shift",
                    severity=Severity.WARNING,
                    current_value=float(np.mean(recent)),
                    expected_value=float(np.mean(historical)),
                    deviation=float(t_stat),
                ))

        return anomalies

    def detect_time_series_anomalies(
        self,
        series: MetricTimeSeries,
    ) -> list[Anomaly]:
        """Detect anomalies in time series data."""
        anomalies = []
        values = np.array(series.values)
        timestamps = series.timestamps

        if len(values) < 10:
            return anomalies

        # Moving average based detection
        window = min(7, len(values) // 3)
        if window < 2:
            return anomalies

        rolling_mean = pd.Series(values).rolling(window=window).mean().values
        rolling_std = pd.Series(values).rolling(window=window).std().values

        for i in range(window, len(values)):
            if rolling_std[i] == 0:
                continue

            z_score = abs(values[i] - rolling_mean[i]) / rolling_std[i]

            if z_score > self.settings.anomaly_threshold:
                anomalies.append(Anomaly(
                    id=str(uuid.uuid4()),
                    source=series.source,
                    column=series.column,
                    anomaly_type="time_series_spike",
                    severity=self._get_severity(z_score),
                    current_value=float(values[i]),
                    expected_value=float(rolling_mean[i]),
                    deviation=float(z_score),
                    detected_at=timestamps[i] if i < len(timestamps) else datetime.now(),
                ))

        # Check for trend changes
        if len(values) >= 20:
            first_half = values[:len(values)//2]
            second_half = values[len(values)//2:]

            first_trend = np.polyfit(range(len(first_half)), first_half, 1)[0]
            second_trend = np.polyfit(range(len(second_half)), second_half, 1)[0]

            # If trend direction changed significantly
            if (first_trend > 0 and second_trend < -first_trend) or \
               (first_trend < 0 and second_trend > -first_trend):
                anomalies.append(Anomaly(
                    id=str(uuid.uuid4()),
                    source=series.source,
                    column=series.column,
                    anomaly_type="trend_reversal",
                    severity=Severity.WARNING,
                    current_value=float(second_trend),
                    expected_value=float(first_trend),
                    deviation=abs(second_trend - first_trend),
                ))

        return anomalies

    def detect_null_rate_anomaly(
        self,
        current_rate: float,
        source: str,
        column: str,
    ) -> Anomaly | None:
        """Detect anomalies in null rates."""
        key = f"{source}_{column}_null_rate"

        # Update history
        if key not in self._history:
            self._history[key] = []
        self._history[key].append(current_rate)
        if len(self._history[key]) > self._history_limit:
            self._history[key] = self._history[key][-self._history_limit:]

        history = self._history[key]
        if len(history) < 5:
            return None

        mean_rate = np.mean(history[:-1])
        std_rate = np.std(history[:-1])

        if std_rate == 0:
            return None

        z_score = abs(current_rate - mean_rate) / std_rate

        if z_score > self.settings.anomaly_threshold:
            return Anomaly(
                id=str(uuid.uuid4()),
                source=source,
                column=column,
                anomaly_type="null_rate_spike",
                severity=self._get_severity(z_score),
                current_value=current_rate,
                expected_value=mean_rate,
                deviation=z_score,
            )

        return None

    def detect_volume_anomaly(
        self,
        current_count: int,
        source: str,
    ) -> Anomaly | None:
        """Detect anomalies in data volume."""
        key = f"{source}_row_count"

        if key not in self._history:
            self._history[key] = []
        self._history[key].append(float(current_count))
        if len(self._history[key]) > self._history_limit:
            self._history[key] = self._history[key][-self._history_limit:]

        history = self._history[key]
        if len(history) < 5:
            return None

        mean_count = np.mean(history[:-1])
        std_count = np.std(history[:-1])

        if std_count == 0:
            return None

        z_score = abs(current_count - mean_count) / std_count

        if z_score > self.settings.anomaly_threshold:
            return Anomaly(
                id=str(uuid.uuid4()),
                source=source,
                column=None,
                anomaly_type="volume_anomaly",
                severity=self._get_severity(z_score),
                current_value=float(current_count),
                expected_value=mean_count,
                deviation=z_score,
            )

        return None

    def _get_severity(self, z_score: float) -> Severity:
        """Determine severity based on z-score."""
        if z_score > 4:
            return Severity.CRITICAL
        elif z_score > 3:
            return Severity.ERROR
        elif z_score > 2.5:
            return Severity.WARNING
        else:
            return Severity.INFO

    def get_history(self, key: str) -> list[float]:
        """Get historical values for a metric."""
        return self._history.get(key, [])

    def clear_history(self, key: str | None = None) -> None:
        """Clear history for a key or all keys."""
        if key:
            self._history.pop(key, None)
        else:
            self._history.clear()
