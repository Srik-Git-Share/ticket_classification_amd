"""Pydantic models for API request bodies and for parsing LLM output."""
from typing import Optional, List
from pydantic import BaseModel


# ---------- API input bodies ----------
class TicketIn(BaseModel):
    subject: str
    body: str = ""
    customer_tier: str = "consumer"  # datacenter | enterprise | consumer
    channel: str = "web"             # web | email | phone


class ReviewIn(BaseModel):
    product_line: Optional[str] = None
    issue_type: Optional[str] = None
    priority: Optional[str] = None
    assigned_team: Optional[str] = None
    resolve: bool = False


class ProductLineIn(BaseModel):
    name: str
    description: str = ""
    default_team_id: int


class IssueTypeIn(BaseModel):
    name: str
    description: str = ""


class TeamIn(BaseModel):
    name: str
    description: str = ""


class RouteIn(BaseModel):
    product_line_id: Optional[int] = None
    issue_type_id: Optional[int] = None
    team_id: int
    priority_order: int = 100


class ActiveIn(BaseModel):
    active: bool = True


# ---------- LLM output targets ----------
# class ClassificationOut(BaseModel):
#     product_line: str
#     issue_type: str
#     confidence: float = 0.5
#     alt_product_line: Optional[str] = None
#     alt_confidence: float = 0.0


class ClassificationOut(BaseModel):
    product_line: str
    issue_type: str
    confidence: float | None = None
    alt_product_line: str | None = None
    alt_confidence: float | None = None
    assigned_team: str | None = None      # NEW — the team the LLM chose
    routing_reason: str | None = None      # NEW — why it chose that team
    


class AnalysisOut(BaseModel):
    severity: str = "question"    # system_down | degraded | question
    sentiment: str = "neutral"    # angry | neutral | positive
    summary: str = ""