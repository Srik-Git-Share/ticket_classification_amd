"""All tunable constants live here. Override any of them with env vars or a .env file."""
import os
from pathlib import Path

# Load a .env file from the project root if python-dotenv is installed.
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = os.environ.get("AMD_DB_PATH", str(DATA_DIR / "tickets.db"))

# ---- vLLM / Qwen (matches the snippet you served) ----
VLLM_BASE_URL = os.environ.get("VLLM_BASE_URL", "http://localhost:8000/v1")
VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen2-7B-Instruct")
VLLM_API_KEY = os.environ.get("VLLM_API_KEY", "dummy")  # vLLM ignores unless --api-key set
# Classification wants determinism, so default lower than the 0.7 demo value.
LLM_TEMPERATURE = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "30"))

# ---- Where the API lives (feeder + dashboard call it) ----
API_BASE = os.environ.get("API_BASE", "http://localhost:8080")

# ---- Fallback defaults if the settings table is empty ----
DEFAULT_CONFIDENCE_THRESHOLD = 0.6
DEFAULT_AMBIGUITY_MARGIN = 0.15
DEFAULT_SLA_TABLE = {
    "P1": {"respond": 15, "resolve": 240},
    "P2": {"respond": 60, "resolve": 480},
    "P3": {"respond": 240, "resolve": 1440},
    "P4": {"respond": 480, "resolve": 4320},
}
DEFAULT_PRIORITY_BANDS = {"P1": 120, "P2": 80, "P3": 40, "P4": 0}