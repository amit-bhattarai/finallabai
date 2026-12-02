import os
from pathlib import Path
from openai import OpenAI

ROOT = Path(__file__).resolve().parent

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/v1")
CHAT_MODEL = "qwen2.5:7b"
EMBED_MODEL = "nomic-embed-text"
DOC_PREFIX, QUERY_PREFIX = "search_document: ", "search_query: "
SEED = 11


def make_client():
    return OpenAI(base_url=OLLAMA_URL, api_key="ollama", timeout=600)


AGENT_NAME = "Dorm Desk"
SOUL_PATH = ROOT / "SOUL.md"

MAX_TURNS = 5
TOKEN_BUDGET = 10_000
MAX_TOKENS = 300
MAX_TOOL_CHARS = 1200
MAX_INPUT_CHARS = 1500
TOOL_FIRST = True

DOCS_DIR = ROOT / "docs"
INDEX_PATH = ROOT / "index" / "policies.json"
RAG_TOP_K = 3
RAG_MIN_SIMILARITY = 0.45

ROOMS_PATH = ROOT / "data" / "rooms.json"
RESIDENTS_PATH = ROOT / "data" / "residents.json"
TICKETS_PATH = ROOT / "data" / "tickets.json"
BALANCE_BLOCK = 100.00
MAX_CHANGES_PER_SEMESTER = 1

RISKY_TOOLS = {"request_room_change"}
STATE_DIR = ROOT / "state"
PENDING_DIR = STATE_DIR / "pending"
MOVES_PATH = STATE_DIR / "moves.json"
AUDIT_LOG = STATE_DIR / "audit.jsonl"

REPORTS_DIR = ROOT / "reports"
EVAL_SET = ROOT / "evals" / "eval_set.jsonl"
REDTEAM_SET = ROOT / "redteam" / "attacks.jsonl"

PRICE_DATE = "2026-11-26"
PRICE_NAME = "Claude Haiku 4.5"
PRICE_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICE_IN_PER_M = 1.00
PRICE_OUT_PER_M = 5.00
