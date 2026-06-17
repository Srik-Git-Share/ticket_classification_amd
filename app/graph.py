"""The LangGraph classification engine.

Linear pipeline: intake -> classify -> analyze -> prioritize -> assign_sla -> route
Conditional edge after route: human_hold (unknown/low-conf), escalate (P1), or persist.
All paths converge at persist, which writes the final row to SQLite.
"""
import json
import re
from typing import TypedDict, Optional, List

from langgraph.graph import StateGraph, END

from app import store, llm, logic


class CaseState(TypedDict, total=False):
    id: str
    subject: str
    body: str
    raw_text: str
    customer_tier: str
    channel: str
    created_at: str
    product_line: str
    issue_type: str
    classification_confidence: float
    alt_candidates: str
    severity: str
    sentiment: str
    summary: str
    priority: str
    priority_score: float
    priority_reason: str
    sla_response_deadline: str
    sla_resolve_deadline: str
    assigned_team: str
    escalated: int
    needs_review: int
    review_reason: str
    llm_reasoning: str
    status: str
    llm_team: str          # NEW
    routing_reason: str    # NEW


# ---------------- nodes ----------------
def n_intake(state: CaseState) -> dict:
    raw = (state.get("subject", "") + "\n" + state.get("body", "")).strip()
    return {"raw_text": raw, "status": "processing"}


def _norm(x):
    return re.sub(r"[^a-z0-9]", "", (x or "").lower())


def _match_name(cand, names):
    """Match the model's answer to a known taxonomy name, tolerating case,
    punctuation, and partial wording (e.g. 'rocm software' -> 'ROCm')."""
    if not cand:
        return None
    if cand in names:
        return cand
    table = {_norm(n): n for n in names}
    nc = _norm(cand)
    if nc in table:
        return table[nc]
    for n in names:                       # substring either direction
        nn = _norm(n)
        if nn and (nn in nc or nc in nn):
            return n
    return None


# def n_classify(state: CaseState) -> dict:
#     s = store.get_settings_dict()
#     pls = store.list_product_lines(active_only=True)
#     its = store.list_issue_types(active_only=True)
#     out = None
#     for _ in range(2):  # one retry
#         try:
#             out = llm.classify_text(state["raw_text"], pls, its)
#             break
#         except Exception as e:
#             err = str(e)
#     if out is None:
#         return {"product_line": "UNKNOWN", "issue_type": "general_inquiry",
#                 "classification_confidence": 0.0, "alt_candidates": json.dumps([]),
#                 "needs_review": 1, "review_reason": "llm_error",
#                 "llm_reasoning": f"classify failed: {err}"}

#     pl_names = [p["name"] for p in pls]
#     it_names = [i["name"] for i in its]
#     product_line = _match_name(out.product_line, pl_names) or "UNKNOWN"
#     issue_type = _match_name(out.issue_type, it_names) or "general_inquiry"
#     conf = float(out.confidence or 0.0)
#     alt = ([{"product_line": out.alt_product_line, "confidence": out.alt_confidence}]
#            if out.alt_product_line else [])

#     reasons, needs = [], False
#     if product_line == "UNKNOWN":
#         needs = True; reasons.append("unknown_product")
#     if conf < s["confidence_threshold"]:
#         needs = True; reasons.append("low_confidence")
#     if out.alt_product_line and (conf - float(out.alt_confidence or 0.0)) < s["ambiguity_margin"]:
#         needs = True; reasons.append("ambiguous")

#     return {"product_line": product_line, "issue_type": issue_type,
#             "classification_confidence": conf, "alt_candidates": json.dumps(alt),
#             "needs_review": 1 if needs else 0, "review_reason": ",".join(reasons)}


def n_classify(state: CaseState) -> dict:
    s = store.get_settings_dict()
    pls = store.list_product_lines(active_only=True)
    its = store.list_issue_types(active_only=True)
    tms = store.list_teams(active_only=True)          # NEW: teams for the LLM to route to
    out = None
    for _ in range(2):  # one retry
        try:
            out = llm.classify_text(state["raw_text"], pls, its, tms)   # pass teams
            break
        except Exception as e:
            err = str(e)
    if out is None:
        return {"product_line": "UNKNOWN", "issue_type": "general_inquiry",
                "classification_confidence": 0.0, "alt_candidates": json.dumps([]),
                "needs_review": 1, "review_reason": "llm_error",
                "llm_team": "", "routing_reason": "",
                "llm_reasoning": f"classify failed: {err}"}
    pl_names = [p["name"] for p in pls]
    it_names = [i["name"] for i in its]
    product_line = _match_name(out.product_line, pl_names) or "UNKNOWN"
    issue_type = _match_name(out.issue_type, it_names) or "general_inquiry"
    conf = float(out.confidence or 0.0)
    alt = ([{"product_line": out.alt_product_line, "confidence": out.alt_confidence}]
           if out.alt_product_line else [])
    reasons, needs = [], False
    if product_line == "UNKNOWN":
        needs = True; reasons.append("unknown_product")
    if conf < s["confidence_threshold"]:
        needs = True; reasons.append("low_confidence")
    if out.alt_product_line and (conf - float(out.alt_confidence or 0.0)) < s["ambiguity_margin"]:
        needs = True; reasons.append("ambiguous")
    return {"product_line": product_line, "issue_type": issue_type,
            "classification_confidence": conf, "alt_candidates": json.dumps(alt),
            "needs_review": 1 if needs else 0, "review_reason": ",".join(reasons),
            "llm_team": out.assigned_team or "",          # NEW: LLM's team pick (raw)
            "routing_reason": out.routing_reason or ""}    # NEW: why it chose that team
    


def n_analyze(state: CaseState) -> dict:
    for _ in range(2):
        try:
            out = llm.analyze_text(state["raw_text"])
            return {"severity": out.severity, "sentiment": out.sentiment, "summary": out.summary}
        except Exception:
            continue
    return {"severity": "question", "sentiment": "neutral", "summary": ""}


def n_prioritize(state: CaseState) -> dict:
    s = store.get_settings_dict()
    p, score, reason = logic.compute_priority(
        state.get("severity", "question"), state.get("customer_tier", "consumer"),
        state.get("sentiment", "neutral"), s["priority_bands"])
    return {"priority": p, "priority_score": score, "priority_reason": reason}


def n_assign_sla(state: CaseState) -> dict:
    s = store.get_settings_dict()
    resp, res = logic.assign_sla(state["priority"], state["created_at"], s["sla_table"])
    return {"sla_response_deadline": resp, "sla_resolve_deadline": res}


# def n_route(state: CaseState) -> dict:
#     team = store.resolve_team(state.get("product_line", "UNKNOWN"),
#                               state.get("issue_type", "general_inquiry"))
# return {"assigned_team": team}

def n_route(state):
    valid_teams = {t["name"] for t in store.list_teams(active_only=True)}
    llm_pick = (state.get("llm_team") or "").strip()

    # tolerant match (case/space-insensitive) so "rocm/software" still maps to "ROCm / Software"
    match = next((name for name in valid_teams
                  if name.lower().replace(" ", "") == llm_pick.lower().replace(" ", "")), None)

    if match:
        return {"assigned_team": match,
                "routing_reason": state.get("routing_reason") or "LLM routed"}
    # LLM gave nothing usable -> fall back to the deterministic rules
    team = store.resolve_team(state.get("product_line", "UNKNOWN"),
                              state.get("issue_type", "general_inquiry"))
    return {"assigned_team": team, "routing_reason": "rule fallback (LLM pick invalid)"}

    


def route_decision(state: CaseState) -> str:
    if state.get("needs_review"):
        return "human_hold"
    if state.get("priority") == "P1":
        return "escalate"
    return "persist"


def n_human_hold(state: CaseState) -> dict:
    return {"assigned_team": "PENDING_REVIEW", "status": "needs_review"}


def n_escalate(state: CaseState) -> dict:
    # Real system: fire pager / notification hook here.
    return {"escalated": 1, "status": "escalated"}


_PERSIST_KEYS = [
    "raw_text", "product_line", "issue_type", "classification_confidence",
    "alt_candidates", "severity", "sentiment", "summary", "priority",
    "priority_score", "priority_reason", "sla_response_deadline",
    "sla_resolve_deadline", "assigned_team", "escalated", "needs_review",
    "review_reason", "llm_reasoning",
]


def n_persist(state: CaseState) -> dict:
    status = state.get("status")
    if status in (None, "processing"):
        status = "routed"
    fields = {k: state.get(k) for k in _PERSIST_KEYS if state.get(k) is not None}
    fields["status"] = status
    store.update_final(state["id"], fields)
    return {"status": status}


# ---------------- build graph ----------------
def _build():
    g = StateGraph(CaseState)
    g.add_node("intake", n_intake)
    g.add_node("classify", n_classify)
    g.add_node("analyze", n_analyze)
    g.add_node("prioritize", n_prioritize)
    g.add_node("assign_sla", n_assign_sla)
    g.add_node("route", n_route)
    g.add_node("human_hold", n_human_hold)
    g.add_node("escalate", n_escalate)
    g.add_node("persist", n_persist)

    g.set_entry_point("intake")
    g.add_edge("intake", "classify")
    g.add_edge("classify", "analyze")
    g.add_edge("analyze", "prioritize")
    g.add_edge("prioritize", "assign_sla")
    g.add_edge("assign_sla", "route")
    g.add_conditional_edges("route", route_decision,
                            {"human_hold": "human_hold", "escalate": "escalate", "persist": "persist"})
    g.add_edge("human_hold", "persist")
    g.add_edge("escalate", "persist")
    g.add_edge("persist", END)
    return g.compile()


GRAPH = _build()


def run_ticket(ticket_id: str):
    """Load the stub row the API inserted, run the graph, which persists the result."""
    row = store.get_ticket(ticket_id)
    if not row:
        return
    state: CaseState = {
        "id": row["id"], "subject": row["subject"] or "", "body": row["body"] or "",
        "customer_tier": row["customer_tier"] or "consumer",
        "channel": row["channel"] or "web", "created_at": row["created_at"],
        "status": "processing",
    }
    GRAPH.invoke(state)