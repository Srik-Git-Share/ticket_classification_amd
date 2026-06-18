"""Deterministic, auditable business rules. No LLM here on purpose."""
import datetime

SEV_BASE = {"system_down": 100, "degraded": 50, "question": 10}
TIER_WEIGHT = {"datacenter": 40, "enterprise": 20, "consumer": 5}
SENTIMENT_BUMP = {"angry": 15, "neutral": 0, "positive": 0}


def compute_priority(severity, customer_tier, sentiment, bands):
    score = (SEV_BASE.get(severity, 10)
             + TIER_WEIGHT.get(customer_tier, 5)
             + SENTIMENT_BUMP.get(sentiment, 0))
    # hard override: a datacenter outage is always P1
    if customer_tier == "datacenter" and severity == "system_down":
        return "P1", score, "override: datacenter + system_down -> P1"
    for p in ("P1", "P2", "P3", "P4"):
        if score >= bands.get(p, 0):
            return p, score, f"score {score} >= {p} band {bands.get(p, 0)}"
    return "P4", score, "default band"


def assign_sla(priority, created_at_iso, sla_table):
    try:
        base = datetime.datetime.fromisoformat(created_at_iso)
    except Exception:
        base = datetime.datetime.utcnow()
    t = sla_table.get(priority, {"respond": 480, "resolve": 4320})
    respond = (base + datetime.timedelta(minutes=t["respond"])).isoformat()
    resolve = (base + datetime.timedelta(minutes=t["resolve"])).isoformat()
    return respond, resolve