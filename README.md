# 🔍 Real-Time Data Quality Monitor with AI Insights

A comprehensive data quality monitoring system that detects anomalies in real-time, uses AI to explain issues and suggest fixes, and sends alerts through multiple channels.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![AI](https://img.shields.io/badge/AI-Claude%20%2F%20GPT--4-purple.svg)
![Streaming](https://img.shields.io/badge/Streaming-Kafka%20%2F%20Redis-red.svg)

## 🎯 Problem Solved

Data quality issues often go unnoticed until they cause downstream failures:
- **Null spikes** that break ML models
- **Duplicate records** that inflate metrics
- **Schema drift** that crashes pipelines
- **Volume anomalies** indicating data loss

**This system catches issues in real-time and uses AI to explain what went wrong.**

## ✨ Features

### 📊 Real-Time Monitoring
- Connect to databases, Kafka streams, or APIs
- Continuous quality checks running in background
- Configurable check intervals and thresholds

### 🔍 Comprehensive Quality Checks
- **Null checks** - Track null rates per column
- **Duplicate detection** - Find duplicate rows/keys
- **Type validation** - Ensure correct data types
- **Range checks** - Validate numeric ranges
- **Pattern matching** - Regex validation (emails, phones, etc.)
- **Freshness checks** - Detect stale data
- **Volume monitoring** - Track row counts

### ⚠️ Statistical Anomaly Detection
- Z-score based outlier detection
- Time-series anomaly detection
- Distribution shift detection
- Trend reversal detection

### 🤖 AI-Powered Analysis
- **Explain anomalies** in plain English
- **Suggest fixes** for quality issues
- **Root cause analysis** across multiple anomalies
- **Executive summaries** for quality reports

### 🔔 Multi-Channel Alerts
- Slack notifications with rich formatting
- Email alerts with detailed reports
- Configurable severity thresholds

## 🏗️ Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Data Sources  │────▶│   Collectors    │────▶│   Analyzers     │
│  - PostgreSQL   │     │  - Sample data  │     │  - Quality chks │
│  - Kafka        │     │  - Stats        │     │  - Anomaly det. │
│  - Redis        │     │  - Stream       │     │  - AI analysis  │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                        ┌─────────────────┐              │
                        │   Alert Manager │◀─────────────┘
                        │  - Slack        │
                        │  - Email        │
                        │  - Dashboard    │
                        └─────────────────┘
```

## 🚀 Quick Start

```bash
# Clone repository
git clone https://github.com/yourusername/data-quality-monitor.git
cd data-quality-monitor

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Add your ANTHROPIC_API_KEY, SLACK_WEBHOOK_URL, etc.

# Run dashboard
streamlit run streamlit_app.py
```

## 📖 Usage

### Dashboard

The Streamlit dashboard provides:
- **Overview**: Quality score, basic stats, data profile
- **Quality Checks**: Detailed check results per column
- **Anomalies**: Detected anomalies with visualizations
- **Trends**: Time-series of quality metrics
- **AI Insights**: AI-generated analysis and recommendations

### Python API

```python
from app.analyzers import QualityChecker, AnomalyDetector, AIAnalyzer
from app.models import QualityRule, CheckType
import pandas as pd

# Load data
df = pd.read_csv("your_data.csv")

# Define quality rules
rules = [
    QualityRule(
        name="email_not_null",
        check_type=CheckType.NULL_CHECK,
        column="email",
        threshold=1.0,  # Max 1% nulls
    ),
    QualityRule(
        name="amount_range",
        check_type=CheckType.RANGE_CHECK,
        column="amount",
        min_value=0,
        max_value=10000,
    ),
    QualityRule(
        name="email_pattern",
        check_type=CheckType.PATTERN_CHECK,
        column="email",
        expected_pattern=r"^[^@]+@[^@]+\.[^@]+$",
    ),
]

# Run quality checks
checker = QualityChecker()
report = checker.generate_report(df, rules, "my_table")

print(f"Quality Score: {report.overall_score}/100")
print(f"Passed: {report.passed_checks}/{report.total_checks}")

# Detect anomalies
detector = AnomalyDetector()
anomalies = detector.detect_statistical_anomalies(df, "my_table")

for a in anomalies:
    print(f"Anomaly: {a.anomaly_type} in {a.column}")
    print(f"  Value: {a.current_value}, Expected: {a.expected_value}")

# Get AI explanation
ai = AIAnalyzer()
if anomalies:
    explanation = ai.explain_anomaly(anomalies[0])
    print(f"AI Explanation: {explanation}")
```

### Alerting

```python
from app.alerts import AlertManager

manager = AlertManager()

# Create alert from anomalies
alert = manager.create_alert_from_anomalies(anomalies, "my_table")

# Send to all configured channels
results = manager.send_alert(alert)
print(f"Alert sent: {results}")
```

## 📁 Project Structure

```
data-quality-monitor/
├── app/
│   ├── collectors/          # Data source collectors
│   │   ├── database.py      # SQL database collector
│   │   └── stream.py        # Kafka/Redis collector
│   ├── analyzers/           # Quality analysis
│   │   ├── quality_checker.py   # Rule-based checks
│   │   ├── anomaly_detector.py  # Statistical detection
│   │   └── ai_analyzer.py       # LLM-powered analysis
│   ├── alerts/              # Alert management
│   │   ├── alert_manager.py     # Alert routing
│   │   ├── slack_notifier.py    # Slack integration
│   │   └── email_notifier.py    # Email integration
│   ├── config.py            # Configuration
│   └── models.py            # Pydantic models
├── streamlit_app.py         # Dashboard UI
└── requirements.txt
```

## 🔧 Configuration

| Variable | Description | Required |
|----------|-------------|----------|
| `ANTHROPIC_API_KEY` | Claude API key | For AI features |
| `OPENAI_API_KEY` | OpenAI API key | Alternative to Claude |
| `DATABASE_URL` | PostgreSQL connection | For DB monitoring |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka servers | For stream monitoring |
| `SLACK_WEBHOOK_URL` | Slack webhook | For Slack alerts |
| `SENDGRID_API_KEY` | SendGrid API key | For email alerts |

## 📊 Quality Checks Available

| Check Type | Description |
|------------|-------------|
| `NULL_CHECK` | Percentage of null values |
| `DUPLICATE_CHECK` | Duplicate rows or keys |
| `TYPE_CHECK` | Data type validation |
| `RANGE_CHECK` | Numeric range validation |
| `PATTERN_CHECK` | Regex pattern matching |
| `FRESHNESS_CHECK` | Data recency |
| `VOLUME_CHECK` | Row count thresholds |

## 🧪 Testing

```bash
pytest tests/ -v
```

## 📄 License

MIT License

## 🙏 Built With

- [Pandas](https://pandas.pydata.org/) - Data manipulation
- [Anthropic Claude](https://anthropic.com/) - AI analysis
- [Streamlit](https://streamlit.io/) - Dashboard
- [Plotly](https://plotly.com/) - Visualizations
- [SciPy](https://scipy.org/) - Statistical analysis
