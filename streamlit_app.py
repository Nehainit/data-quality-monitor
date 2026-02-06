"""Streamlit dashboard for Data Quality Monitor."""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go

import sys
sys.path.insert(0, str(Path(__file__).parent))

from app.models import QualityRule, CheckType, Severity
from app.analyzers import QualityChecker, AnomalyDetector, AIAnalyzer

# Page config
st.set_page_config(
    page_title="Data Quality Monitor",
    page_icon="🔍",
    layout="wide",
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(135deg, #ef4444 0%, #f97316 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .metric-card {
        background: white;
        border-radius: 10px;
        padding: 20px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }
    .alert-critical { border-left: 4px solid #ef4444; background: #fef2f2; }
    .alert-error { border-left: 4px solid #f97316; background: #fff7ed; }
    .alert-warning { border-left: 4px solid #eab308; background: #fefce8; }
    .alert-info { border-left: 4px solid #3b82f6; background: #eff6ff; }
    .score-good { color: #16a34a; }
    .score-warning { color: #eab308; }
    .score-bad { color: #ef4444; }
</style>
""", unsafe_allow_html=True)


def generate_sample_data():
    """Generate sample data for demo."""
    np.random.seed(42)
    n = 1000

    data = {
        "id": range(1, n + 1),
        "timestamp": pd.date_range(end=datetime.now(), periods=n, freq="1min"),
        "user_id": np.random.randint(1, 100, n),
        "amount": np.random.exponential(100, n).round(2),
        "status": np.random.choice(["completed", "pending", "failed"], n, p=[0.8, 0.15, 0.05]),
        "email": [f"user{i}@example.com" for i in np.random.randint(1, 100, n)],
        "country": np.random.choice(["US", "UK", "CA", "DE", "FR"], n),
    }

    df = pd.DataFrame(data)

    # Inject some quality issues
    # Add nulls
    null_indices = np.random.choice(n, 30, replace=False)
    df.loc[null_indices, "amount"] = np.nan

    # Add duplicates
    df = pd.concat([df, df.sample(20)], ignore_index=True)

    # Add outliers
    outlier_indices = np.random.choice(len(df), 10, replace=False)
    df.loc[outlier_indices, "amount"] = df["amount"].mean() + df["amount"].std() * 5

    return df


def main():
    st.markdown('<p class="main-header">🔍 Real-Time Data Quality Monitor</p>', unsafe_allow_html=True)
    st.markdown("AI-powered monitoring with anomaly detection and smart alerts")

    # Initialize session state
    if "df" not in st.session_state:
        st.session_state.df = generate_sample_data()
    if "anomalies" not in st.session_state:
        st.session_state.anomalies = []

    df = st.session_state.df

    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuration")

        # Data source
        st.subheader("Data Source")
        source_option = st.radio(
            "Select source:",
            ["Sample Data", "Upload CSV", "Database"],
        )

        if source_option == "Upload CSV":
            uploaded = st.file_uploader("Upload CSV", type=["csv"])
            if uploaded:
                st.session_state.df = pd.read_csv(uploaded)
                df = st.session_state.df
                st.success("Data loaded!")

        # Refresh
        if st.button("🔄 Refresh Data"):
            st.session_state.df = generate_sample_data()
            st.rerun()

        st.divider()

        # Thresholds
        st.subheader("Alert Thresholds")
        null_threshold = st.slider("Null Rate %", 0, 50, 5)
        dup_threshold = st.slider("Duplicate Rate %", 0, 20, 2)
        anomaly_threshold = st.slider("Anomaly Z-Score", 1.0, 5.0, 2.5)

    # Main content
    tabs = st.tabs(["📊 Overview", "🔍 Quality Checks", "⚠️ Anomalies", "📈 Trends", "🤖 AI Insights"])

    with tabs[0]:  # Overview
        st.subheader("Data Quality Overview")

        # Run quality checks
        checker = QualityChecker()
        rules = [
            QualityRule(name="Null Check - Amount", check_type=CheckType.NULL_CHECK, column="amount", threshold=null_threshold),
            QualityRule(name="Duplicate Check", check_type=CheckType.DUPLICATE_CHECK, threshold=dup_threshold),
            QualityRule(name="Range Check - Amount", check_type=CheckType.RANGE_CHECK, column="amount", min_value=0, max_value=10000),
        ]

        report = checker.generate_report(df, rules, "transactions")

        # Score display
        col1, col2, col3, col4 = st.columns(4)

        score_class = "score-good" if report.overall_score >= 80 else "score-warning" if report.overall_score >= 60 else "score-bad"

        with col1:
            st.markdown(f"""
            <div class="metric-card">
                <h4>Quality Score</h4>
                <h1 class="{score_class}">{report.overall_score:.0f}/100</h1>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.metric("Total Rows", f"{len(df):,}")

        with col3:
            st.metric("Checks Passed", f"{report.passed_checks}/{report.total_checks}")

        with col4:
            null_rate = df.isnull().sum().sum() / df.size * 100
            st.metric("Null Rate", f"{null_rate:.1f}%")

        # Quick stats
        st.subheader("Data Profile")

        profile = checker.quick_profile(df)

        col1, col2 = st.columns(2)

        with col1:
            st.write("**Basic Stats:**")
            st.write(f"- Rows: {profile['row_count']:,}")
            st.write(f"- Columns: {profile['column_count']}")
            st.write(f"- Duplicates: {profile['duplicate_rows']}")
            st.write(f"- Memory: {profile['memory_mb']:.2f} MB")

        with col2:
            st.write("**Column Types:**")
            for col, info in list(profile['columns'].items())[:5]:
                st.write(f"- `{col}`: {info['dtype']} ({info['null_count']} nulls)")

    with tabs[1]:  # Quality Checks
        st.subheader("Quality Check Results")

        for result in report.check_results:
            status_icon = "✅" if result.passed else "❌"
            severity_class = "alert-info" if result.passed else "alert-warning"

            st.markdown(f"""
            <div class="{severity_class}" style="padding: 15px; margin: 10px 0; border-radius: 5px;">
                <strong>{status_icon} {result.rule_name}</strong>
                <br>{result.message}
                {f"<br><small>Affected rows: {result.affected_rows}</small>" if result.affected_rows else ""}
            </div>
            """, unsafe_allow_html=True)

        # Column-level details
        st.subheader("Column Details")

        selected_col = st.selectbox("Select column:", df.columns)

        if selected_col:
            col_data = df[selected_col]

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Null Count", col_data.isnull().sum())
            with col2:
                st.metric("Unique Values", col_data.nunique())
            with col3:
                st.metric("Null %", f"{col_data.isnull().mean()*100:.1f}%")

            # Distribution
            if pd.api.types.is_numeric_dtype(col_data):
                fig = px.histogram(df, x=selected_col, title=f"Distribution of {selected_col}")
                st.plotly_chart(fig, use_container_width=True)

    with tabs[2]:  # Anomalies
        st.subheader("Anomaly Detection")

        # Run anomaly detection
        detector = AnomalyDetector()
        anomalies = detector.detect_statistical_anomalies(df, "transactions")

        if anomalies:
            st.warning(f"⚠️ {len(anomalies)} anomalies detected!")

            for anomaly in anomalies[:10]:
                severity_class = f"alert-{anomaly.severity.value}"

                st.markdown(f"""
                <div class="{severity_class}" style="padding: 15px; margin: 10px 0; border-radius: 5px;">
                    <strong>{anomaly.anomaly_type}</strong>
                    <br>Column: {anomaly.column or 'N/A'}
                    <br>Value: {anomaly.current_value:.2f} (expected: {anomaly.expected_value:.2f})
                    <br>Deviation: {anomaly.deviation:.1f}σ
                </div>
                """, unsafe_allow_html=True)
        else:
            st.success("✅ No anomalies detected!")

        # Anomaly visualization for numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if numeric_cols:
            selected = st.selectbox("Visualize column:", numeric_cols, key="anomaly_col")

            fig = go.Figure()
            fig.add_trace(go.Scatter(
                y=df[selected],
                mode='markers',
                name='Values',
                marker=dict(size=5),
            ))

            # Add threshold lines
            mean = df[selected].mean()
            std = df[selected].std()

            fig.add_hline(y=mean + 2.5*std, line_dash="dash", line_color="red", annotation_text="Upper Threshold")
            fig.add_hline(y=mean - 2.5*std, line_dash="dash", line_color="red", annotation_text="Lower Threshold")
            fig.add_hline(y=mean, line_dash="dot", line_color="green", annotation_text="Mean")

            fig.update_layout(title=f"Anomaly Detection: {selected}")
            st.plotly_chart(fig, use_container_width=True)

    with tabs[3]:  # Trends
        st.subheader("Metric Trends")

        if "timestamp" in df.columns:
            # Time series of row counts
            df_ts = df.copy()
            df_ts["timestamp"] = pd.to_datetime(df_ts["timestamp"])
            hourly = df_ts.set_index("timestamp").resample("5min").size()

            fig = px.line(
                x=hourly.index,
                y=hourly.values,
                title="Data Volume Over Time",
                labels={"x": "Time", "y": "Row Count"}
            )
            st.plotly_chart(fig, use_container_width=True)

            # Null rate over time
            if "amount" in df.columns:
                null_rate = df_ts.set_index("timestamp")["amount"].isna().resample("5min").mean() * 100

                fig = px.line(
                    x=null_rate.index,
                    y=null_rate.values,
                    title="Null Rate Over Time (amount column)",
                    labels={"x": "Time", "y": "Null Rate %"}
                )
                fig.add_hline(y=null_threshold, line_dash="dash", line_color="red", annotation_text="Threshold")
                st.plotly_chart(fig, use_container_width=True)

    with tabs[4]:  # AI Insights
        st.subheader("AI-Powered Insights")

        if st.button("🤖 Generate AI Analysis", type="primary"):
            with st.spinner("AI is analyzing your data..."):
                try:
                    ai = AIAnalyzer()

                    # Generate summary
                    summary = ai.generate_report_summary(report)
                    st.markdown("### Executive Summary")
                    st.info(summary)

                    # Generate recommendations
                    recommendations = ai.generate_recommendations(report)
                    st.markdown("### Recommendations")
                    for i, rec in enumerate(recommendations, 1):
                        st.write(f"{i}. {rec}")

                    # If anomalies exist, explain them
                    if anomalies:
                        st.markdown("### Anomaly Analysis")
                        explanation = ai.explain_anomaly(anomalies[0])
                        st.write(explanation)

                except Exception as e:
                    st.error(f"AI analysis requires API key. Error: {e}")
                    st.info("Add ANTHROPIC_API_KEY or OPENAI_API_KEY to .env file")

        else:
            st.info("Click 'Generate AI Analysis' to get AI-powered insights about your data quality")


if __name__ == "__main__":
    main()
