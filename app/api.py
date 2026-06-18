"""FastAPI surface. POST /tickets is the only thing the stream/feeder calls;
the pipeline runs as a background task so the dashboard sees the two-phase
'processing -> classified' transition.

Run:  uvicorn app.api:app --port 8080 --reload
"""
import uuid
import datetime

from fastapi import FastAPI, BackgroundTasks, HTTPException

from app import store, seed, llm
from app.graph import run_ticket
from app.schemas import (TicketIn, ReviewIn, ProductLineIn, IssueTypeIn,
                         TeamIn, RouteIn, ActiveIn)

app = FastAPI(title="AMD ticket router")


@app.on_event("startup")
def _startup():
    store.init_db()
    seed.seed()


# ---------------- operational ----------------
@app.post("/tickets", status_code=202)
def create_ticket(t: TicketIn, bg: BackgroundTasks):
    if not t.subject.strip() and not t.body.strip():
        raise HTTPException(422, "subject or body required")
    tid = uuid.uuid4().hex[:12]
    store.insert_stub({
        "id": tid, "subject": t.subject, "body": t.body,
        "customer_tier": t.customer_tier, "channel": t.channel,
        "created_at": datetime.datetime.utcnow().isoformat(),
    })
    bg.add_task(run_ticket, tid)            # pipeline runs in background
    return {"id": tid, "status": "processing"}


@app.get("/tickets")
def list_tickets(status: str = None, team: str = None, priority: str = None, limit: int = 300):
    return store.list_tickets(status=status, team=team, priority=priority, limit=limit)


@app.get("/tickets/{tid}")
def get_ticket(tid: str):
    row = store.get_ticket(tid)
    if not row:
        raise HTTPException(404, "not found")
    return row


@app.patch("/tickets/{tid}/review")
def review_ticket(tid: str, body: ReviewIn):
    if not store.get_ticket(tid):
        raise HTTPException(404, "not found")
    return store.patch_review(tid, body.model_dump())


@app.get("/stats")
def get_stats():
    return store.stats()


@app.get("/health")
def health():
    return {"api": "ok", "llm": "ok" if llm.ping() else "down"}


# ---------------- admin / taxonomy ----------------
@app.get("/admin/taxonomy")
def taxonomy():
    return {
        "teams": store.list_teams(),
        "product_lines": store.list_product_lines(),
        "issue_types": store.list_issue_types(),
        "routes": store.list_routes(),
    }


@app.post("/admin/product-lines", status_code=201)
def add_product_line(p: ProductLineIn):
    return {"id": store.add_product_line(p.name, p.description, p.default_team_id)}


@app.post("/admin/issue-types", status_code=201)
def add_issue_type(p: IssueTypeIn):
    return {"id": store.add_issue_type(p.name, p.description)}


@app.post("/admin/teams", status_code=201)
def add_team(p: TeamIn):
    return {"id": store.add_team(p.name, p.description)}


@app.post("/admin/routes", status_code=201)
def add_route(p: RouteIn):
    return {"id": store.add_route(p.product_line_id, p.issue_type_id, p.team_id, p.priority_order)}


@app.patch("/admin/{entity}/{row_id}")
def set_active(entity: str, row_id: int, body: ActiveIn):
    try:
        store.set_active(entity, row_id, body.active)
    except ValueError:
        raise HTTPException(400, "bad entity")
    return {"ok": True}