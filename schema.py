from typing import Literal

from pydantic import BaseModel, Field


# Records extracted from the documentation files (extract.py)

class Decision(BaseModel):
    date: str = Field(description="Entry date, YYYY-MM-DD")
    topic: str = Field(description="Short topic from the entry heading")
    decision: str = Field(description="What was decided")
    reason: str | None = Field(default=None, description="Why it was decided, if written")


class Rule(BaseModel):
    date: str = Field(description="Entry date, YYYY-MM-DD")
    topic: str = Field(description="Short topic from the entry heading")
    rule: str = Field(description="The rule itself")


class ProjectWarning(BaseModel):
    date: str = Field(description="Entry date, YYYY-MM-DD")
    topic: str = Field(description="Short topic from the entry heading")
    severity: Literal["low", "medium", "high"] | None = Field(default=None, description="Severity from the heading; null if none is written")
    description: str = Field(description="What the risk or problem is")
    resolved: bool = Field(description="True if the entry says it was resolved, for example with strikethrough")


class DecisionList(BaseModel):
    decisions: list[Decision]


class RuleList(BaseModel):
    rules: list[Rule]


class WarningList(BaseModel):
    warnings: list[ProjectWarning]


# Structures the LLM fills from a user question (rag_workflow.py)

class RecordFilter(BaseModel):
    kind: Literal["decisions", "rules", "warnings"] = Field(description="Which records the question is about")
    tool: Literal["claude-code", "copilot"] | None = Field(default=None, description="Only if the question names a tool; otherwise null")
    severity: Literal["low", "medium", "high"] | None = Field(default=None, description="Only for warnings, if the question names a severity; otherwise null")
    resolved: bool | None = Field(default=None, description="Only for warnings: false if the question asks about open warnings, true for resolved ones; otherwise null")


class Route(BaseModel):
    route: Literal["semantic", "structured"] = Field(description="structured: the question asks for a count or a list of decisions, rules or warnings, possibly filtered by tool (Claude Code or Copilot), severity or open/resolved. semantic: any other question, such as why or how something was done, or what happened in a lesson.")
