"""
app/llm.py - talks to Google Gemini. Nothing else in the project knows about Gemini.

Why isolate it? If you later switch to another AI provider, you only edit this file.
"""
from pydantic import BaseModel

from .config import GEMINI_API_KEY, GEMINI_MODEL
from .prompts import build_system_prompt


class BotReply(BaseModel):
    """The exact JSON shape we force Gemini to answer with.

    Why JSON instead of free text? We need TWO things from every turn: the words to show
    the visitor AND any lead details. A fixed shape makes the lead data reliable.
    Empty string = "not provided". (Plain strings are safer than Optional for the API schema.)
    """
    reply: str
    name: str = ""
    email: str = ""
    phone: str = ""


def _mock_reply(chunks: list[dict]) -> BotReply:
    """Used when no API key is set: lets you test the widget for free."""
    snippet = chunks[0]["text"][:280] if chunks else "No business data loaded yet."
    return BotReply(
        reply=f"[MOCK MODE - no Gemini key set] Closest info I found: {snippet}\n\n"
              "May I take your name and email so the team can follow up?"
    )


def generate_reply(cfg: dict, chunks: list[dict], messages: list) -> BotReply:
    """Send the conversation to Gemini and return a BotReply. Never raises to the caller."""
    if not GEMINI_API_KEY:
        return _mock_reply(chunks)

    # Imported here (not at the top) so MOCK MODE works even if the library has a problem.
    from google import genai
    from google.genai import types

    # Gemini wants the roles "user" and "model" (we use "assistant" in our own API).
    # It also requires the conversation to START with a user turn, so drop leading bot messages.
    history = list(messages)
    while history and history[0].role != "user":
        history.pop(0)
    contents = [
        types.Content(
            role="user" if m.role == "user" else "model",
            parts=[types.Part.from_text(text=m.content)],
        )
        for m in history
    ]

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=build_system_prompt(cfg, chunks),
                temperature=0.4,                    # low = more factual, less creative
                max_output_tokens=800,
                response_mime_type="application/json",
                response_schema=BotReply,           # forces the JSON shape above
            ),
        )
        return BotReply.model_validate_json(response.text)
    except Exception as exc:  # noqa: BLE001 - a demo must never show a crash screen
        print(f"[llm] Gemini error: {type(exc).__name__}: {exc}")
        return BotReply(reply="Sorry, I'm having trouble right now. Please try again in a moment.")