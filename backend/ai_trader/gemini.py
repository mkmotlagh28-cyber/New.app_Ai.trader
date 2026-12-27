from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

MAX_REPLY_CHARS = 6000
ROLES = (
    ("Trend analyst", "Assess trend structure and direction using only the supplied indicators."),
    ("Momentum analyst", "Assess momentum, RSI, and MACD. Identify conflicts or weak momentum."),
    ("Risk manager", "Assess volatility and downside uncertainty. Prefer NO TRADE when risk is elevated."),
)


class GeminiUnavailable(RuntimeError):
    pass


def _configured_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise GeminiUnavailable(
            "Gemini is not configured. Set GEMINI_API_KEY on the private server."
        )
    return key


def _generate(prompt: str) -> str:
    api_key = _configured_key()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash").strip()
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(model, safe='')}:generateContent"
    )
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 512},
    }).encode("utf-8")
    request = Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "User-Agent": "Aigent/0.1",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise GeminiUnavailable(
            f"Gemini request failed with HTTP {error.code}; check API key and quota."
        ) from error
    except (TimeoutError, URLError) as error:
        raise GeminiUnavailable("Gemini could not be reached; check server connectivity.") from error

    try:
        text = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError) as error:
        raise GeminiUnavailable("Gemini returned an empty or invalid response.") from error
    if not text:
        raise GeminiUnavailable("Gemini returned an empty response.")
    return text[:MAX_REPLY_CHARS]


def chat_reply(message: str) -> str:
    prompt = (
        "You are the helpful, calm assistant in a cryptocurrency analysis app. "
        "Answer in the user's language. Explain that signals are uncertain, never promise profit, "
        "and do not claim to execute trades. Do not provide personalized financial advice. "
        "Keep the answer concise. User message:\n"
        f"{message[:4000]}"
    )
    return _generate(prompt)


def analyze_team(market_snapshot: dict) -> list[dict[str, str]]:
    snapshot = json.dumps(market_snapshot, separators=(",", ":"), allow_nan=False)

    def consult(role: tuple[str, str]) -> dict[str, str]:
        name, objective = role
        prompt = (
            "You are one specialist in a cryptocurrency market-analysis team. "
            "Never provide financial advice or guarantee outcomes. Return only valid JSON with "
            'exact keys {"stance":"LONG|SHORT|NO TRADE","reason":"brief explanation"}. '
            f"Role: {name}. Task: {objective} Market snapshot: {snapshot}"
        )
        text = _generate(prompt)
        try:
            start = text.index("{")
            end = text.rindex("}") + 1
            result = json.loads(text[start:end])
            stance = result.get("stance")
            reason = result.get("reason")
            if stance not in {"LONG", "SHORT", "NO TRADE"} or not isinstance(reason, str):
                raise ValueError("Invalid analyst response")
            return {"agent": name, "vote": stance, "reason": reason[:240]}
        except (ValueError, KeyError, TypeError):
            return {
                "agent": name,
                "vote": "NO TRADE",
                "reason": "The analyst response could not be validated.",
            }

    with ThreadPoolExecutor(max_workers=len(ROLES)) as pool:
        return list(pool.map(consult, ROLES))


def manage_consensus(analysts: list[dict[str, str]]) -> dict[str, str]:
    stances = [analyst["vote"] for analyst in analysts]
    actionable = [stance for stance in stances if stance in {"LONG", "SHORT"}]
    if len(actionable) < 2 or len(set(actionable)) != 1 or len(actionable) != len(stances):
        return {
            "agent": "AI team manager",
            "vote": "NO TRADE",
            "reason": "Specialist opinions are not unanimous; no entry is suggested.",
        }

    prompt = (
        "You are the manager of a cryptocurrency analysis team. Do not execute trades or give "
        "financial advice. Summarize the validated analyst notes below in one brief sentence. "
        "Do not change their unanimous side. Analysts: "
        + json.dumps(analysts, separators=(",", ":"))
    )
    try:
        reason = _generate(prompt)
    except GeminiUnavailable:
        reason = "Specialists agree, but manager summary is temporarily unavailable."
    return {
        "agent": "AI team manager",
        "vote": actionable[0],
        "reason": reason[:240],
    }

