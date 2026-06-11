"""SQLite persistence layer. Source of truth for taxonomy + tickets.

Opens a short-lived WAL connection per call so the FastAPI process and the
Streamlit process can read/write the same file concurrently.
"""
import sqlite3
import json
import datetime
from contextlib import contextmanager

from config import settings


def _now() -> str:
    return datetime.datetime.utcnow().isoformat()


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


DDL = """
CREATE TABLE IF NOT EXISTS teams(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  description TEXT DEFAULT '',
  active INTEGER DEFAULT 1,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS product_lines(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  description TEXT DEFAULT '',
  default_team_id INTEGER REFERENCES teams(id),
  active INTEGER DEFAULT 1,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS issue_types(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  description TEXT DEFAULT '',
  active INTEGER DEFAULT 1,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS routing_overrides(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_line_id INTEGER REFERENCES product_lines(id),
  issue_type_id INTEGER REFERENCES issue_types(id),
  team_id INTEGER NOT NULL REFERENCES teams(id),
  priority_order INTEGER DEFAULT 100,
  active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS tickets(
  id TEXT PRIMARY KEY,
  subject TEXT, body TEXT, raw_text TEXT,
  customer_tier TEXT, channel TEXT, created_at TEXT,
  product_line TEXT, issue_type TEXT,
  classification_confidence REAL, alt_candidates TEXT,
  severity TEXT, sentiment TEXT, summary TEXT,
  priority TEXT, priority_score REAL, priority_reason TEXT,
  sla_response_deadline TEXT, sla_resolve_deadline TEXT,
  assigned_team TEXT, escalated INTEGER DEFAULT 0,
  needs_review INTEGER DEFAULT 0, review_reason TEXT,
  llm_reasoning TEXT, status TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS settings(
  key TEXT PRIMARY KEY, value TEXT
);
"""


def init_db():
    with get_conn() as c:
        c.executescript(DDL)


# ---------------- taxonomy reads ----------------
def list_teams(active_only=False):
    q = "SELECT * FROM teams" + (" WHERE active=1" if active_only else "") + " ORDER BY name"
    with get_conn() as c:
        return [dict(r) for r in c.execute(q)]


def list_product_lines(active_only=False):
    q = "SELECT * FROM product_lines" + (" WHERE active=1" if active_only else "") + " ORDER BY name"
    with get_conn() as c:
        return [dict(r) for r in c.execute(q)]


def list_issue_types(active_only=False):
    q = "SELECT * FROM issue_types" + (" WHERE active=1" if active_only else "") + " ORDER BY name"
    with get_conn() as c:
        return [dict(r) for r in c.execute(q)]


def list_routes():
    with get_conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM routing_overrides ORDER BY priority_order")]


# ---------------- taxonomy writes ----------------
def add_team(name, description=""):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO teams(name,description,created_at) VALUES(?,?,?)",
            (name, description, _now()))
        return cur.lastrowid


def add_product_line(name, description, default_team_id):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO product_lines(name,description,default_team_id,created_at) VALUES(?,?,?,?)",
            (name, description, default_team_id, _now()))
        return cur.lastrowid


def add_issue_type(name, description=""):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO issue_types(name,description,created_at) VALUES(?,?,?)",
            (name, description, _now()))
        return cur.lastrowid


def add_route(product_line_id, issue_type_id, team_id, priority_order=100):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO routing_overrides(product_line_id,issue_type_id,team_id,priority_order) "
            "VALUES(?,?,?,?)", (product_line_id, issue_type_id, team_id, priority_order))
        return cur.lastrowid


_ALLOWED = {"teams", "product_lines", "issue_types", "routing_overrides"}


def set_active(entity, row_id, active):
    if entity not in _ALLOWED:
        raise ValueError("bad entity")
    with get_conn() as c:
        c.execute(f"UPDATE {entity} SET active=? WHERE id=?", (1 if active else 0, row_id))


# ---------------- routing ----------------
def resolve_team(product_line, issue_type):
    """Deterministic routing: first matching active override (by priority_order),
    else the product line's default team, else 'Triage'."""
    with get_conn() as c:
        pl = c.execute("SELECT id, default_team_id FROM product_lines WHERE name=?",
                       (product_line,)).fetchone()
        it = c.execute("SELECT id FROM issue_types WHERE name=?", (issue_type,)).fetchone()
        pl_id = pl["id"] if pl else None
        it_id = it["id"] if it else None
        for r in c.execute("SELECT * FROM routing_overrides WHERE active=1 ORDER BY priority_order ASC"):
            if r["product_line_id"] is None and r["issue_type_id"] is None:
                continue  # never allow a blanket catch-all
            if (r["product_line_id"] is None or r["product_line_id"] == pl_id) and \
               (r["issue_type_id"] is None or r["issue_type_id"] == it_id):
                t = c.execute("SELECT name FROM teams WHERE id=?", (r["team_id"],)).fetchone()
                if t:
                    return t["name"]
        if pl and pl["default_team_id"]:
            t = c.execute("SELECT name FROM teams WHERE id=?", (pl["default_team_id"],)).fetchone()
            if t:
                return t["name"]
    return "Triage"


# ---------------- tickets ----------------
def insert_stub(t: dict):
    with get_conn() as c:
        c.execute(
            "INSERT INTO tickets(id,subject,body,raw_text,customer_tier,channel,created_at,status,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (t["id"], t.get("subject", ""), t.get("body", ""),
             (t.get("subject", "") + "\n" + t.get("body", "")).strip(),
             t.get("customer_tier", "consumer"), t.get("channel", "web"),
             t.get("created_at", _now()), "processing", _now()))


def update_final(ticket_id, fields: dict):
    fields = dict(fields)
    fields["updated_at"] = _now()
    cols, vals = [], []
    for k, v in fields.items():
        cols.append(f"{k}=?")
        vals.append(int(v) if isinstance(v, bool) else v)
    vals.append(ticket_id)
    with get_conn() as c:
        c.execute(f"UPDATE tickets SET {', '.join(cols)} WHERE id=?", vals)


def get_ticket(ticket_id):
    with get_conn() as c:
        r = c.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        return dict(r) if r else None


def list_tickets(status=None, team=None, priority=None, limit=300):
    q = "SELECT * FROM tickets WHERE 1=1"
    args = []
    if status:
        q += " AND status=?"; args.append(status)
    if team:
        q += " AND assigned_team=?"; args.append(team)
    if priority:
        q += " AND priority=?"; args.append(priority)
    q += " ORDER BY created_at DESC LIMIT ?"; args.append(limit)
    with get_conn() as c:
        return [dict(r) for r in c.execute(q, args)]


def patch_review(ticket_id, fields: dict):
    upd = {}
    for k in ("product_line", "issue_type", "priority", "assigned_team"):
        if fields.get(k):
            upd[k] = fields[k]
    upd["needs_review"] = 0
    upd["status"] = "resolved" if fields.get("resolve") else "routed"
    update_final(ticket_id, upd)
    return get_ticket(ticket_id)


def stats():
    now = _now()
    with get_conn() as c:
        total = c.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        by_priority = {r["priority"]: r["n"] for r in c.execute(
            "SELECT priority, COUNT(*) n FROM tickets WHERE priority IS NOT NULL GROUP BY priority")}
        by_status = {r["status"]: r["n"] for r in c.execute(
            "SELECT status, COUNT(*) n FROM tickets GROUP BY status")}
        breaching = c.execute(
            "SELECT COUNT(*) FROM tickets WHERE status NOT IN ('resolved') "
            "AND sla_resolve_deadline IS NOT NULL AND sla_resolve_deadline < ?", (now,)).fetchone()[0]
        awaiting = c.execute(
            "SELECT COUNT(*) FROM tickets WHERE status='needs_review'").fetchone()[0]
    return {"total": total, "by_priority": by_priority, "by_status": by_status,
            "breaching": breaching, "awaiting_review": awaiting}


# ---------------- settings ----------------
def get_settings_dict():
    with get_conn() as c:
        rows = {r["key"]: r["value"] for r in c.execute("SELECT key,value FROM settings")}

    def fnum(k, d):
        try:
            return float(rows[k])
        except Exception:
            return d

    def fjson(k, d):
        try:
            return json.loads(rows[k])
        except Exception:
            return d

    return {
        "confidence_threshold": fnum("confidence_threshold", settings.DEFAULT_CONFIDENCE_THRESHOLD),
        "ambiguity_margin": fnum("ambiguity_margin", settings.DEFAULT_AMBIGUITY_MARGIN),
        "sla_table": fjson("sla_table", settings.DEFAULT_SLA_TABLE),
        "priority_bands": fjson("priority_bands", settings.DEFAULT_PRIORITY_BANDS),
    }


def set_setting(key, value):
    if not isinstance(value, str):
        value = json.dumps(value)
    with get_conn() as c:
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) "
                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))