"""Per-customer settings, loaded from config/customers/<name>.yaml.

Everything that changes from one customer to the next lives in that file:
product name, sources and their visibility, glossary, redaction patterns,
guard thresholds and where escalations go. The file is validated when the
API, CLI or eval starts, so a typo fails loudly instead of indexing nothing.

Pick the customer with COPILOT_CUSTOMER (default "ledgerly")."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

REPO_ROOT = Path(__file__).resolve().parents[2]
# On a VM the YAML can live outside the release, e.g. /etc/support-copilot/customers.
CONFIG_DIR = Path(os.getenv("COPILOT_CONFIG_DIR", REPO_ROOT / "config" / "customers"))

Visibility = Literal["public", "internal"]
SourceType = Literal["help_centre", "release_notes", "guide", "ticket", "runbook"]


class ConfigError(Exception):
    pass


class SourceConfig(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9-]+$")
    kind: Literal["markdown", "sitemap", "tickets_csv"]
    path: str
    local_root: str | None = None  # sitemap only: read pages from this folder instead of HTTP
    source_type: SourceType = "help_centre"  # markdown only; sitemap and tickets set their own
    visibility: Visibility
    url_prefix: str = "help/"


class CustomPattern(BaseModel):
    name: str = Field(pattern=r"^[a-z_]+$")
    pattern: str
    placeholder: str

    @field_validator("pattern")
    @classmethod
    def compiles(cls, v: str) -> str:
        try:
            re.compile(v)
        except re.error as exc:
            raise ValueError(f"not a valid regex: {exc}") from exc
        return v


class RedactionConfig(BaseModel):
    allow_email_domains: list[str] = []
    custom_patterns: list[CustomPattern] = []


class GuardConfig(BaseModel):
    min_coverage: float = Field(default=0.6, ge=0.0, le=1.0)
    min_top_bm25: float = Field(default=4.0, ge=0.0)


class IngestConfig(BaseModel):
    # A re-index that would delete more than this share of a source's documents is held back:
    # a half-copied export looks exactly like a mass deletion. Re-run with allow_removals to accept it.
    max_removal_share: float = Field(default=0.2, ge=0.0, le=1.0)


class EscalationConfig(BaseModel):
    target: str = Field(min_length=1)


class CustomerConfig(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9-]+$")
    product_name: str
    workspace_label: str
    glossary: str | None = None
    sources: list[SourceConfig] = Field(min_length=1)
    redaction: RedactionConfig = RedactionConfig()
    guard: GuardConfig = GuardConfig()
    ingest: IngestConfig = IngestConfig()
    escalation: EscalationConfig

    @model_validator(mode="after")
    def unique_source_names(self) -> "CustomerConfig":
        names = [s.name for s in self.sources]
        dupes = {n for n in names if names.count(n) > 1}
        if dupes:
            raise ValueError(f"source names must be unique, repeated: {sorted(dupes)}")
        return self

    def resolve(self, rel: str) -> Path:
        """Paths in the file are relative to the repo root."""
        p = Path(rel)
        return p if p.is_absolute() else REPO_ROOT / p

    def public_summary(self) -> dict:
        return {
            "name": self.name,
            "product_name": self.product_name,
            "workspace_label": self.workspace_label,
            "escalation_target": self.escalation.target,
            "guard": self.guard.model_dump(),
            "ingest": self.ingest.model_dump(),
            "redaction_patterns": ["email", "phone", "card"] + [p.name for p in self.redaction.custom_patterns],
            "sources": [{"name": s.name, "kind": s.kind, "visibility": s.visibility} for s in self.sources],
        }


def load(path: Path) -> CustomerConfig:
    if not path.exists():
        known = sorted(p.stem for p in CONFIG_DIR.glob("*.yaml"))
        raise ConfigError(f"customer config {path} not found (known: {', '.join(known) or 'none'})")
    try:
        data = yaml.safe_load(path.read_text()) or {}
        return CustomerConfig.model_validate(data)
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path.name}: not valid YAML: {exc}") from exc
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors())
        raise ConfigError(f"{path.name}: {problems}") from exc


_cache: dict[tuple[str, float], CustomerConfig] = {}


def current() -> CustomerConfig:
    """The active customer. Re-read when the file changes on disk."""
    name = os.getenv("COPILOT_CUSTOMER", "ledgerly").strip() or "ledgerly"
    path = CONFIG_DIR / f"{name}.yaml"
    key = (str(path), path.stat().st_mtime if path.exists() else 0.0)
    if key not in _cache:
        _cache[key] = load(path)
    return _cache[key]
