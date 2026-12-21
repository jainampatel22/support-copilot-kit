"""Remembers when an outside provider (embeddings, chat model) is failing.

After a failure the provider is not called again for RETRY_AFTER_S, so a dead or
black-holed endpoint costs one timeout per minute instead of one per question.
Health reads status() so "the provider is down" shows up as degraded, and every
failure is counted in /api/metrics and logged once with what we fell back to."""
from __future__ import annotations

import logging
import threading
import time

from .metrics import bump
from .obs import log

RETRY_AFTER_S = 60


class Breaker:
    def __init__(self, kind: str, metric: str, fallback: str):
        self.kind = kind          # "embedding provider", "chat model"
        self.metric = metric      # counter name in metrics.COUNTERS
        self.fallback = fallback  # what the service does instead, for logs and health
        self.state: dict = {}     # {"since", "last_try", "error", "provider"} while failing
        self._lock = threading.Lock()

    def skip(self) -> bool:
        """True while inside the retry pause after a failure."""
        with self._lock:
            return bool(self.state) and time.time() - self.state["last_try"] < self.state.get("pause_s", RETRY_AFTER_S)

    def failed(self, provider: str, exc: BaseException, during: str, pause_s: float | None = None) -> None:
        """pause_s: how long the provider asked us to wait (a 429's retry delay), else RETRY_AFTER_S."""
        now = time.time()
        bump(self.metric, provider)
        with self._lock:
            first = not self.state
            self.state.update({"since": self.state.get("since", now), "last_try": now,
                               "error": f"{type(exc).__name__}: {exc}"[:200], "provider": provider,
                               "pause_s": pause_s or RETRY_AFTER_S})
        log(f"{self.metric.removesuffix('_errors')}_failed", logging.ERROR if first else logging.WARNING,
            provider=provider, error=str(exc)[:200], during=during, fallback=self.fallback)

    def ok(self) -> None:
        with self._lock:
            if self.state:
                log(f"{self.metric.removesuffix('_errors')}_recovered", provider=self.state["provider"])
            self.state.clear()

    def status(self) -> str | None:
        """None while the provider works, else a one-line reason."""
        with self._lock:
            if not self.state:
                return None
            return (f"{self.kind} {self.state['provider']} failing since "
                    f"{time.strftime('%H:%M:%S', time.localtime(self.state['since']))}: {self.state['error']}")


EMBEDDING = Breaker("embedding provider", "embedding_errors", "keyword search only")
CHAT = Breaker("chat model", "chat_errors", "extractive answers")
