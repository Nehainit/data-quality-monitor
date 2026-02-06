"""Data quality checking engine."""

from typing import Any
from datetime import datetime
import pandas as pd
import numpy as np
import re

from app.models import (
    QualityRule,
    QualityCheckResult,
    CheckType,
    Severity,
    QualityReport,
)


class QualityChecker:
    """Run quality checks on data."""

    def __init__(self):
        self._check_functions = {
            CheckType.NULL_CHECK: self._check_nulls,
            CheckType.DUPLICATE_CHECK: self._check_duplicates,
            CheckType.TYPE_CHECK: self._check_types,
            CheckType.RANGE_CHECK: self._check_range,
            CheckType.PATTERN_CHECK: self._check_pattern,
            CheckType.FRESHNESS_CHECK: self._check_freshness,
            CheckType.VOLUME_CHECK: self._check_volume,
        }

    def run_checks(
        self,
        df: pd.DataFrame,
        rules: list[QualityRule],
    ) -> list[QualityCheckResult]:
        """Run all quality checks."""
        results = []

        for rule in rules:
            if not rule.enabled:
                continue

            check_func = self._check_functions.get(rule.check_type)
            if check_func:
                result = check_func(df, rule)
                results.append(result)

        return results

    def generate_report(
        self,
        df: pd.DataFrame,
        rules: list[QualityRule],
        source_name: str,
    ) -> QualityReport:
        """Generate comprehensive quality report."""
        results = self.run_checks(df, rules)

        passed = sum(1 for r in results if r.passed)
        failed = len(results) - passed

        # Calculate overall score
        if results:
            score = (passed / len(results)) * 100
        else:
            score = 100.0

        return QualityReport(
            source_name=source_name,
            overall_score=round(score, 2),
            total_checks=len(results),
            passed_checks=passed,
            failed_checks=failed,
            check_results=results,
            anomalies=[],
        )

    def _check_nulls(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check for null values."""
        if rule.column and rule.column in df.columns:
            null_count = df[rule.column].isnull().sum()
            total = len(df)
        else:
            null_count = df.isnull().sum().sum()
            total = df.size

        null_rate = (null_count / total * 100) if total > 0 else 0
        threshold = rule.threshold or 5.0
        passed = null_rate <= threshold

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.NULL_CHECK,
            passed=passed,
            actual_value=null_rate,
            expected_value=0,
            threshold=threshold,
            affected_rows=int(null_count),
            message=f"Null rate: {null_rate:.2f}% (threshold: {threshold}%)",
        )

    def _check_duplicates(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check for duplicate rows."""
        if rule.column and rule.column in df.columns:
            duplicates = df[rule.column].duplicated().sum()
        else:
            duplicates = df.duplicated().sum()

        total = len(df)
        dup_rate = (duplicates / total * 100) if total > 0 else 0
        threshold = rule.threshold or 0.0
        passed = dup_rate <= threshold

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.DUPLICATE_CHECK,
            passed=passed,
            actual_value=dup_rate,
            expected_value=0,
            threshold=threshold,
            affected_rows=int(duplicates),
            message=f"Duplicate rate: {dup_rate:.2f}% ({duplicates} rows)",
        )

    def _check_types(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check data types."""
        if not rule.column or rule.column not in df.columns:
            return QualityCheckResult(
                rule_name=rule.name,
                check_type=CheckType.TYPE_CHECK,
                passed=False,
                message=f"Column {rule.column} not found",
            )

        col = df[rule.column]
        expected_pattern = rule.expected_pattern  # e.g., "integer", "float", "date"

        invalid_count = 0
        sample_failures = []

        if expected_pattern == "integer":
            numeric = pd.to_numeric(col, errors='coerce')
            invalid = numeric.isna() & col.notna()
            invalid_count = invalid.sum()
            sample_failures = col[invalid].head(5).tolist()

        elif expected_pattern == "float":
            numeric = pd.to_numeric(col, errors='coerce')
            invalid = numeric.isna() & col.notna()
            invalid_count = invalid.sum()
            sample_failures = col[invalid].head(5).tolist()

        elif expected_pattern == "date":
            parsed = pd.to_datetime(col, errors='coerce')
            invalid = parsed.isna() & col.notna()
            invalid_count = invalid.sum()
            sample_failures = col[invalid].head(5).tolist()

        passed = invalid_count == 0

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.TYPE_CHECK,
            passed=passed,
            actual_value=invalid_count,
            expected_value=0,
            affected_rows=int(invalid_count),
            sample_failures=sample_failures,
            message=f"Type check: {invalid_count} invalid values for {expected_pattern}",
        )

    def _check_range(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check value ranges."""
        if not rule.column or rule.column not in df.columns:
            return QualityCheckResult(
                rule_name=rule.name,
                check_type=CheckType.RANGE_CHECK,
                passed=False,
                message=f"Column {rule.column} not found",
            )

        col = pd.to_numeric(df[rule.column], errors='coerce')
        violations = pd.Series([False] * len(col))

        if rule.min_value is not None:
            violations |= col < rule.min_value

        if rule.max_value is not None:
            violations |= col > rule.max_value

        violation_count = violations.sum()
        passed = violation_count == 0

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.RANGE_CHECK,
            passed=passed,
            actual_value=violation_count,
            expected_value=0,
            affected_rows=int(violation_count),
            sample_failures=df[rule.column][violations].head(5).tolist(),
            message=f"Range violations: {violation_count} (min={rule.min_value}, max={rule.max_value})",
        )

    def _check_pattern(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check regex pattern matching."""
        if not rule.column or rule.column not in df.columns:
            return QualityCheckResult(
                rule_name=rule.name,
                check_type=CheckType.PATTERN_CHECK,
                passed=False,
                message=f"Column {rule.column} not found",
            )

        if not rule.expected_pattern:
            return QualityCheckResult(
                rule_name=rule.name,
                check_type=CheckType.PATTERN_CHECK,
                passed=False,
                message="No pattern specified",
            )

        col = df[rule.column].astype(str)
        matches = col.str.match(rule.expected_pattern, na=False)
        non_matches = (~matches) & df[rule.column].notna()
        violation_count = non_matches.sum()

        passed = violation_count == 0

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.PATTERN_CHECK,
            passed=passed,
            actual_value=violation_count,
            expected_value=0,
            affected_rows=int(violation_count),
            sample_failures=col[non_matches].head(5).tolist(),
            message=f"Pattern mismatches: {violation_count}",
        )

    def _check_freshness(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check data freshness."""
        if not rule.column or rule.column not in df.columns:
            return QualityCheckResult(
                rule_name=rule.name,
                check_type=CheckType.FRESHNESS_CHECK,
                passed=False,
                message=f"Column {rule.column} not found",
            )

        col = pd.to_datetime(df[rule.column], errors='coerce')
        max_date = col.max()
        now = pd.Timestamp.now()

        if pd.isna(max_date):
            return QualityCheckResult(
                rule_name=rule.name,
                check_type=CheckType.FRESHNESS_CHECK,
                passed=False,
                message="No valid dates found",
            )

        hours_old = (now - max_date).total_seconds() / 3600
        threshold_hours = rule.threshold or 24

        passed = hours_old <= threshold_hours

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.FRESHNESS_CHECK,
            passed=passed,
            actual_value=round(hours_old, 2),
            threshold=threshold_hours,
            message=f"Data is {hours_old:.1f} hours old (threshold: {threshold_hours}h)",
        )

    def _check_volume(self, df: pd.DataFrame, rule: QualityRule) -> QualityCheckResult:
        """Check data volume."""
        row_count = len(df)
        min_rows = rule.min_value or 0
        max_rows = rule.max_value

        passed = row_count >= min_rows
        if max_rows:
            passed = passed and row_count <= max_rows

        return QualityCheckResult(
            rule_name=rule.name,
            check_type=CheckType.VOLUME_CHECK,
            passed=passed,
            actual_value=row_count,
            expected_value=min_rows,
            message=f"Row count: {row_count} (expected: {min_rows}-{max_rows or 'unlimited'})",
        )

    def quick_profile(self, df: pd.DataFrame) -> dict[str, Any]:
        """Generate quick data profile."""
        return {
            "row_count": len(df),
            "column_count": len(df.columns),
            "null_count": int(df.isnull().sum().sum()),
            "null_rate": round(df.isnull().sum().sum() / df.size * 100, 2),
            "duplicate_rows": int(df.duplicated().sum()),
            "memory_mb": round(df.memory_usage(deep=True).sum() / 1024 / 1024, 2),
            "columns": {
                col: {
                    "dtype": str(df[col].dtype),
                    "null_count": int(df[col].isnull().sum()),
                    "unique_count": int(df[col].nunique()),
                }
                for col in df.columns
            },
        }
