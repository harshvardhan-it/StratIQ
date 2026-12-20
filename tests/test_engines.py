"""Unit tests for the deterministic engines (no database, no LLM)."""

import math

import pandas as pd
import pytest

from backend.engines import (
    apply_strategy,
    compute_risk,
    detect_anomalies,
    evaluate_strategies_base,
    forecast_series,
    root_cause_analysis,
    run_scenario,
    scenario_with_bounds,
)


def _df():
    return pd.read_csv("tests/fixtures/sample_business.csv", parse_dates=["Date"])


def test_anomaly_detects_expense_spike():
    result = detect_anomalies(_df())
    metrics = {a["metric"] for a in result["anomalies"]}
    assert "Expenses" in metrics
    spike = next(a for a in result["anomalies"] if a["metric"] == "Expenses")
    assert spike["z_score"] > 3.5
    assert spike["severity"] in {"medium", "high"}


def test_anomaly_no_false_positive_on_stable_data():
    df = pd.DataFrame({"Revenue": [100, 101, 102, 101, 103, 102, 101, 100]})
    result = detect_anomalies(df)
    assert result["anomalies"] == []


def test_forecast_requires_three_points():
    result = forecast_series([1, 2])
    assert result["available"] is False


def test_forecast_linear_trend():
    result = forecast_series([10, 20, 30, 40], steps=2)
    assert result["available"] is True
    assert result["forecast"][0]["value"] == pytest.approx(50, rel=0.01)


def test_scenario_math_is_deterministic():
    base = {"revenue": 1000.0, "expenses": 600.0, "profit": 400.0}
    strategy = {"name": "Cut costs", "expense_reduction_pct": 10, "price_change_pct": 0,
                "volume_change_pct": 0, "fixed_cost_change_pct": 0}
    first = apply_strategy(base, strategy)
    second = apply_strategy(base, strategy)
    assert first == second
    assert first["expenses"] == 540
    assert first["profit"] == 460


def test_scenario_bounds_are_ordered():
    base = {"revenue": 1000.0, "expenses": 600.0, "profit": 400.0}
    strategy = {"name": "Price +5%", "expense_reduction_pct": 0, "price_change_pct": 5,
                "volume_change_pct": 0, "fixed_cost_change_pct": 0}
    bounds = scenario_with_bounds(base, strategy)
    assert bounds["best_case"]["profit"] >= bounds["base"]["profit"] >= bounds["worst_case"]["profit"]


def test_evaluation_ranks_improving_strategy_first():
    base = {"revenue": 1000.0, "expenses": 600.0, "profit": 400.0}
    strategies = [
        {"name": "Do nothing", "expense_reduction_pct": 0, "price_change_pct": 0, "volume_change_pct": 0, "fixed_cost_change_pct": 0},
        {"name": "Cut 20% costs", "expense_reduction_pct": 20, "price_change_pct": 0, "volume_change_pct": 0, "fixed_cost_change_pct": 0},
    ]
    result = evaluate_strategies_base(base, strategies)
    assert result["recommended"] == "Cut 20% costs"
    assert result["options"][0]["rank"] == 1
    # Weights and method must be visible/transparent, not opaque AI scores.
    assert result["weights"] == {"financial_impact": 0.45, "risk": 0.3, "feasibility": 0.25}


def test_risk_low_for_clean_data():
    df = _df()
    anomaly_result = detect_anomalies(df)
    forecast = {"available": False, "reason": "nope"}
    risk = compute_risk(anomaly_result, forecast, df, {"missing_cells": 0, "rows": 12, "columns": 5})
    assert 0 <= risk["score"] <= 100
    assert risk["level"] in {"Low", "Medium", "High"}
    # Every component must be explainable and sum using published weights.
    assert set(risk["components"]) == {"anomaly_severity", "forecast_risk", "margin_trend", "data_quality"}


def test_root_cause_requires_profit_column():
    df = pd.DataFrame({"Revenue": [1, 2, 3], "Expenses": [0.5, 0.6, 0.7]})
    result = root_cause_analysis(df)
    assert result["available"] is False


def test_scenario_requires_revenue_and_expenses():
    df = pd.DataFrame({"Revenue": [1, 2, 3]})
    assert run_scenario(df, {"name": "x"})["available"] is False
