"""Email notifications for alerts."""

from app.models import Alert, Severity
from app.config import get_settings


class EmailNotifier:
    """Send alerts via email."""

    def __init__(self):
        self.settings = get_settings()
        self._client = None

    def _get_client(self):
        """Get SendGrid client."""
        if self._client:
            return self._client

        try:
            from sendgrid import SendGridAPIClient
            self._client = SendGridAPIClient(self.settings.sendgrid_api_key)
            return self._client
        except ImportError:
            raise ImportError("sendgrid package required for email notifications")

    def send_alert(self, alert: Alert) -> bool:
        """Send alert via email."""
        if not self.settings.sendgrid_api_key or not self.settings.alert_email:
            return False

        from sendgrid.helpers.mail import Mail

        subject = self._get_subject(alert)
        html_content = self._build_html(alert)

        message = Mail(
            from_email="alerts@dataqualitymonitor.com",
            to_emails=self.settings.alert_email,
            subject=subject,
            html_content=html_content,
        )

        try:
            client = self._get_client()
            response = client.send(message)
            return response.status_code in [200, 201, 202]
        except Exception as e:
            print(f"Email notification failed: {e}")
            return False

    def _get_subject(self, alert: Alert) -> str:
        """Build email subject."""
        prefix = {
            Severity.INFO: "[INFO]",
            Severity.WARNING: "[WARNING]",
            Severity.ERROR: "[ERROR]",
            Severity.CRITICAL: "[CRITICAL]",
        }.get(alert.severity, "[ALERT]")

        return f"{prefix} {alert.title}"

    def _build_html(self, alert: Alert) -> str:
        """Build HTML email content."""
        color = {
            Severity.INFO: "#17a2b8",
            Severity.WARNING: "#ffc107",
            Severity.ERROR: "#fd7e14",
            Severity.CRITICAL: "#dc3545",
        }.get(alert.severity, "#6c757d")

        anomaly_rows = ""
        if alert.anomalies:
            for a in alert.anomalies[:10]:
                anomaly_rows += f"""
                <tr>
                    <td>{a.anomaly_type}</td>
                    <td>{a.column or 'N/A'}</td>
                    <td>{a.current_value:.2f}</td>
                    <td>{a.expected_value:.2f}</td>
                    <td>{a.deviation:.2f}</td>
                </tr>
                """

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .header {{ background: {color}; color: white; padding: 20px; border-radius: 5px; }}
                .content {{ padding: 20px; }}
                table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
                th {{ background: #f5f5f5; }}
                .footer {{ color: #666; font-size: 12px; margin-top: 20px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h2>{alert.title}</h2>
                <p>Severity: {alert.severity.value.upper()} | Source: {alert.source}</p>
            </div>

            <div class="content">
                <p>{alert.message}</p>

                {f'''
                <h3>Detected Anomalies</h3>
                <table>
                    <tr>
                        <th>Type</th>
                        <th>Column</th>
                        <th>Current</th>
                        <th>Expected</th>
                        <th>Deviation</th>
                    </tr>
                    {anomaly_rows}
                </table>
                ''' if alert.anomalies else ''}
            </div>

            <div class="footer">
                <p>Generated at {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p>Data Quality Monitor</p>
            </div>
        </body>
        </html>
        """
