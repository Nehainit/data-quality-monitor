"""Slack notifications for alerts."""

import httpx

from app.models import Alert, Severity
from app.config import get_settings


class SlackNotifier:
    """Send alerts to Slack."""

    def __init__(self):
        self.settings = get_settings()

    def send_alert(self, alert: Alert) -> bool:
        """Send alert to Slack."""
        if not self.settings.slack_webhook_url:
            return False

        # Build Slack message
        color = self._get_color(alert.severity)
        emoji = self._get_emoji(alert.severity)

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{emoji} {alert.title}",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": alert.message,
                },
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"*Source:* {alert.source} | *Severity:* {alert.severity.value.upper()} | *Time:* {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
                    }
                ],
            },
        ]

        # Add anomaly details if present
        if alert.anomalies:
            anomaly_text = []
            for a in alert.anomalies[:5]:
                anomaly_text.append(
                    f"• *{a.anomaly_type}* in `{a.column or 'table'}`: "
                    f"value={a.current_value:.2f} (expected: {a.expected_value:.2f})"
                )

            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*Anomalies:*\n" + "\n".join(anomaly_text),
                },
            })

        # Add action buttons
        blocks.append({
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "View Details"},
                    "style": "primary",
                    "url": f"http://localhost:8501?alert_id={alert.id}",
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Acknowledge"},
                    "value": alert.id,
                },
            ],
        })

        payload = {
            "text": f"{emoji} {alert.title}",
            "blocks": blocks,
            "attachments": [{"color": color}],
        }

        try:
            response = httpx.post(
                self.settings.slack_webhook_url,
                json=payload,
                timeout=10,
            )
            return response.status_code == 200
        except Exception as e:
            print(f"Slack notification failed: {e}")
            return False

    def _get_color(self, severity: Severity) -> str:
        """Get Slack attachment color for severity."""
        colors = {
            Severity.INFO: "#36a64f",
            Severity.WARNING: "#ffcc00",
            Severity.ERROR: "#ff6600",
            Severity.CRITICAL: "#ff0000",
        }
        return colors.get(severity, "#cccccc")

    def _get_emoji(self, severity: Severity) -> str:
        """Get emoji for severity."""
        emojis = {
            Severity.INFO: "ℹ️",
            Severity.WARNING: "⚠️",
            Severity.ERROR: "🚨",
            Severity.CRITICAL: "🔥",
        }
        return emojis.get(severity, "📢")
