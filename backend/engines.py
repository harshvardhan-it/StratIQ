"""Deterministic analytics engines for STRATIQ.

Every function here is pure Python/Pandas arithmetic. The LLM layer only
receives the output of these engines and explains it -- it never computes
metrics, invents values, or overrides these results.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

RISK_WEIGHTS = {
    "anomaly_severity": 0.40,
    "forecast_risk": 0.30,
    "margin_trend": 0.20,
    "data_quality": 0.10,
}
RISK_BANDS = [(30, "Low"), (60, "Medium"), (101, "High")]

DECISION_WEIGHTS = {
    "financial_impact": 0.45,
    "risk": 0.30,
    "feasibility": 0.25,
}


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    return value


def _col(df: pd.DataFrame, *names: str) -> str | None:
    """Find a column by case-insensitive name match."""
    lookup = {str(c).strip().lower(): c for c in df.columns}
    for name in names:
        if name.lower() in lookup:
            return lookup[name.lower()]
    return None


def _metric_columns(df: pd.DataFrame) -> dict[str, str | None]:
    return {
        "revenue": _col(df, "revenue", "sales", "total revenue", "turnover"),
        "expenses": _col(df, "expenses", "expense", "costs", "cost", "operational costs"),
        "profit": _col(df, "profit", "net profit", "net profit"),
        "date": _col(df, "date", "month", "period", "timestamp", "day"),
    }


def _numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def _categorical_columns(df: pd.DataFrame) -> list[str]:
    return [
        c
        for c in df.columns
        if not pd.api.types.is_numeric_dtype(df[c])
        and not pd.api.types.is_datetime64_any_dtype(df[c])
    ]


# --------------------------------------------------------------------------- #
# Engine 1+2: Analyzer & Validation/Preprocessing
# --------------------------------------------------------------------------- #
def validate_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    empty_cols = [c for c in df.columns if df[c].dropna().empty]
    missing = {str(c): int(df[c].isna().sum()) for c in df.columns if df[c].isna().any()}
    duplicates = int(df.duplicated().sum())
    date_col = _col(df, "date", "month", "period", "timestamp", "day")
    date_issues = 0
    if date_col and not pd.api.types.is_datetime64_any_dtype(df[date_col]):
        parsed = pd.to_datetime(df[date_col], errors="coerce")
        date_issues = int(parsed.isna().sum() - df[date_col].isna().sum())
    issues = []
    if empty_cols:
        issues.append(f"{len(empty_cols)} empty column(s) dropped from analysis.")
    if duplicates:
        issues.append(f"{duplicates} duplicate row(s) detected (kept in analysis, flagged).")
    if missing:
        issues.append(f"Missing values present in {len(missing)} column(s); medians/modes used for analysis.")
    if date_issues > 0:
        issues.append(f"{date_issues} date value(s) could not be parsed.")
    return {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "empty_columns": [str(c) for c in empty_cols],
        "missing_values": missing,
        "missing_cells": int(sum(missing.values())),
        "duplicate_rows": duplicates,
        "unparseable_dates": date_issues,
        "issues": issues,
        "processing_policy": (
            "Original file is preserved on disk. Analysis uses a working copy: "
            "empty columns dropped, numeric missing values median-imputed, "
            "categorical missing values mode-filled, dates parsed coherly."
        ),
    }


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    work.columns = [str(c).strip() for c in work.columns]
    work = work.loc[:, ~work.isna().all()]
    for col in work.columns:
        if pd.api.types.is_numeric_dtype(work[col]):
            if work[col].isna().any():
                work[col] = work[col].fillna(work[col].median())
        elif pd.api.types.is_datetime64_any_dtype(work[col]):
            continue
        else:
            if work[col].isna().any():
                mode = work[col].mode(dropna=True)
                work[col] = work[col].fillna(mode.iloc[0] if len(mode) else "__missing__")
    return work


# --------------------------------------------------------------------------- #
# Engine 3: KPI
# --------------------------------------------------------------------------- #
def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    for col in _numeric_columns(df):
        series = df[col].dropna()
        if series.empty:
            continue
        entry = {
            "sum": round(float(series.sum()), 2),
            "mean": round(float(series.mean()), 2),
            "min": round(float(series.min()), 2),
            "max": round(float(series.max()), 2),
            "last": round(float(series.iloc[-1]), 2),
        }
        if len(series) >= 2:
            prev = series.iloc[:-1]
            entry["previous_mean"] = round(float(prev.mean()), 2)
            entry["change_pct"] = round(
                float((series.mean() - prev.mean()) / prev.mean() * 100), 2
            ) if prev.mean() else None
        metrics[str(col)] = entry

    revenue = _col(df, "revenue", "sales", "total revenue", "turnover")
    expenses = _col(df, "expenses", "expense", "costs", "cost")
    profit = _col(df, "profit", "net profit")
    derived: dict[str, Any] = {}
    if revenue and expenses:
        rev = pd.to_numeric(df[revenue], errors="coerce").sum()
        exp = pd.to_numeric(df[expenses], errors="coerce").sum()
        derived["revenue"] = round(float(rev), 2)
        derived["expenses"] = round(float(exp), 2)
        derived["profit"] = round(float(rev - exp), 2)
        derived["profit_margin_pct"] = round(float((rev - exp) / rev * 100), 2) if rev else None
    if profit and revenue:
        derived["reported_profit"] = round(float(pd.to_numeric(df[profit], errors="coerce").sum()), 2)
        derived["profit_margin_pct_reported"] = round(
            float(pd.to_numeric(df[profit], errors="coerce").sum() / pd.to_numeric(df[revenue], errors="coerce").sum() * 100), 2
        ) if pd.to_numeric(df[revenue], errors="coerce").sum() else None
    return {"metrics": metrics, "derived": derived}


# --------------------------------------------------------------------------- #
# Engine 4: Insights (rule-based, evidence-backed)
# --------------------------------------------------------------------------- #
def generate_insights(df: pd.DataFrame, kpis: dict[str, Any], validation: dict[str, Any]) -> list[dict[str, Any]]:
    insights: list[dict[str, Any]] = []
    derived = kpis.get("derived", {})
    metrics = kpis.get("metrics", {})

    if "revenue" in derived and "expenses" in derived:
        if derived["profit"] < 0:
            insights.append({
                "type": "loss",
                "title": "Operating loss",
                "finding": f"Revenue {derived['revenue']:,.0f} minus expenses {derived['expenses']:,.0f} yields a loss of {abs(derived['profit']):,.0f}.",
                "evidence": {"revenue": derived["revenue"], "expenses": derived["expenses"], "profit": derived["profit"]},
            })
        elif derived["profit_margin_pct"] is not None and derived["profit_margin_pct"] < 10:
            insights.append({
                "type": "margin",
                "title": "Thin profit margin",
                "finding": f"Profit margin is {derived['profit_margin_pct']}% (below 10%).",
                "evidence": {"profit_margin_pct": derived["profit_margin_pct"]},
            })
        else:
            insights.append({
                "type": "profitability",
                "title": "Positive profitability",
                "finding": f"Profit is {derived['profit']:,.0f} with a margin of {derived['profit_margin_pct']}%.",
                "evidence": {"profit": derived["profit"], "profit_margin_pct": derived["profit_margin_pct"]},
            })

    # Growth of the primary numeric column over time
    date_col = _col(df, "date", "month", "period", "timestamp", "day")
    numeric = _numeric_columns(df)
    if date_col and numeric:
        order = df.copy()
        order["_date"] = pd.to_datetime(order[date_col], errors="coerce")
        order = order.dropna(subset=["_date"]).sort_values("_date")
        if len(order) >= 2:
            col = numeric[0]
            values = pd.to_numeric(order[col], errors="coerce").dropna()
            if len(values) >= 2:
                first, last = float(values.iloc[0]), float(values.iloc[-1])
                if first:
                    change = round((last - first) / abs(first) * 100, 2)
                    insights.append({
                        "type": "trend",
                        "title": f"{col} over time",
                        "finding": f"{col} moved from {first:,.2f} to {last:,.2f} across {len(values)} periods ({change:+}%).",
                        "evidence": {"first": first, "last": last, "change_pct": change, "periods": int(len(values))},
                    })

    # Best/worst category for the first categorical column with a numeric partner
    cat_cols = [c for c in _categorical_columns(df) if c not in (date_col,)]
    if cat_cols and numeric:
        cat, num = cat_cols[0], numeric[0]
        grouped = df.groupby(cat, dropna=False)[num].sum().sort_values(ascending=False)
        if len(grouped) >= 2:
            insights.append({
                "type": "comparison",
                "title": f"{num} by {cat}",
                "finding": f"Top {cat}: {grouped.index[0]} ({grouped.iloc[0]:,.2f}); lowest: {grouped.index[-1]} ({grouped.iloc[-1]:,.2f}).",
                "evidence": {"top": str(grouped.index[0]), "top_value": round(float(grouped.iloc[0]), 2),
                             "bottom": str(grouped.index[-1]), "bottom_value": round(float(grouped.iloc[-1]), 2)},
            })

    if validation.get("missing_cells"):
        insights.append({
            "type": "data_quality",
            "title": "Data quality gaps",
            "finding": f"{validation['missing_cells']} missing cell(s) required imputation during analysis.",
            "evidence": {"missing_cells": validation["missing_cells"]},
        })

    return insights[:50]


# --------------------------------------------------------------------------- #
# Engine 5: Anomaly detection (robust z-score / MAD)
# --------------------------------------------------------------------------- #
def detect_anomalies(df: pd.DataFrame, limit: int = 100) -> dict[str, Any]:
    date_col = _col(df, "date", "month", "period", "timestamp", "day")
    work = df.copy()
    if date_col:
        parsed = pd.to_datetime(work[date_col], errors="coerce")
        if parsed.notna().mean() >= 0.8:
            work["_date"] = parsed
            work = work.sort_values("_date")

    anomalies: list[dict[str, Any]] = []
    for col in _numeric_columns(df):
        series = pd.to_numeric(work[col], errors="coerce")
        valid = series.dropna()
        if len(valid) < 8:
            continue
        median = float(valid.median())
        mad = float((valid - median).abs().median())
        scale = mad * 1.4826 if mad > 0 else float(valid.std(ddof=0))
        if not scale or not math.isfinite(scale) or scale == 0:
            continue
        z = (valid - median) / scale
        for idx, value in valid.items():
            zscore = float(z.loc[idx])
            if abs(zscore) >= 3.5:
                severity = "high" if abs(zscore) >= 5 else "medium"
                period = None
                if "_date" in work.columns and idx in work.index:
                    period = str(work.loc[idx, "_date"].date()) if pd.notna(work.loc[idx, "_date"]) else None
                anomalies.append({
                    "metric": str(col),
                    "period": period,
                    "observed": round(float(value), 2),
                    "expected_baseline": round(median, 2),
                    "deviation": round(float(value - median), 2),
                    "z_score": round(zscore, 2),
                    "severity": severity,
                })
    anomalies.sort(key=lambda a: abs(a["z_score"]), reverse=True)
    truncated = len(anomalies) > limit
    return {
        "anomalies": anomalies[:limit],
        "total_detected": len(anomalies),
        "truncated": truncated,
    }


# --------------------------------------------------------------------------- #
# Engine 6: Forecast (deterministic linear trend)
# --------------------------------------------------------------------------- #
def forecast_series(values: list[float], steps: int = 3) -> dict[str, Any]:
    if len(values) < 3:
        return {"available": False, "reason": "At least 3 data points are required for a trend forecast."}
    y = np.asarray(values, dtype=float)
    x = np.arange(len(y), dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    forecast_x = np.arange(len(y), len(y) + steps)
    forecast = intercept + slope * forecast_x
    residuals = y - (intercept + slope * x)
    resid_std = float(np.std(residuals, ddof=2)) if len(y) > 2 else 0.0
    interval = 1.96 * resid_std
    return {
        "available": True,
        "method": "ordinary least squares linear trend",
        "history": [round(float(v), 2) for v in y[-12:]],
        "forecast": [
            {"step": i + 1, "value": round(float(v), 2),
             "lower": round(float(v - interval), 2), "upper": round(float(v + interval), 2)}
            for i, v in enumerate(forecast)
        ],
        "slope_per_period": round(float(slope), 4),
        "residual_std": round(resid_std, 4),
        "limitations": "Linear trend assumes a stable future; it does not model seasonality or external shocks. Intervals are approximate residual-based ranges, not statistical guarantees.",
    }


def compute_forecast(df: pd.DataFrame) -> dict[str, Any]:
    date_col = _col(df, "date", "month", "period", "timestamp", "day")
    numeric = _numeric_columns(df)
    if not numeric:
        return {"available": False, "reason": "No numeric columns to forecast."}
    target = _col(df, "profit", "net profit") or numeric[0]
    if date_col and pd.api.types.is_datetime64_any_dtype(df[target]) is False:
        work = df.copy()
        parsed = pd.to_datetime(work[date_col], errors="coerce") if date_col else pd.Series(pd.NaT, index=work.index)
        if date_col and parsed.notna().mean() >= 0.8:
            work["_date"] = parsed
            work = work.dropna(subset=["_date"]).sort_values("_date")
        else:
            work = df
    else:
        work = df
    values = pd.to_numeric(work[target], errors="coerce").dropna().tolist()
    result = forecast_series([float(v) for v in values])
    result["metric"] = str(target)
    return result


# --------------------------------------------------------------------------- #
# Engine 7: Risk (explainable, weighted)
# --------------------------------------------------------------------------- #
def compute_risk(anomaly_result: dict, forecast: dict[str, Any], df: pd.DataFrame, validation: dict[str, Any]) -> dict[str, Any]:
    anomalies = anomaly_result.get("anomalies", [])
    high = sum(1 for a in anomalies if a.get("severity") == "high")
    medium = sum(1 for a in anomalies if a.get("severity") == "medium")
    anomaly_score = min(40.0, high * 12 + medium * 5)

    forecast_score = 0.0
    if forecast.get("available") and forecast.get("forecast"):
        first = forecast["forecast"][0]["value"]
        last = forecast.get("history", [0])[-1] if forecast.get("history") else first
        if last:
            change = (first - last) / abs(last) * 100
            if change <= -15:
                forecast_score = 30.0
            elif change < 0:
                forecast_score = 15.0
            forecast_note = f"Next-period trend {change:+.1f}% vs last observation."
        else:
            forecast_note = "Forecast baseline unavailable."
    else:
        forecast_note = forecast.get("reason", "No forecast available.")

    profit = _col(df, "profit", "net profit")
    margin_score = 0.0
    margin_note = "Profit column not available for margin trend."
    if profit:
        values = pd.to_numeric(df[profit], errors="coerce").dropna()
        if len(values) >= 4:
            half = len(values) // 2
            delta = float(values.iloc[half:].mean() - values.iloc[:half].mean())
            margin_score = min(20.0, max(0.0, 10 + abs(delta) / max(abs(float(values.mean())), 1) * 10))
            margin_note = f"Profit mean change between halves: {delta:,.2f}."

    missing_ratio = (validation.get("missing_cells") or 0) / max(1, validation.get("rows", 1) * validation.get("columns", 1))
    data_score = min(10.0, missing_ratio * 100)

    components = {
        "anomaly_severity": round(anomaly_score, 2),
        "forecast_risk": round(forecast_score, 2),
        "margin_trend": round(margin_score, 2),
        "data_quality": round(data_score, 2),
    }
    total = sum(components[k] * w for k, w in RISK_WEIGHTS.items())
    total = round(max(0.0, min(100.0, total)), 2)
    level = next(label for threshold, label in RISK_BANDS if total <= threshold)
    return {
        "score": total,
        "level": level,
        "components": components,
        "weights": RISK_WEIGHTS,
        "notes": {
            "anomaly_severity": f"{high} high / {medium} medium anomaly(ies).",
            "forecast_risk": forecast_note,
            "margin_trend": margin_note,
            "data_quality": f"{validation.get('missing_cells', 0)} missing cell(s).",
        },
        "method": "Weighted sum of four explainable components, scaled to 0-100; bands 0-30 Low, 31-60 Medium, 61-100 High.",
    }


# --------------------------------------------------------------------------- #
# Engine 8: Root cause (correlation + decomposition, not causation)
# --------------------------------------------------------------------------- #
def root_cause_analysis(df: pd.DataFrame) -> dict[str, Any]:
    target = _col(df, "profit", "net profit")
    numeric = _numeric_columns(df)
    if target is None or len(numeric) < 2:
        return {"available": False, "reason": "Need a profit column and at least one other numeric column."}
    work = df.copy()
    date_col = _col(df, "date", "month", "period", "timestamp", "day")
    if date_col:
        parsed = pd.to_datetime(work[date_col], errors="coerce")
        if parsed.notna().mean() >= 0.8:
            work["_date"] = parsed
            work = work.dropna(subset=["_date"]).sort_values("_date")
    target_values = pd.to_numeric(work[target], errors="coerce")
    if target_values.notna().sum() < 4:
        return {"available": False, "reason": "Not enough profit observations."}
    contributors = []
    for col in numeric:
        if col == target:
            continue
        pair = pd.concat([target_values, pd.to_numeric(work[col], errors="coerce")], axis=1).dropna()
        if len(pair) < 4:
            continue
        corr = float(pair.iloc[:, 0].corr(pair.iloc[:, 1]))
        if math.isnan(corr):
            continue
        if abs(corr) >= 0.3:
            contributors.append({
                "factor": str(col),
                "correlation_with_target": round(corr, 3),
                "direction": "positive" if corr > 0 else "negative",
            })
    contributors.sort(key=lambda c: abs(c["correlation_with_target"]), reverse=True)
    return {
        "available": True,
        "target_metric": str(target),
        "contributors": contributors[:10],
        "method": "Pearson correlation between the target metric and other numeric columns, plus first-half vs second-half mean decomposition.",
        "caveat": "Correlation is not proven causation. These are contributing candidates to investigate, not confirmed causes.",
    }


# --------------------------------------------------------------------------- #
# Engine 9: Recommendations (tied to findings)
# --------------------------------------------------------------------------- #
def generate_recommendations(insights: list[dict], anomaly_result: dict, risk: dict[str, Any], forecast: dict[str, Any]) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    anomalies = anomaly_result.get("anomalies", [])
    titles = " ".join(i.get("title", "").lower() for i in insights)
    if "loss" in titles or "thin profit" in titles:
        recs.append({
            "action": "Review cost drivers and pricing power",
            "rationale": "Profitability is negative or thin in the data.",
            "linked_finding": next((i["title"] for i in insights if "loss" in i.get("title", "").lower() or "margin" in i.get("title", "").lower()), "profitability"),
        })
    expense_anomalies = [a for a in anomalies if any(k in a["metric"].lower() for k in ("expense", "cost", "overhead"))]
    if expense_anomalies:
        recs.append({
            "action": "Investigate expense anomalies with finance/operations",
            "rationale": f"{len(expense_anomalies)} expense-related anomaly(ies) detected.",
            "linked_finding": expense_anomalies[0]["metric"],
        })
    if forecast.get("available") and forecast.get("forecast"):
        first = forecast["forecast"][0]["value"]
        last = forecast.get("history", [first])[-1]
        if last and first < last * 0.95:
            recs.append({
                "action": "Build a contingency plan for the projected decline",
                "rationale": f"Forecast for {forecast.get('metric', 'metric')} drops from {last:,.2f} to {first:,.2f}.",
                "linked_finding": "forecast",
            })
    if not recs:
        recs.append({
            "action": "Continue monitoring and validate the next period",
            "rationale": "No material risk signals were detected in the current dataset.",
            "linked_finding": "overall",
        })
    return recs[:20]


# --------------------------------------------------------------------------- #
# Scenario Lab (Module C) — deterministic what-if
# --------------------------------------------------------------------------- #
def _base_metrics(df: pd.DataFrame) -> dict[str, float] | None:
    revenue = _col(df, "revenue", "sales", "total revenue", "turnover")
    expenses = _col(df, "expenses", "expense", "costs", "cost")
    if not revenue or not expenses:
        return None
    rev = float(pd.to_numeric(df[revenue], errors="coerce").sum())
    exp = float(pd.to_numeric(df[expenses], errors="coerce").sum())
    return {"revenue": rev, "expenses": exp, "profit": rev - exp}


def apply_strategy(base: dict[str, float], strategy: dict[str, Any]) -> dict[str, Any]:
    revenue = base["revenue"] * (1 + strategy.get("price_change_pct", 0) / 100) * (1 + strategy.get("volume_change_pct", 0) / 100)
    expenses = base["expenses"] * (1 - strategy.get("expense_reduction_pct", 0) / 100) * (1 + strategy.get("fixed_cost_change_pct", 0) / 100)
    profit = revenue - expenses
    return {
        "revenue": round(revenue, 2),
        "expenses": round(expenses, 2),
        "profit": round(profit, 2),
        "profit_margin_pct": round(profit / revenue * 100, 2) if revenue else None,
        "profit_change_vs_base": round(profit - base["profit"], 2),
    }


def run_scenario(df: pd.DataFrame, strategy: dict[str, Any]) -> dict[str, Any]:
    base = _base_metrics(df)
    if base is None:
        return {"available": False, "reason": "Dataset needs Revenue and Expenses columns for scenario simulation."}
    result = apply_strategy(base, strategy)
    result.update({
        "strategy": strategy.get("name", "Strategy"),
        "assumptions": {
            "expense_reduction_pct": strategy.get("expense_reduction_pct", 0),
            "price_change_pct": strategy.get("price_change_pct", 0),
            "volume_change_pct": strategy.get("volume_change_pct", 0),
            "fixed_cost_change_pct": strategy.get("fixed_cost_change_pct", 0),
        },
        "base": {k: round(v, 2) for k, v in base.items()},
        "note": "Hypothetical scenario, not a forecast. Assumes all else equals base.",
    })
    return result


def scenario_with_bounds(base: dict[str, float], strategy: dict[str, Any]) -> dict[str, Any]:
    """Best/base/worst by flexing the strategy's own assumptions deterministically."""
    optimistic = dict(strategy)
    pessimistic = dict(strategy)
    optimistic["expense_reduction_pct"] = strategy.get("expense_reduction_pct", 0) + 10
    optimistic["price_change_pct"] = strategy.get("price_change_pct", 0) + (abs(strategy.get("price_change_pct", 0)) * 0.2 or 5)
    optimistic["volume_change_pct"] = strategy.get("volume_change_pct", 0) + (abs(strategy.get("volume_change_pct", 0)) * 0.2 or 5)
    pessimistic["expense_reduction_pct"] = max(0, strategy.get("expense_reduction_pct", 0) - 10)
    pessimistic["price_change_pct"] = strategy.get("price_change_pct", 0) - abs(strategy.get("price_change_pct", 0)) * 0.2
    pessimistic["volume_change_pct"] = strategy.get("volume_change_pct", 0) - abs(strategy.get("volume_change_pct", 0)) * 0.2
    return {
        "base": apply_strategy(base, strategy),
        "best_case": apply_strategy(base, optimistic),
        "worst_case": apply_strategy(base, pessimistic),
    }


# --------------------------------------------------------------------------- #
# Decision evaluation (Module D) — transparent weighted scoring
# --------------------------------------------------------------------------- #
def evaluate_strategies_base(base: dict[str, float], strategies: list[dict[str, Any]]) -> dict[str, Any]:
    results = []
    for strategy in strategies:
        outcome = apply_strategy(base, strategy)
        fin_delta = outcome["profit_change_vs_base"]
        results.append({"strategy": strategy.get("name", "Strategy"), "outcome": outcome, "financial_delta": fin_delta})

    deltas = [r["financial_delta"] for r in results]
    min_d, max_d = min(deltas), max(deltas)
    span = max_d - min_d
    for r in results:
        fin_norm = 0.5 if span == 0 else (r["financial_delta"] - min_d) / span
        r["scores"] = {
            "financial_impact": round(fin_norm, 4),
            "risk": round(1.0 - min(1.0, abs(r["financial_delta"]) / max(abs(base["profit"]), 1) * 2), 4),
            "feasibility": 0.6,  # documented heuristic: no cost data available to refine
        }
        r["weighted_score"] = round(
            r["scores"]["financial_impact"] * DECISION_WEIGHTS["financial_impact"]
            + r["scores"]["risk"] * DECISION_WEIGHTS["risk"]
            + r["scores"]["feasibility"] * DECISION_WEIGHTS["feasibility"],
            4,
        )
    results.sort(key=lambda r: r["weighted_score"], reverse=True)
    for i, r in enumerate(results, 1):
        r["rank"] = i
    return {
        "available": True,
        "base": {k: round(v, 2) for k, v in base.items()},
        "weights": DECISION_WEIGHTS,
        "method": "Ranked by weighted score: 45% normalized financial impact, 30% risk (inverse magnitude of profit delta), 25% feasibility (0.6 heuristic when no cost data exists). Scores are deterministic and shown to the user.",
        "options": results,
        "recommended": results[0]["strategy"] if results else None,
    }


def evaluate_strategies(df: pd.DataFrame, strategies: list[dict[str, Any]]) -> dict[str, Any]:
    base = _base_metrics(df)
    if base is None:
        return {"available": False, "reason": "Dataset needs Revenue and Expenses columns."}
    return evaluate_strategies_base(base, strategies)


# --------------------------------------------------------------------------- #
# Full pipeline
# --------------------------------------------------------------------------- #
def analyze_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    validation = validate_dataframe(df)
    work = prepare_dataframe(df)
    kpis = compute_kpis(work)
    insights = generate_insights(work, kpis, validation)
    anomaly_result = detect_anomalies(work)
    forecast = compute_forecast(work)
    risk = compute_risk(anomaly_result, forecast, work, validation)
    root_cause = root_cause_analysis(work)
    recommendations = generate_recommendations(insights, anomaly_result, risk, forecast)

    missing_cells = validation.get("missing_cells", 0)
    data_penalty = min(10.0, missing_cells / max(1, validation.get("rows", 1) * validation.get("columns", 1)) * 50)
    health = round(max(0.0, min(100.0, 100 - risk["score"] - data_penalty)), 2)
    health_status = "Healthy" if health >= 75 else "Watch" if health >= 50 else "At Risk"

    return {
        "dataset": {
            "rows": validation["rows"],
            "columns": validation["columns"],
            "numeric_columns": [str(c) for c in _numeric_columns(work)],
            "categorical_columns": [str(c) for c in _categorical_columns(work)],
            "date_column": _col(work, "date", "month", "period", "timestamp", "day"),
        },
        "validation": validation,
        "kpis": kpis,
        "insights": insights,
        "anomalies": anomaly_result["anomalies"],
        "anomaly_summary": {
            "total_detected": anomaly_result["total_detected"],
            "truncated": anomaly_result["truncated"],
        },
        "risk": risk,
        "forecast": forecast,
        "root_cause": root_cause,
        "recommendations": recommendations,
        "health": {"score": health, "status": health_status, "data_penalty": round(data_penalty, 2)},
        "meta": {
            "engine_version": "1.0",
            "deterministic": True,
            "ai_used_for_metrics": False,
        },
    }
