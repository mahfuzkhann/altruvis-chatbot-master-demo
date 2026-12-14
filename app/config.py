"""
app/config.py - the ONE place that knows where files live and what the settings are.

Why a separate file? Every other file (main, rag, llm, leads) needs paths and settings.
If they all defined their own, one typo would break the app. One file = one source of truth.
"""
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

# __file__ is this file (app/config.py). .parent is "app/", .parent.parent is the project root.
# Using Path instead of plain strings makes the code work on Windows, Mac and Linux.
BASE_DIR = Path(__file__).resolve().parent.parent

# Read the .env file (if it exists) and put its values into the environment.
load_dotenv(BASE_DIR / ".env")

def _path_from_env(name: str, default: Path) -> Path:
    """Use an environment variable as a path (relative to the project folder) if it is set, else the default."""
    value = os.getenv(name, "").strip()
    return (BASE_DIR / value).resolve() if value else default


CONFIG_PATH = _path_from_env("CONFIG_FILE", BASE_DIR / "config.json")   # YOUR current client (git-ignored, never published)
CONFIG_EXAMPLE_PATH = BASE_DIR / "config.example.json"  # safe generic sample that IS committed to GitHub
CLIENT_DATA_DIR = _path_from_env("CLIENT_DATA_DIR", BASE_DIR / "client_data")
DATA_DIR = BASE_DIR / "data"
KNOWLEDGE_PATH = DATA_DIR / "knowledge.json"   # created by setup_client.py
LEADS_PATH = DATA_DIR / "leads.csv"            # created when the first lead is captured
STATIC_DIR = BASE_DIR / "static"
SITE_DIR = BASE_DIR / "site"                   # the public Altruvis demo website (site/index.html)

# Secrets come from the environment, never from code or config.json.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
LEAD_WEBHOOK_URL = os.getenv("LEAD_WEBHOOK_URL", "").strip()

# Public-demo protections
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()] or ["*"]
try:
    DAILY_CHAT_LIMIT = int(os.getenv("DAILY_CHAT_LIMIT", "300"))   # 0 = unlimited
except ValueError:
    DAILY_CHAT_LIMIT = 300

# Fallback values: if a key is missing in config.json the app still works.
DEFAULTS = {
    "business_name": "Our Business",
    "business_type": "local business",
    "bot_name": "Assistant",
    "brand_color": "#2563eb",
    "welcome_message": "Hi! How can I help you today?",
    "tone": "friendly and professional",
    "privacy_note": "AI assistant. Please don't share sensitive information here.",
    "website_urls": [],
    "max_pages": 5,
    "top_k": 4,
    "lead_capture": True,            # False = never ask for / save contact details (e.g. the public demo site)
    "starter_questions": [],         # suggested questions shown as buttons in the chat
    "launcher_label": "Ask a question",
    # Politeness / safety for website ingestion (setup_client.py)
    "crawl_delay_seconds": 2,        # minimum pause between page requests; robots.txt may ask for more
    "exclude_url_keywords": [],      # skip pages whose URL contains any of these words (e.g. "testimonial")
    # Extra rules for the AI that are specific to this client / niche (appended to the system prompt)
    "extra_rules": [],
}


def load_config() -> dict:
    """Read config.json fresh each time, so edits show up without restarting the server."""
    cfg = dict(DEFAULTS)
    # Use config.json if it exists; otherwise fall back to the example so a fresh clone still runs.
    path = CONFIG_PATH if CONFIG_PATH.exists() else CONFIG_EXAMPLE_PATH
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))

    # Safety: brand_color ends up inside CSS in the browser. Only allow a real hex colour
    # so a typo (or malicious value) can never inject strange CSS.
    if not re.fullmatch(r"#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}", str(cfg["brand_color"])):
        cfg["brand_color"] = DEFAULTS["brand_color"]
    return cfg