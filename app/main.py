"""
app/main.py - the web server (FastAPI). It is the "front desk":
the chat widget in the browser sends a message here, we call rag -> llm -> leads, and reply.

Run it with:  uvicorn app.main:app --reload --port 8000
"""
import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import leads, llm, rag
from .config import GEMINI_API_KEY, GEMINI_MODEL, STATIC_DIR, load_config

app = FastAPI(title="Altruvis Master Demo Chatbot")

# CORS: the widget will run on OTHER websites (the prospect's site, for the overlay demo).
# Browsers block that by default, so we allow any origin. This is OK for a local demo only.
# Before any real client deployment, restrict allow_origins to the client's domain.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])


# ---------- Input shapes (pydantic checks the data automatically) ----------
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)   # cap length: protects your API budget


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
    page_url: str = Field(default="", max_length=300)


# ---------- Very simple rate limit: max 20 messages per minute per visitor ----------
_hits: dict[str, deque] = defaultdict(deque)


def _rate_limited(ip: str, limit: int = 20, window: int = 60) -> bool:
    now = time.time()
    q = _hits[ip]
    while q and now - q[0] > window:    # forget old requests
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


# ---------- Routes ----------
@app.get("/", include_in_schema=False)
def home():
    """The bare address (http://127.0.0.1:8000/) has no page of its own, so send visitors to the demo page.
    Without this route the browser showed {"detail":"Not Found"} (a normal 404)."""
    return RedirectResponse(url="/demo")


@app.get("/health")
def health():
    """Quick check that the server is alive and which mode it runs in."""
    return {"status": "ok", "mode": "gemini" if GEMINI_API_KEY else "mock", "model": GEMINI_MODEL}


@app.get("/api/config")
def public_config():
    """Only the SAFE, public settings the widget needs. Never return secrets here."""
    cfg = load_config()
    return {k: cfg[k] for k in ("business_name", "bot_name", "brand_color", "welcome_message", "privacy_note")}


# NOTE: these are normal "def" (not "async def") on purpose. The Gemini call blocks while it
# waits; FastAPI runs normal "def" routes in a thread pool so one slow chat doesn't freeze others.
@app.post("/api/chat")
def chat(req: ChatRequest, request: Request):
    ip = request.client.host if request.client else "unknown"
    if _rate_limited(ip):
        raise HTTPException(status_code=429, detail="Too many messages. Please wait a minute.")
    if req.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="Last message must be from the user.")

    cfg = load_config()

    # Search using the last 2 user messages, so a follow-up like "how much is it?" still
    # carries the topic from the previous question.
    user_texts = [m.content for m in req.messages if m.role == "user"]
    chunks = rag.search(" ".join(user_texts[-2:]), top_k=int(cfg["top_k"]))

    result = llm.generate_reply(cfg, chunks, req.messages)

    if result.email or result.phone:
        leads.save_lead(cfg["business_name"], result.name, result.email, result.phone, req.page_url)

    # We return ONLY the reply. Lead data stays on the server.
    return {"reply": result.reply}


@app.get("/widget.js")
def widget_js():
    """Serve the widget script at a short URL (this is what the bookmarklet loads)."""
    return FileResponse(STATIC_DIR / "widget.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-store"})


@app.get("/demo")
def demo_page():
    return FileResponse(STATIC_DIR / "demo.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")