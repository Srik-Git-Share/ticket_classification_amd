"""LLM access. Connects to Qwen served by vLLM (OpenAI-compatible endpoint).

The classify prompt is built dynamically from the DB taxonomy, so a new
product line added by the admin is understood on the very next ticket with
no code change. Output is parsed robustly (tolerates code fences / stray prose).
"""
import json
import re

from langchain_openai import ChatOpenAI

from config import settings
from app.schemas import ClassificationOut, AnalysisOut


def get_llm(temperature=None):
    return ChatOpenAI(
        model=settings.VLLM_MODEL,
        base_url=settings.VLLM_BASE_URL,
        api_key=settings.VLLM_API_KEY,
        temperature=settings.LLM_TEMPERATURE if temperature is None else temperature,
        timeout=settings.LLM_TIMEOUT,
    )


def _extract_json(text: str) -> dict:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*", "", text).strip()
        if text.endswith("```"):
            text = text[:-3].strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)


def _chat_json(system: str, user: str) -> dict:
    llm = get_llm()
    resp = llm.invoke([("system", system), ("user", user)])
    return _extract_json(resp.content)


# def classify_text(raw_text, product_lines, issue_types) -> ClassificationOut:
#     pl_lines = "\n".join(f"- {p['name']}: {p.get('description','')}" for p in product_lines)
#     it_lines = "\n".join(f"- {i['name']}: {i.get('description','')}" for i in issue_types)
#     system = (
#         "You are an expert support-ticket classifier for AMD. "
#         "Pick the single best product_line and issue_type from the provided lists, "
#         "matching the ticket against the names AND their descriptions. "
#         "Copy the chosen name EXACTLY as it appears in the list (same spelling and case). "
#         'Use "UNKNOWN" only if nothing genuinely fits. '
#         "Respond with ONLY a JSON object - no prose, no code fences."
#     )
#     user = (
#         f"PRODUCT LINES (choose one of these exact names):\n{pl_lines}\n\n"
#         f"ISSUE TYPES (choose one of these exact names):\n{it_lines}\n\n"
#         "Keyword hints: ROCm / HIP / hipcc / amdgpu-install -> ROCm; "
#         "Ryzen / AM5 / X3D / AGESA -> Ryzen; EPYC / server / Turin -> EPYC; "
#         "MI300 / MI325 / MI355 / MI430 / Instinct -> Instinct; "
#         "RX / Radeon card -> Radeon; Adrenalin / display driver -> Adrenalin; "
#         "Threadripper / workstation -> Threadripper.\n\n"
#         f"TICKET:\n{raw_text}\n\n"
#         "Return JSON with keys: product_line, issue_type, confidence (0-1), "
#         "alt_product_line (second-best product line name or null), alt_confidence (0-1)."
#     )
#     return ClassificationOut(**_chat_json(system, user))

def classify_text(raw_text, product_lines, issue_types, teams) -> ClassificationOut:
    pl_lines = "\n".join(f"- {p['name']}: {p.get('description','')}" for p in product_lines)
    it_lines = "\n".join(f"- {i['name']}: {i.get('description','')}" for i in issue_types)
    tm_lines = "\n".join(f"- {t['name']}: {t.get('description','')}" for t in teams)   # NEW
    system = (
        "You are a support ticket classifier and router for AMD. Classify the ticket into "
        "exactly one product_line and one issue_type from the lists, AND choose the single best "
        "team to handle it from the TEAMS list. If no product line fits, use \"UNKNOWN\". "
        "You must copy team/product/issue names EXACTLY as written. "
        "Respond with ONLY a JSON object and no other text."
    )
    user = (
        f"PRODUCT LINES:\n{pl_lines}\n\n"
        f"ISSUE TYPES:\n{it_lines}\n\n"
        f"TEAMS:\n{tm_lines}\n\n"                                                       # NEW
        f"TICKET:\n{raw_text}\n\n"
        "Return JSON with keys: product_line, issue_type, confidence (0-1), "
        "alt_product_line (second-best product line or null), alt_confidence (0-1), "
        "assigned_team (exact team name from TEAMS), routing_reason (one short sentence)."  # NEW
    )
    return ClassificationOut(**_chat_json(system, user))


def analyze_text(raw_text) -> AnalysisOut:
    system = "You analyze AMD support tickets. Respond with ONLY a JSON object and no other text."
    user = (
        f"TICKET:\n{raw_text}\n\n"
        "Return JSON with keys: "
        "severity (one of system_down, degraded, question), "
        "sentiment (one of angry, neutral, positive), "
        "summary (one short sentence)."
    )
    return AnalysisOut(**_chat_json(system, user))


def ping() -> bool:
    try:
        get_llm().invoke("ok")
        return True
    except Exception:
        return False