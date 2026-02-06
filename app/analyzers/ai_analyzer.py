"""AI-powered analysis for data quality issues."""

import json
from typing import Any

from app.config import get_settings
from app.models import Anomaly, QualityCheckResult, QualityReport


class AIAnalyzer:
    """Use LLMs to analyze and explain data quality issues."""

    def __init__(self):
        self.settings = get_settings()
        self._client = None

    def _get_client(self):
        """Get LLM client."""
        if self._client:
            return self._client

        if self.settings.llm_provider == "anthropic":
            import anthropic
            self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
        else:
            import openai
            self._client = openai.OpenAI(api_key=self.settings.openai_api_key)

        return self._client

    def _call_llm(self, prompt: str, system: str = "") -> str:
        """Make LLM API call."""
        client = self._get_client()

        if self.settings.llm_provider == "anthropic":
            response = client.messages.create(
                model=self.settings.llm_model,
                max_tokens=2000,
                system=system,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        else:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

            response = client.chat.completions.create(
                model=self.settings.llm_model,
                max_tokens=2000,
                messages=messages
            )
            return response.choices[0].message.content

    def explain_anomaly(self, anomaly: Anomaly, context: dict | None = None) -> str:
        """Generate human-readable explanation for an anomaly."""
        system = """You are a data quality expert explaining anomalies to data engineers.
Be concise, technical, and actionable. Focus on:
1. What the anomaly means
2. Potential causes
3. Impact on downstream systems"""

        prompt = f"""Explain this data quality anomaly:

Anomaly Type: {anomaly.anomaly_type}
Source: {anomaly.source}
Column: {anomaly.column or 'N/A'}
Current Value: {anomaly.current_value}
Expected Value: {anomaly.expected_value}
Deviation: {anomaly.deviation:.2f} standard deviations
Severity: {anomaly.severity.value}

{f"Additional Context: {json.dumps(context)}" if context else ""}

Provide a brief (2-3 sentences) explanation and 2-3 potential causes."""

        return self._call_llm(prompt, system)

    def suggest_fix(self, anomaly: Anomaly, context: dict | None = None) -> str:
        """Suggest fixes for an anomaly."""
        system = """You are a data engineer providing actionable fixes for data quality issues.
Provide specific, implementable solutions."""

        prompt = f"""Suggest fixes for this data quality issue:

Anomaly Type: {anomaly.anomaly_type}
Source: {anomaly.source}
Column: {anomaly.column or 'N/A'}
Current Value: {anomaly.current_value}
Expected Value: {anomaly.expected_value}
Severity: {anomaly.severity.value}

{f"Context: {json.dumps(context)}" if context else ""}

Provide 2-3 specific, actionable fixes. Include:
1. Immediate mitigation
2. Root cause investigation steps
3. Preventive measures"""

        return self._call_llm(prompt, system)

    def generate_report_summary(self, report: QualityReport) -> str:
        """Generate executive summary for a quality report."""
        system = """You are a data quality analyst writing executive summaries.
Be concise and highlight the most important issues."""

        # Summarize check results
        failed_checks = [r for r in report.check_results if not r.passed]
        check_summary = []
        for check in failed_checks[:5]:
            check_summary.append(f"- {check.rule_name}: {check.message}")

        # Summarize anomalies
        anomaly_summary = []
        for anomaly in report.anomalies[:5]:
            anomaly_summary.append(
                f"- {anomaly.anomaly_type} in {anomaly.column or 'table'}: "
                f"value={anomaly.current_value:.2f}, expected={anomaly.expected_value:.2f}"
            )

        prompt = f"""Generate an executive summary for this data quality report:

Source: {report.source_name}
Overall Score: {report.overall_score}/100
Checks Passed: {report.passed_checks}/{report.total_checks}
Anomalies Detected: {len(report.anomalies)}

Failed Checks:
{chr(10).join(check_summary) if check_summary else "None"}

Key Anomalies:
{chr(10).join(anomaly_summary) if anomaly_summary else "None"}

Write a 3-4 sentence executive summary covering:
1. Overall data health
2. Most critical issues
3. Recommended immediate actions"""

        return self._call_llm(prompt, system)

    def generate_recommendations(self, report: QualityReport) -> list[str]:
        """Generate recommendations based on quality report."""
        system = """You are a data quality consultant providing recommendations.
Return a JSON array of recommendation strings."""

        failed_checks = [r for r in report.check_results if not r.passed]

        prompt = f"""Based on this data quality report, provide recommendations:

Source: {report.source_name}
Score: {report.overall_score}/100
Failed Checks: {len(failed_checks)}
Anomalies: {len(report.anomalies)}

Issues found:
{json.dumps([{"name": c.rule_name, "type": c.check_type.value, "message": c.message} for c in failed_checks[:10]], indent=2)}

Return a JSON array of 3-5 specific recommendations. Example:
["Recommendation 1", "Recommendation 2", ...]

Return ONLY the JSON array, no other text."""

        response = self._call_llm(prompt, system)

        try:
            response = response.strip()
            if response.startswith("```"):
                response = response.split("```")[1]
                if response.startswith("json"):
                    response = response[4:]
            return json.loads(response)
        except (json.JSONDecodeError, TypeError):
            return [response[:200]]

    def analyze_trend(
        self,
        metric_name: str,
        values: list[float],
        timestamps: list[str],
    ) -> dict[str, Any]:
        """Analyze trend in metric values."""
        system = "You are a data analyst interpreting metric trends. Return JSON only."

        prompt = f"""Analyze this metric trend:

Metric: {metric_name}
Recent values: {values[-20:]}
Timestamps: {timestamps[-20:]}

Return JSON with:
{{
    "trend_direction": "increasing|decreasing|stable|volatile",
    "trend_strength": "strong|moderate|weak",
    "summary": "One sentence summary",
    "concern_level": "none|low|medium|high",
    "recommendation": "One sentence recommendation"
}}

Return ONLY valid JSON."""

        response = self._call_llm(prompt, system)

        try:
            response = response.strip()
            if response.startswith("```"):
                response = response.split("```")[1]
                if response.startswith("json"):
                    response = response[4:]
            return json.loads(response)
        except (json.JSONDecodeError, TypeError):
            return {
                "trend_direction": "unknown",
                "trend_strength": "unknown",
                "summary": "Could not analyze trend",
                "concern_level": "unknown",
                "recommendation": "Manual review recommended",
            }

    def root_cause_analysis(
        self,
        anomalies: list[Anomaly],
        context: dict | None = None,
    ) -> str:
        """Perform root cause analysis on multiple anomalies."""
        system = """You are a senior data engineer performing root cause analysis.
Look for patterns and common causes across multiple anomalies."""

        anomaly_details = []
        for a in anomalies[:10]:
            anomaly_details.append({
                "type": a.anomaly_type,
                "source": a.source,
                "column": a.column,
                "severity": a.severity.value,
                "deviation": round(a.deviation, 2),
                "time": a.detected_at.isoformat(),
            })

        prompt = f"""Perform root cause analysis on these anomalies:

{json.dumps(anomaly_details, indent=2)}

{f"System Context: {json.dumps(context)}" if context else ""}

Provide:
1. Pattern identification (are these related?)
2. Most likely root cause
3. Investigation steps
4. Recommended remediation

Be specific and technical."""

        return self._call_llm(prompt, system)
