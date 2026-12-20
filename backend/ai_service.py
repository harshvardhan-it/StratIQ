"""Nemotron 3 Ultra via NVIDIA NIM (OpenAI-compatible chat completions).

Deterministic engines produce all numbers; this module only explains them.
Failures are surfaced as a generic error -- never raw provider text.
"""

from __future__ import annotations

import logging
import random
from typing import Any

import httpx

from backend.core import settings

logger = logging.getLogger("neurosync.ai")


class AIUnavailable(Exception):
    """Raised when the AI layer cannot produce a grounded answer."""


def _clip_text(value: Any, limit: int = 1800) -> str:
    text = value if isinstance(value, str) else str(value)
    return text if len(text) <= limit else text[:limit] + "...[truncated]"


def build_executive_context(analysis: dict[str, Any] | None) -> str:
    if not analysis:
        return "No analysis available."
    kpis = analysis.get("kpis", {})
    derived = kpis.get("derived", {})
    risk = analysis.get("risk", {})
    forecast = analysis.get("forecast", {})
    root_cause = analysis.get("root_cause", {})
    anomalies = analysis.get("anomalies", [])[:10]
    insights = analysis.get("insights", [])[:5]
    recs = analysis.get("recommendations", [])[:5]

    parts = [
        f"HEALTH: {analysis.get('health')}",
        f"DATASET: {analysis.get('dataset')}",
        f"VALIDATION: {analysis.get('validation', {}).get('issues', [])}",
        f"DERIVED KPIS: {_clip_text(derived, 1200)}",
        f"ALL METRICS: {_clip_text(kpis.get('metrics', {}), 1800)}",
        "INSIGHTS: " + " ".join(f"[{i.get('type')}] {i.get('finding')}" for i in insights),
        f"ANOMALIES ({analysis.get('anomaly_summary', {})}): "
        + " ".join(
            f"{a.get('metric')}@{a.get('period')}={a.get('observed')} (z={a.get('z_score')}, {a.get('severity')})"
            for a in anomalies
        ),
        f"RISK: score={risk.get('score')} level={risk.get('level')} components={risk.get('components')}",
        f"FORECAST: available={forecast.get('available')} metric={forecast.get('metric')} "
        f"next={forecast.get('forecast', [{}])[0] if forecast.get('forecast') else None} "
        f"limitations={forecast.get('limitations')}",
        f"ROOT CAUSE: target={root_cause.get('target_metric')} contributors={root_cause.get('contributors')}",
        "RECOMMENDATIONS: " + " ".join(r.get("action", "") for r in recs),
    ]
    return _clip_text("\n".join(parts), 6000)


SYSTEM_PROMPT = (
    "You are STRATIQ AI, a decision-intelligence explainer. "
    "You receive structured analysis produced by deterministic engines. "
    "Rules: (1) Use ONLY the supplied context; never invent numbers, forecasts, anomalies or decisions. "
    "(2) If the context lacks something needed, say it is not available. "
    "(3) Distinguish historical data, forecasts and hypothetical scenarios explicitly. "
    "(4) Explain as Observation -> Business meaning -> Impact -> Recommended action. "
    "(5) Never present correlation as proven causation. "
    "(6) Be concise, decision-oriented, and use markdown sparingly."
)


async def ask_nemotron(
    message: str,
    analysis: dict[str, Any] | None = None,
    conversation_history: list[dict[str, str]] | None = None,
) -> str:
    if not settings.nim_api_key:
        raise AIUnavailable("NVIDIA API key is not configured.")

    context = build_executive_context(analysis)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    # History must come before the current turn so the latest question is last.
    messages.extend(conversation_history or [])
    messages.append({
        "role": "user",
        "content": f"Executive context (ground truth):\n{context}\n\nUser question: {message}",
    })

    payload = {
        "model": settings.nim_model,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 1200,
    }

    last_error = "unknown error"
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=settings.nim_timeout_seconds) as client:
                response = await client.post(
                    f"{settings.nim_base_url.rstrip('/')}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.nim_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                if response.status_code in (429, 502, 503, 504) and attempt < 2:
                    last_error = f"provider status {response.status_code}"
                    await asyncio_sleep(1.5 * (attempt + 1))
                    continue
                if response.status_code >= 400:
                    # Do not leak provider body to the client.
                    logger.error("NIM request failed: status=%s", response.status_code)
                    raise AIUnavailable(f"provider status {response.status_code}")
                data = response.json()
                choice = (data.get("choices") or [{}])[0]
                message = choice.get("message") or {}
                content = message.get("content")
                if not isinstance(content, str):
                    content = None
                finish_reason = choice.get("finish_reason")
                if not content or not str(content).strip():
                    # Reasoning models can consume the whole budget before answering.
                    if finish_reason == "length" and payload.get("max_tokens", 0) < 3000:
                        payload["max_tokens"] = 3000
                        last_error = "empty content (max tokens)"
                        continue
                    raise AIUnavailable("empty model response")
                return str(content)
        except httpx.HTTPError as exc:
            last_error = str(exc)
            if attempt < 2:
                await asyncio_sleep(1.5 * (attempt + 1))
                continue
        except (KeyError, IndexError, TypeError):
            raise AIUnavailable("malformed provider response") from None
        except AIUnavailable:
            raise
    raise AIUnavailable(f"AI request failed after retries: {last_error}")


async def asyncio_sleep(seconds: float) -> None:
    import asyncio

    await asyncio.sleep(seconds + random.uniform(0, 0.2))
