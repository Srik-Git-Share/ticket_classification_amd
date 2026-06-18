"""AMD Ticket Router - admin console (Streamlit) - Neon Edge theme.

Sidebar navigation; clicking a ticket opens a full detail page.
Reads SQLite directly for display; writes go through the API.
Run:  streamlit run dashboard.py
"""
import html as _html
import datetime
import requests
import streamlit as st

from config import settings
from app import store

try:
    from streamlit_autorefresh import st_autorefresh
except Exception:
    st_autorefresh = None

API = settings.API_BASE
PRI_ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}
PRIORITY_FG = {"P1": "#FF7A93", "P2": "#F4C969", "P3": "#85D6FF", "P4": "#9AB0AA"}
PRIORITY_BG = {"P1": "rgba(255,92,122,.16)", "P2": "rgba(244,183,64,.16)",
               "P3": "rgba(77,200,255,.16)", "P4": "rgba(154,176,170,.14)"}
PAGES = ["Dashboard", "Submit ticket", "Review queue", "Taxonomy", "Settings"]

st.set_page_config(page_title="AMD Ticket Router", page_icon="*", layout="wide")
st.session_state.setdefault("page", "Dashboard")
st.session_state.setdefault("sel", None)
st.session_state.setdefault("flt_pri", "All")
st.session_state.setdefault("flt_q", "")

st.markdown("""
<style>
:root {--bg:#0A0E0D;--card:#121816;--border:#1E2A26;--txt:#E6F2EE;--txt2:#7d9b92;--amd:#00F5C8;}
#MainMenu, footer {visibility:hidden;}
.stDeployButton, [data-testid="stToolbar"] {display:none;}
header[data-testid="stHeader"] {background:transparent; height:0;}
.stApp {background:var(--bg);}
.block-container {padding-top:1.2rem; padding-bottom:2rem; max-width:1500px;}
html, body, [class*="css"] {font-family:-apple-system,Segoe UI,Roboto,sans-serif; color:var(--txt);}

/* sidebar */
[data-testid="stSidebar"] {background:#0E1412; border-right:1px solid var(--border);}
[data-testid="stSidebar"] .block-container {padding-top:1.5rem;}
.brand {font-size:19px; font-weight:800; letter-spacing:-.3px; margin-bottom:2px; color:var(--txt);}
.brand .amd {color:var(--amd); text-shadow:0 0 12px rgba(0,245,200,.55);}
.brandsub {font-size:11px; color:var(--txt2); text-transform:uppercase; letter-spacing:1.5px; margin-bottom:18px;}
[data-testid="stSidebar"] .stButton>button {justify-content:flex-start; text-align:left; font-size:14px;
  border:none; background:transparent; color:var(--txt); padding:8px 12px; border-radius:8px; font-weight:500; width:100%;}
[data-testid="stSidebar"] .stButton>button:hover {background:rgba(255,255,255,.04); color:var(--txt);}
[data-testid="stSidebar"] .stButton>button[kind="primary"] {background:rgba(0,245,200,.14); color:var(--amd);}
.sidestat {display:flex; justify-content:space-between; font-size:12px; padding:5px 12px; color:var(--txt2);}
.sidestat b {color:var(--txt); font-weight:700;}

/* page header */
.pagehead {font-size:22px; font-weight:700; letter-spacing:-.3px; margin:0; color:var(--txt);}
.live {font-size:12px; color:var(--txt2); display:flex; align-items:center; gap:6px;}
.dot {width:8px;height:8px;border-radius:50%;background:var(--amd);display:inline-block;
  box-shadow:0 0 10px rgba(0,245,200,.7); animation:pulse 2s infinite;}
.dot.paused {background:#C9A227; box-shadow:none; animation:none;}
@keyframes pulse {0%{box-shadow:0 0 0 0 rgba(0,245,200,.5);}70%{box-shadow:0 0 0 7px rgba(0,245,200,0);}100%{box-shadow:0 0 0 0 rgba(0,245,200,0);}}

/* metrics */
.metrics {display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin:14px 0 18px;}
.metric {background:var(--card); border:1px solid var(--border); border-radius:14px; padding:15px 18px; position:relative; overflow:hidden;}
.metric::before {content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background:var(--ac,#2a3a35);}
.metric .mlabel {font-size:11px; color:var(--txt2); text-transform:uppercase; letter-spacing:.5px;}
.metric .mval {font-size:30px; font-weight:700; margin-top:4px; line-height:1; color:var(--txt);}

/* lanes + cards */
.lane-head {font-size:13px; font-weight:700; margin:2px 0 10px; display:flex; align-items:center; gap:8px; color:var(--txt);}
.badge {background:#1d2a26; color:var(--txt2); border-radius:20px; padding:1px 9px; font-size:11px; font-weight:700;}
.tcard {background:var(--card); border:1px solid var(--border); border-radius:11px 11px 0 0;
  border-bottom:none; padding:11px 13px 8px;}
.tsubj {font-size:13.5px; color:var(--txt); line-height:1.4; margin-bottom:9px; font-weight:500;}
.trow {display:flex; gap:6px; flex-wrap:wrap; align-items:center;}
.tmeta {font-size:11px; color:var(--txt2); margin-top:7px;}
.pill {font-size:11px; font-weight:700; padding:2px 9px; border-radius:8px; display:inline-block;}
.ttier {font-size:11px; color:var(--txt2); margin-left:auto; text-transform:capitalize;}
.proc {opacity:.5; border-style:dashed; border-radius:11px; border-bottom:1px dashed var(--border);}

/* open-ticket button stitched under card */
[data-testid="column"] .stButton>button {border-radius:0 0 11px 11px; border:1px solid var(--border);
  border-top:none; width:100%; font-size:11.5px; color:var(--txt2); background:var(--card); padding:5px;}
[data-testid="column"] .stButton>button:hover {background:#16201c; color:var(--amd);}

/* detail page */
.dhead {font-size:21px; font-weight:700; letter-spacing:-.3px; margin:6px 0 2px; color:var(--txt);}
.dpills {display:flex; gap:6px; flex-wrap:wrap; margin:8px 0 14px;}
.slabar {height:8px; border-radius:6px; background:#16201c; overflow:hidden; margin:4px 0 2px;}
.slabar > div {height:100%;}
.dcard {background:var(--card); border:1px solid var(--border); border-radius:14px; padding:18px 20px;}
.kvgrid {display:grid; grid-template-columns:1fr 1fr; gap:13px 18px;}
.kvl {font-size:11px; color:var(--txt2); text-transform:uppercase; letter-spacing:.3px;}
.kvv {font-size:14px; color:var(--txt); margin-top:2px; word-break:break-word;}
.box {margin-bottom:14px;} .box:last-child{margin-bottom:0;}
.box b {color:var(--txt2); font-size:11px; text-transform:uppercase; letter-spacing:.3px;}
.box .body {font-size:13.5px; line-height:1.55; margin-top:5px; color:var(--txt);}

/* misc */
.section {font-size:16px; font-weight:700; margin:4px 0 12px; color:var(--txt);}
.review {background:var(--card); border:1px solid var(--border); border-left:4px solid #F4B740;
  border-radius:12px; padding:14px 16px; margin-bottom:12px;}
.review .rsubj {font-size:14px; font-weight:600; color:var(--txt);}
.review .rmeta {font-size:12px; color:var(--txt2); margin-top:3px;}
.stButton>button[kind="primary"] {background:var(--amd); border:none; color:#04130F; font-weight:700;
  box-shadow:0 0 14px rgba(0,245,200,.4);}
.stButton>button[kind="primary"]:hover {background:#33F7D4; color:#04130F;}
</style>
""", unsafe_allow_html=True)


# ---------------- helpers ----------------
def _utcnow():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _parse(s):
    d = datetime.datetime.fromisoformat(s)
    return d.replace(tzinfo=None) if d.tzinfo else d


def minutes_left(deadline_iso):
    try:
        return (_parse(deadline_iso) - _utcnow()).total_seconds() / 60.0
    except Exception:
        return None


def sla_label(deadline_iso):
    m = minutes_left(deadline_iso)
    if m is None:
        return "no SLA", "#9AB0AA", "rgba(154,176,170,.12)"
    if m < 0:
        return "breached", "#FF7A93", "rgba(255,92,122,.16)"
    txt = f"{int(m // 60)}h {int(m % 60)}m" if m >= 60 else f"{int(m)}m"
    if m < 60:
        return txt, "#F4C969", "rgba(244,183,64,.16)"
    return txt, "#3DF5CE", "rgba(0,245,200,.14)"


def sla_progress(created, resolve):
    try:
        c, r, now = _parse(created), _parse(resolve), _utcnow()
        total = (r - c).total_seconds()
        used = (now - c).total_seconds()
        return max(0.0, min(100.0, used / total * 100)) if total > 0 else 100.0
    except Exception:
        return None


def pill(text, fg, bg):
    return f'<span class="pill" style="background:{bg};color:{fg}">{_html.escape(str(text))}</span>'


def card_html(tk, processing=False):
    pr = tk.get("priority") or "-"
    fg, bg = PRIORITY_FG.get(pr, "#9AB0AA"), PRIORITY_BG.get(pr, "rgba(154,176,170,.14)")
    subj = _html.escape(tk.get("subject") or "")
    tier = _html.escape(tk.get("customer_tier") or "")
    if processing:
        return (f'<div class="tcard proc"><div class="tsubj">{subj}</div><div class="trow">'
                f'{pill("classifying...", "#9AB0AA", "rgba(154,176,170,.14)")}'
                f'<span class="ttier">{tier}</span></div></div>')
    sla_txt, slafg, slabg = sla_label(tk.get("sla_resolve_deadline"))
    issue = _html.escape(tk.get("issue_type") or "")
    return (f'<div class="tcard" style="border-left:4px solid {fg}"><div class="tsubj">{subj}</div>'
            f'<div class="trow">{pill(pr, fg, bg)}'
            f'<span class="pill" style="background:{slabg};color:{slafg}">&#9201; {sla_txt}</span>'
            f'<span class="ttier">{tier}</span></div><div class="tmeta">{issue}</div></div>')


def sort_tickets(items):
    return sorted(items, key=lambda t: (PRI_ORDER.get(t.get("priority"), 9),
                                        minutes_left(t.get("sla_resolve_deadline")) or 1e9))


def kv(label, value):
    v = _html.escape(str(value)) if value not in (None, "") else "-"
    return f'<div><div class="kvl">{label}</div><div class="kvv">{v}</div></div>'


# ---------------- ticket detail page ----------------
def render_detail(tid):
    tk = store.get_ticket(tid)
    if not tk:
        st.session_state.sel = None
        st.rerun()
        return
    if st.button("\u2190  Back to board", key="back"):
        st.session_state.sel = None
        st.rerun()
    pr = tk.get("priority") or "-"
    fg, bg = PRIORITY_FG.get(pr, "#9AB0AA"), PRIORITY_BG.get(pr, "rgba(154,176,170,.14)")
    sla_txt, slafg, slabg = sla_label(tk.get("sla_resolve_deadline"))
    pills = (pill(pr, fg, bg)
             + f'<span class="pill" style="background:{slabg};color:{slafg}">&#9201; SLA {sla_txt}</span>'
             + pill(tk.get("status") or "-", "#85D6FF", "rgba(77,200,255,.16)")
             + (pill("escalated", "#FF7A93", "rgba(255,92,122,.16)") if tk.get("escalated") else ""))
    pct = sla_progress(tk.get("created_at"), tk.get("sla_resolve_deadline"))
    barcol = "#00E0B8" if (pct or 0) < 70 else "#F4B740" if (pct or 0) < 100 else "#FF5C7A"
    bar = (f'<div class="slabar"><div style="width:{pct:.0f}%;background:{barcol}"></div></div>'
           if pct is not None else "")
    st.markdown(f'<div class="dhead">{_html.escape(tk.get("subject") or "")}</div>'
                f'<div class="dpills">{pills}</div>{bar}', unsafe_allow_html=True)

    left, right = st.columns([1, 1])
    with left:
        grid = "".join([
            kv("Product line", tk.get("product_line")), kv("Issue type", tk.get("issue_type")),
            kv("Confidence", tk.get("classification_confidence")), kv("Severity", tk.get("severity")),
            kv("Sentiment", tk.get("sentiment")), kv("Customer tier", tk.get("customer_tier")),
            kv("Assigned team", tk.get("assigned_team")), kv("Channel", tk.get("channel")),
        ])
        st.markdown(f'<div class="dcard"><div class="kvgrid">{grid}</div></div>', unsafe_allow_html=True)
    with right:
        boxes = ""
        if tk.get("priority_reason"):
            boxes += f'<div class="box"><b>Why this priority</b><div class="body">{_html.escape(tk["priority_reason"])}</div></div>'
        if tk.get("review_reason"):
            boxes += f'<div class="box"><b>Review reason</b><div class="body">{_html.escape(tk["review_reason"])}</div></div>'
        if tk.get("summary"):
            boxes += f'<div class="box"><b>Summary</b><div class="body">{_html.escape(tk["summary"])}</div></div>'
        if tk.get("body"):
            boxes += f'<div class="box"><b>Original message</b><div class="body">{_html.escape(tk["body"])}</div></div>'
        st.markdown(f'<div class="dcard">{boxes or "No additional detail."}</div>', unsafe_allow_html=True)


# ---------------- pages ----------------
def page_dashboard():
    s = store.stats()
    st.markdown('<div class="metrics">'
                + f'<div class="metric" style="--ac:#00F5C8"><div class="mlabel">Total</div><div class="mval">{s["total"]}</div></div>'
                + f'<div class="metric" style="--ac:#FF5C7A"><div class="mlabel">P1 open</div><div class="mval" style="color:#FF7A93">{s["by_priority"].get("P1",0)}</div></div>'
                + f'<div class="metric" style="--ac:#F4B740"><div class="mlabel">SLA breaching</div><div class="mval" style="color:#F4C969">{s["breaching"]}</div></div>'
                + f'<div class="metric" style="--ac:#7d9b92"><div class="mlabel">Awaiting review</div><div class="mval">{s["awaiting_review"]}</div></div>'
                + '</div>', unsafe_allow_html=True)

    f1, f2 = st.columns([1, 3])
    opts = ["All", "P1", "P2", "P3", "P4"]
    st.session_state.flt_pri = f1.selectbox("Priority", opts, index=opts.index(st.session_state.flt_pri))
    st.session_state.flt_q = f2.text_input("Search subject", st.session_state.flt_q)

    all_tickets = store.list_tickets()
    q, fp = st.session_state.flt_q.lower().strip(), st.session_state.flt_pri

    incoming = [t for t in all_tickets if t["status"] == "processing"]
    if incoming:
        st.markdown(f'<div class="lane-head">Incoming &middot; classifying<span class="badge">{len(incoming)}</span></div>',
                    unsafe_allow_html=True)
        st.markdown("".join(card_html(t, processing=True) for t in incoming[:12]), unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)

    teams = [t["name"] for t in store.list_teams(active_only=True)]
    lanes = {t: [] for t in teams}
    for tk in all_tickets:
        if tk["status"] in ("processing", "needs_review"):
            continue
        if fp != "All" and tk.get("priority") != fp:
            continue
        if q and q not in (tk.get("subject") or "").lower():
            continue
        lanes.setdefault(tk.get("assigned_team") or "Triage", []).append(tk)
    active_lanes = {k: v for k, v in lanes.items() if v}

    if not active_lanes:
        st.info("No routed tickets match. Start the feeder, submit a ticket, or clear filters.")
        return
    names = list(active_lanes.keys())
    for i in range(0, len(names), 4):
        cols = st.columns(4)
        for col, lane in zip(cols, names[i:i + 4]):
            items = sort_tickets(active_lanes[lane])
            with col:
                st.markdown(f'<div class="lane-head">{_html.escape(lane)}<span class="badge">{len(items)}</span></div>',
                            unsafe_allow_html=True)
                for t in items[:12]:
                    st.markdown(card_html(t), unsafe_allow_html=True)
                    if st.button("Open ticket  \u203a", key=f"o{t['id']}"):
                        st.session_state.sel = t["id"]
                        st.rerun()


def page_submit():
    st.markdown('<div class="section">Submit a ticket</div>', unsafe_allow_html=True)
    st.caption("Goes through the same API and pipeline as the live stream.")
    with st.form("submit_ticket"):
        subj = st.text_input("Subject")
        body = st.text_area("Body", height=150)
        c1, c2 = st.columns(2)
        tier = c1.selectbox("Customer tier", ["consumer", "enterprise", "datacenter"])
        chan = c2.selectbox("Channel", ["web", "email", "phone"])
        if st.form_submit_button("Submit ticket", type="primary") and subj:
            try:
                r = requests.post(f"{API}/tickets", json={"subject": subj, "body": body,
                                  "customer_tier": tier, "channel": chan}, timeout=5)
                st.success(f"Submitted (id {r.json().get('id','?')}). Open the Dashboard to watch it route.")
            except Exception as e:
                st.error(f"Could not reach API at {API}: {e}")


def page_review():
    pending = store.list_tickets(status="needs_review")
    st.markdown(f'<div class="section">Human-in-the-loop &middot; {len(pending)} pending</div>', unsafe_allow_html=True)
    pls = [p["name"] for p in store.list_product_lines(active_only=True)]
    its = [i["name"] for i in store.list_issue_types(active_only=True)]
    tms = [t["name"] for t in store.list_teams(active_only=True)]
    if not pending:
        st.success("Nothing waiting for review.")
    for tk in pending:
        st.markdown(f'<div class="review"><div class="rsubj">{_html.escape(tk["subject"] or "")}</div>'
                    f'<div class="rmeta">best guess: {tk.get("product_line")} / {tk.get("issue_type")} '
                    f'&middot; confidence {tk.get("classification_confidence")} '
                    f'&middot; reason: {tk.get("review_reason")}</div></div>', unsafe_allow_html=True)
        r1, r2, r3, r4, r5 = st.columns([2, 2, 1.2, 2, 1.4])
        pl = r1.selectbox("Product line", pls, key=f"pl{tk['id']}")
        it = r2.selectbox("Issue type", its, key=f"it{tk['id']}")
        pr = r3.selectbox("Priority", ["P1", "P2", "P3", "P4"], key=f"pr{tk['id']}")
        tm = r4.selectbox("Team", tms, key=f"tm{tk['id']}")
        r5.markdown("<br>", unsafe_allow_html=True)
        if r5.button("Approve", key=f"ap{tk['id']}", type="primary"):
            try:
                requests.patch(f"{API}/tickets/{tk['id']}/review",
                               json={"product_line": pl, "issue_type": it,
                                     "priority": pr, "assigned_team": tm}, timeout=5)
                st.rerun()
            except Exception as e:
                st.error(f"API error: {e}")


def page_taxonomy():
    teams = store.list_teams()
    tname_to_id = {t["name"]: t["id"] for t in teams}
    st.markdown('<div class="section">Product lines</div>', unsafe_allow_html=True)
    with st.form("add_pl"):
        a, b, c = st.columns([1, 2, 1])
        name = a.text_input("name")
        desc = b.text_input("description (what the LLM should know)")
        team = c.selectbox("default team", list(tname_to_id.keys()))
        if st.form_submit_button("Add product line", type="primary") and name:
            requests.post(f"{API}/admin/product-lines",
                          json={"name": name, "description": desc,
                                "default_team_id": tname_to_id[team]}, timeout=5)
            st.rerun()
    st.dataframe([{"name": p["name"], "active": bool(p["active"])} for p in store.list_product_lines()],
                 width="stretch", hide_index=True)
    col_it, col_tm = st.columns(2)
    with col_it:
        st.markdown('<div class="section">Issue types</div>', unsafe_allow_html=True)
        with st.form("add_it"):
            inm = st.text_input("name", key="itn")
            idc = st.text_input("description", key="itd")
            if st.form_submit_button("Add issue type") and inm:
                requests.post(f"{API}/admin/issue-types", json={"name": inm, "description": idc}, timeout=5)
                st.rerun()
        st.dataframe([{"name": i["name"]} for i in store.list_issue_types()],
                     width="stretch", hide_index=True)
    with col_tm:
        st.markdown('<div class="section">Teams</div>', unsafe_allow_html=True)
        with st.form("add_tm"):
            tnm = st.text_input("name", key="tmn")
            tdc = st.text_input("description", key="tmd")
            if st.form_submit_button("Add team") and tnm:
                requests.post(f"{API}/admin/teams", json={"name": tnm, "description": tdc}, timeout=5)
                st.rerun()
        st.dataframe([{"name": t["name"]} for t in store.list_teams()],
                     width="stretch", hide_index=True)


def page_settings():
    cfg = store.get_settings_dict()
    st.markdown('<div class="section">Classification thresholds</div>', unsafe_allow_html=True)
    st.caption("These drive what lands in the review queue.")
    ct = st.slider("Confidence threshold", 0.0, 1.0, float(cfg["confidence_threshold"]), 0.05)
    am = st.slider("Ambiguity margin", 0.0, 0.5, float(cfg["ambiguity_margin"]), 0.05)
    if st.button("Save settings", type="primary"):
        store.set_setting("confidence_threshold", str(ct))
        store.set_setting("ambiguity_margin", str(am))
        st.success("Saved.")
    st.json(cfg)


# ---------------- sidebar nav ----------------
with st.sidebar:
    st.markdown('<div class="brand"><span class="amd">AMD</span> Support</div>'
                '<div class="brandsub">Routing Console</div>', unsafe_allow_html=True)
    for p in PAGES:
        if st.button(p, key=f"nav{p}", type="primary" if st.session_state.page == p else "secondary"):
            st.session_state.page = p
            st.session_state.sel = None
            st.rerun()
    st.divider()
    s = store.stats()
    st.markdown(f'<div class="sidestat"><span>P1 open</span><b style="color:#FF7A93">{s["by_priority"].get("P1",0)}</b></div>'
                f'<div class="sidestat"><span>Review queue</span><b>{s["awaiting_review"]}</b></div>'
                f'<div class="sidestat"><span>Total</span><b>{s["total"]}</b></div>', unsafe_allow_html=True)

page = st.session_state.page
sel = st.session_state.sel
on_board = (page == "Dashboard" and not sel)

title = "Ticket detail" if sel else page
dot = '<span class="dot"></span> auto-refresh 2s' if on_board else '<span class="dot paused"></span> paused'
st.markdown(f'<div style="display:flex;align-items:center;justify-content:space-between;'
            f'border-bottom:2px solid var(--amd);padding-bottom:10px;margin-bottom:6px;">'
            f'<div class="pagehead">{title}</div><div class="live">{dot}</div></div>',
            unsafe_allow_html=True)

if st_autorefresh and on_board:
    st_autorefresh(interval=2000, key="refresh")

if page == "Dashboard":
    render_detail(sel) if sel else page_dashboard()
elif page == "Submit ticket":
    page_submit()
elif page == "Review queue":
    page_review()
elif page == "Taxonomy":
    page_taxonomy()
elif page == "Settings":
    page_settings()