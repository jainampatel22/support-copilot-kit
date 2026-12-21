"""Who writes the answer, and how much a public demo may spend on it.

The model only writes the wording of an answer from passages that search and the
guard already picked. Embeddings stay local (hashing, or the small static model)
unless OPENAI_API_KEY is set, because OpenRouter does not serve embeddings for
most models.

Providers, through one OpenAI-compatible Chat Completions call:
  openrouter  OPENROUTER_API_KEY is set. Model from OPENROUTER_MODEL
              (default openai/gpt-4o-mini). Sends HTTP-Referer and X-Title.
  openai      OPENAI_API_KEY is set (and no OpenRouter key). OPENAI_BASE_URL
              can point at any compatible endpoint.
  demo        no key, or COPILOT_MODE=demo. The extractive composer answers.

The public demo pays for every call, so live calls pass a cost guard first: a
per-visitor rate limit, a per-instance daily cap, a max_tokens cap and a short
timeout. When the guard says no, or the call fails, the extractive composer
answers and the result is labelled "demo fallback" with the reason.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.request
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from . import config

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"
DEFAULT_SITE_URL = "https://github.com/jainampatel22/support-copilot-kit"

# Who asked. Set per request by the API so the rate limit is per visitor.
CLIENT_IP: ContextVar[str] = ContextVar("client_ip", default="local")


@dataclass(frozen=True)
class Provider:
    name: str  # openrouter | openai
    base_url: str
    api_key: str = field(repr=False)
    model: str
    headers: dict[str, str] = field(default_factory=dict)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except ValueError:
        return default


def live_provider() -> Provider | None:
    """The provider that writes answers, or None in demo mode. OpenRouter wins when both keys are set."""
    mode = config.mode()
    if mode == "openrouter":
        site = os.getenv("SITE_URL", "").strip() or DEFAULT_SITE_URL
        return Provider("openrouter", OPENROUTER_BASE_URL, config.openrouter_key() or "",
                        os.getenv("OPENROUTER_MODEL", "").strip() or DEFAULT_OPENROUTER_MODEL,
                        {"HTTP-Referer": site, "X-Title": "support-copilot-kit"})
    if mode == "openai":
        return Provider("openai", config.openai_base_url(), config.openai_key() or "", config.openai_chat_model())
    return None


def llm_mode() -> str:
    """'demo', or 'live: <model>'."""
    p = live_provider()
    return f"live: {p.model}" if p else "demo"


def info() -> dict:
    p = live_provider()
    return {"mode": "live" if p else "demo", "provider": p.name if p else None, "model": p.model if p else None,
            "label": llm_mode()}


def max_tokens() -> int:
    return _env_int("LIVE_MAX_TOKENS", 300)


def timeout() -> float:
    """LIVE_TIMEOUT_S, else the older OPENAI_TIMEOUT_S, else 8 seconds."""
    return _env_float("LIVE_TIMEOUT_S", config.openai_timeout())


class LiveUnavailable(Exception):
    """The cost guard said no. Not a provider failure: the caller falls back without pausing the provider."""


class CallBudget:
    """Per-visitor sliding window plus a per-instance daily cap. In memory, so on a
    serverless host each instance has its own counters; the provider key's own credit
    limit is the hard stop."""

    def __init__(self, per_ip: int = 10, window_s: float = 600, daily: int = 300,
                 clock: Callable[[], float] = time.time) -> None:
        self.per_ip, self.window_s, self.daily, self.clock = per_ip, window_s, daily, clock
        self._calls: dict[str, list[float]] = {}
        self._day = ""
        self._today = 0
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls) -> "CallBudget":
        return cls(per_ip=_env_int("LIVE_RATE_LIMIT", 10), window_s=_env_float("LIVE_RATE_WINDOW_S", 600),
                   daily=_env_int("LIVE_DAILY_CAP", 300))

    def take(self, ip: str) -> None:
        now = self.clock()
        day = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
        with self._lock:
            if day != self._day:
                self._day, self._today = day, 0
            if self._today >= self.daily:
                raise LiveUnavailable(f"daily cap of {self.daily} model calls reached on this instance")
            recent = [t for t in self._calls.get(ip, []) if now - t < self.window_s]
            if len(recent) >= self.per_ip:
                self._calls[ip] = recent
                raise LiveUnavailable(f"rate limit: {self.per_ip} model calls per "
                                      f"{int(self.window_s // 60)} min per visitor")
            recent.append(now)
            self._calls[ip] = recent
            self._today += 1

    def reset(self) -> None:
        with self._lock:
            self._calls.clear()
            self._day, self._today = "", 0


BUDGET = CallBudget.from_env()


def chat(provider: Provider, system: str, user: str) -> str:
    """One Chat Completions call, after the cost guard. Raises LiveUnavailable when the guard says no,
    and whatever urllib raises when the provider fails."""
    BUDGET.take(CLIENT_IP.get())
    body = json.dumps({
        "model": provider.model,
        "temperature": 0,
        "max_tokens": max_tokens(),
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(
        f"{provider.base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {provider.api_key}", "Content-Type": "application/json",
                 **provider.headers},
    )
    with urllib.request.urlopen(req, timeout=timeout()) as resp:  # noqa: S310 (configured provider URL)
        data = json.loads(resp.read())
    return (data["choices"][0]["message"]["content"] or "").strip()
