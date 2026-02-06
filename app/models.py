"""Pydantic models for data quality monitoring."""

from datetime import datetime
from typing import Any, Optional
from enum import Enum
from pydantic import BaseModel, Field


class Severity(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class CheckType(str, Enum):
    """Types of quality checks."""
    NULL_CHECK = "null_check"
    DUPLICATE_CHECK = "duplicate_check"
    TYPE_CHECK = "type_check"
    RANGE_CHECK = "range_check"
    PATTERN_CHECK = "pattern_check"
    FRESHNESS_CHECK = "freshness_check"
    VOLUME_CHECK = "volume_check"
    CUSTOM = "custom"


class DataSourceConfig(BaseModel):
    """Configuration for a monitored data source."""
    name: str
    type: str  # "postgresql", "mysql", "kafka", "api"
    connection_string: Optional[str] = None
    table_name: Optional[str] = None
    query: Optional[str] = None
    check_interval_seconds: int = 60


class QualityRule(BaseModel):
    """A data quality rule to check."""
    name: str
    check_type: CheckType
    column: Optional[str] = None
    threshold: Optional[float] = None
    expected_pattern: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    severity: Severity = Severity.WARNING
    enabled: bool = True


class QualityCheckResult(BaseModel):
    """Result of a quality check."""
    rule_name: str
    check_type: CheckType
    passed: bool
    actual_value: Optional[float] = None
    expected_value: Optional[float] = None
    threshold: Optional[float] = None
    affected_rows: int = 0
    sample_failures: list[Any] = Field(default_factory=list)
    message: str = ""
    timestamp: datetime = Field(default_factory=datetime.now)


class Anomaly(BaseModel):
    """Detected anomaly in data."""
    id: str
    source: str
    column: Optional[str] = None
    anomaly_type: str
    severity: Severity
    current_value: float
    expected_value: float
    deviation: float
    detected_at: datetime = Field(default_factory=datetime.now)
    ai_explanation: Optional[str] = None
    suggested_fix: Optional[str] = None


class Alert(BaseModel):
    """An alert to be sent."""
    id: str
    title: str
    message: str
    severity: Severity
    source: str
    anomalies: list[Anomaly] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None


class QualityReport(BaseModel):
    """Complete quality report for a data source."""
    source_name: str
    generated_at: datetime = Field(default_factory=datetime.now)
    overall_score: float
    total_checks: int
    passed_checks: int
    failed_checks: int
    check_results: list[QualityCheckResult]
    anomalies: list[Anomaly]
    ai_summary: Optional[str] = None
    recommendations: list[str] = Field(default_factory=list)


class MetricTimeSeries(BaseModel):
    """Time series data for a metric."""
    metric_name: str
    source: str
    column: Optional[str] = None
    timestamps: list[datetime]
    values: list[float]


class MonitoringConfig(BaseModel):
    """Configuration for monitoring a data source."""
    source: DataSourceConfig
    rules: list[QualityRule]
    alert_channels: list[str] = Field(default_factory=list)  # "slack", "email"
    check_interval_seconds: int = 60
