"""Alert management and routing."""

import uuid
from datetime import datetime
from typing import Callable

from app.models import Alert, Anomaly, Severity, QualityCheckResult
from app.config import get_settings
from .slack_notifier import SlackNotifier
from .email_notifier import EmailNotifier


class AlertManager:
    """Manage alerts and notifications."""

    def __init__(self):
        self.settings = get_settings()
        self._alerts: dict[str, Alert] = {}
        self._notifiers: dict[str, Callable] = {}
        self._setup_notifiers()

    def _setup_notifiers(self):
        """Set up notification channels."""
        if self.settings.slack_webhook_url:
            slack = SlackNotifier()
            self._notifiers["slack"] = slack.send_alert

        if self.settings.sendgrid_api_key:
            email = EmailNotifier()
            self._notifiers["email"] = email.send_alert

    def create_alert_from_anomalies(
        self,
        anomalies: list[Anomaly],
        source: str,
    ) -> Alert | None:
        """Create an alert from detected anomalies."""
        if not anomalies:
            return None

        # Determine overall severity
        severity = max(a.severity for a in anomalies)

        # Generate title and message
        title = f"Data Quality Alert: {source}"
        if len(anomalies) == 1:
            a = anomalies[0]
            message = f"{a.anomaly_type} detected in {a.column or 'table'}"
        else:
            message = f"{len(anomalies)} anomalies detected"

        alert = Alert(
            id=str(uuid.uuid4()),
            title=title,
            message=message,
            severity=severity,
            source=source,
            anomalies=anomalies,
        )

        self._alerts[alert.id] = alert
        return alert

    def create_alert_from_check_failures(
        self,
        failures: list[QualityCheckResult],
        source: str,
    ) -> Alert | None:
        """Create an alert from failed quality checks."""
        if not failures:
            return None

        title = f"Quality Check Failures: {source}"
        messages = [f"{f.rule_name}: {f.message}" for f in failures[:5]]
        message = "\n".join(messages)

        # Determine severity based on number of failures
        if len(failures) >= 5:
            severity = Severity.CRITICAL
        elif len(failures) >= 3:
            severity = Severity.ERROR
        else:
            severity = Severity.WARNING

        alert = Alert(
            id=str(uuid.uuid4()),
            title=title,
            message=message,
            severity=severity,
            source=source,
        )

        self._alerts[alert.id] = alert
        return alert

    def send_alert(
        self,
        alert: Alert,
        channels: list[str] | None = None,
    ) -> dict[str, bool]:
        """Send alert to specified channels."""
        if channels is None:
            channels = list(self._notifiers.keys())

        results = {}
        for channel in channels:
            if channel in self._notifiers:
                try:
                    success = self._notifiers[channel](alert)
                    results[channel] = success
                except Exception as e:
                    print(f"Failed to send alert via {channel}: {e}")
                    results[channel] = False

        return results

    def acknowledge_alert(self, alert_id: str, user: str) -> bool:
        """Acknowledge an alert."""
        if alert_id in self._alerts:
            self._alerts[alert_id].acknowledged = True
            self._alerts[alert_id].acknowledged_by = user
            return True
        return False

    def get_alert(self, alert_id: str) -> Alert | None:
        """Get a specific alert."""
        return self._alerts.get(alert_id)

    def get_unacknowledged_alerts(self) -> list[Alert]:
        """Get all unacknowledged alerts."""
        return [a for a in self._alerts.values() if not a.acknowledged]

    def get_alerts_by_severity(self, severity: Severity) -> list[Alert]:
        """Get alerts by severity."""
        return [a for a in self._alerts.values() if a.severity == severity]

    def get_recent_alerts(self, limit: int = 50) -> list[Alert]:
        """Get most recent alerts."""
        alerts = sorted(
            self._alerts.values(),
            key=lambda a: a.created_at,
            reverse=True
        )
        return alerts[:limit]

    def clear_old_alerts(self, hours: int = 24) -> int:
        """Clear alerts older than specified hours."""
        cutoff = datetime.now().timestamp() - (hours * 3600)
        old_ids = [
            aid for aid, alert in self._alerts.items()
            if alert.created_at.timestamp() < cutoff
        ]

        for aid in old_ids:
            del self._alerts[aid]

        return len(old_ids)
