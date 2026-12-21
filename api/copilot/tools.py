"""Typed tools the copilot uses. Each tool has pydantic input and output
models and a risk level. Read tools run on their own. Tools marked
needs_human never complete without an agent clicking a button in the UI:
the copilot can prepare a reply or an escalation, it can never send one."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SourceType = Literal["help_centre", "release_notes", "guide", "ticket", "runbook"]


class SearchKnowledgeIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=5, ge=1, le=20)
    source_types: list[SourceType] | None = None


class SearchHit(BaseModel):
    chunk_id: str
    title: str
    section: str
    source_type: str
    bm25: float
    vector: float
    fused: float


class SearchKnowledgeOut(BaseModel):
    hits: list[SearchHit]


class CheckAnswerabilityIn(BaseModel):
    query: str
    chunk_ids: list[str]


class CheckAnswerabilityOut(BaseModel):
    answerable: bool
    coverage: float
    top_bm25: float
    confidence: float
    reasons: list[str]


class ComposeAnswerIn(BaseModel):
    query: str
    chunk_ids: list[str]


class ComposeAnswerOut(BaseModel):
    text: str
    cited_chunk_ids: list[str]
    method: Literal["extractive", "openai", "extractive-fallback"]


class CreateDraftIn(BaseModel):
    customer_message: str
    answer_text: str
    agent_name: str = "Support agent"


class CreateDraftOut(BaseModel):
    draft_id: str
    status: Literal["pending_review"]


class EscalateIn(BaseModel):
    trace_id: str
    note: str = Field(default="", max_length=2000)
    agent_name: str


class ToolSpec(BaseModel):
    name: str
    description: str
    risk: Literal["read", "needs_human"]
    input_schema: dict
    output_schema: dict | None = None


TOOLS: list[ToolSpec] = [
    ToolSpec(name="search_knowledge", description="Hybrid search over help centre, release notes, guides and resolved tickets.",
             risk="read", input_schema=SearchKnowledgeIn.model_json_schema(), output_schema=SearchKnowledgeOut.model_json_schema()),
    ToolSpec(name="check_answerability", description="Guard: decide if the evidence is strong enough to answer.",
             risk="read", input_schema=CheckAnswerabilityIn.model_json_schema(), output_schema=CheckAnswerabilityOut.model_json_schema()),
    ToolSpec(name="compose_answer", description="Write a cited answer from the evidence only.",
             risk="read", input_schema=ComposeAnswerIn.model_json_schema(), output_schema=ComposeAnswerOut.model_json_schema()),
    ToolSpec(name="create_draft_reply", description="Prepare a customer reply for an agent to review. Quotes public sources only. Never sends.",
             risk="needs_human", input_schema=CreateDraftIn.model_json_schema(), output_schema=CreateDraftOut.model_json_schema()),
    ToolSpec(name="escalate_to_tier2", description="Hand the question to tier 2 with the trace attached. Agent confirms.",
             risk="needs_human", input_schema=EscalateIn.model_json_schema()),
]
