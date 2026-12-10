"""
app/leads.py - validates and saves captured leads into data/leads.csv.

Rule from the Altruvis context: only save contact details the visitor volunteered,
and keep only what is needed (no full chat transcript is stored).
"""
import csv
import re
import threading
from datetime import datetime, timezone

import requests

from .config import LEADS_PATH, LEAD_WEBHOOK_URL

FIELDS = ["timestamp_utc", "business_name", "name", "email", "phone", "page_url"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Two requests could write at the same moment; a lock makes them take turns (no scrambled rows).
_lock = threading.Lock()


def _safe_cell(value: str) -> str:
    """Stop 'CSV injection': a cell starting with = + - @ can run as a formula in Excel."""
    value = value.strip()[:200]
    if re.fullmatch(r"\+?[\d\s\-()]+", value):   # a real phone number like +880 1712-345678 is safe
        return value
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def save_lead(business_name: str, name: str, email: str, phone: str, page_url: str = "") -> bool:
    """Save a lead. Returns True only if a NEW lead was written."""
    name, email, phone = name.strip(), email.strip(), phone.strip()

    # Validate: we need at least one real way to contact the person.
    email_ok = bool(EMAIL_RE.match(email))
    phone_ok = len(re.sub(r"\D", "", phone)) >= 7
    if not (email_ok or phone_ok):
        return False
    if not email_ok:
        email = ""
    if not phone_ok:
        phone = ""

    with _lock:
        LEADS_PATH.parent.mkdir(parents=True, exist_ok=True)
        is_new_file = not LEADS_PATH.exists()

        # Dedup: the AI may repeat the same details every turn; save each person once.
        if not is_new_file:
            with open(LEADS_PATH, "r", encoding="utf-8", newline="") as f:
                for row in csv.DictReader(f):
                    if (email and row["email"].lower() == email.lower()) or (phone and row["phone"] == phone):
                        return False

        row = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "business_name": _safe_cell(business_name),
            "name": _safe_cell(name),
            "email": _safe_cell(email),
            "phone": _safe_cell(phone),
            "page_url": _safe_cell(page_url),
        }
        with open(LEADS_PATH, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            if is_new_file:
                writer.writeheader()
            writer.writerow(row)

    print(f"[lead] NEW LEAD saved: {row['name']} | {row['email']} | {row['phone']}")

    # Optional webhook (Zapier/Make/etc.). Failure here must never break the chat.
    if LEAD_WEBHOOK_URL:
        try:
            requests.post(LEAD_WEBHOOK_URL, json=row, timeout=5)
        except requests.RequestException as exc:
            print(f"[lead] webhook failed: {exc}")
    return True