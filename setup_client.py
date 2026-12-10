"""
setup_client.py - the "feed the robot" script. Run it once per new client:

    python setup_client.py              # reads config.json + client_data/ folder
    python setup_client.py --reset-leads  # same, and also clears old leads.csv

What it does:
  1. Reads the client's website pages (URLs in config.json) and files in client_data/ (.txt .md .pdf)
  2. Cuts all the text into small "chunks" (~800 characters)
  3. Saves the chunks to data/knowledge.json  (rag.py searches this file)

Only scrape websites you are allowed to use for the demo (the prospect's own public pages).
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from urllib.parse import urldefrag, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.config import CLIENT_DATA_DIR, DATA_DIR, KNOWLEDGE_PATH, LEADS_PATH, load_config

CHUNK_SIZE = 800        # characters per chunk: big enough for context, small enough to stay precise
SKIP_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".pdf", ".zip", ".mp4", ".css", ".js")
HEADERS = {"User-Agent": "AltruvisDemoBot/1.0 (+demo ingestion)"}


# ---------- 1. Reading sources ----------
def fetch_page(url: str):
    """Download a page, return (clean_text, soup). Returns (None, None) on failure."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as exc:
        print(f"  ! could not fetch {url}: {exc}")
        return None, None
    soup = BeautifulSoup(resp.text, "html.parser")
    # Remove parts that are noise for a chatbot: scripts, menus, footers...
    # (We take the links BEFORE removing, see crawl(); here we work on a copy.)
    copy = BeautifulSoup(resp.text, "html.parser")
    for tag in copy(["script", "style", "noscript", "svg", "nav", "footer", "header", "form"]):
        tag.decompose()
    text = copy.get_text("\n")
    return text, soup


def crawl_site(start_url: str, max_pages: int) -> list[tuple[str, str]]:
    """Visit the start page, then pages linked from it on the SAME domain (breadth-first)."""
    domain = urlparse(start_url).netloc
    queue, seen, results = [start_url], set(), []
    while queue and len(results) < max_pages:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        print(f"  reading {url}")
        text, soup = fetch_page(url)
        if text is None:
            continue
        results.append((url, text))
        for a in soup.find_all("a", href=True):
            link = urldefrag(urljoin(url, a["href"]))[0]       # absolute URL, no #fragment
            p = urlparse(link)
            if p.scheme in ("http", "https") and p.netloc == domain and not p.path.lower().endswith(SKIP_EXTENSIONS):
                queue.append(link)
    return results


def read_local_files() -> list[tuple[str, str]]:
    """Read every .txt / .md / .pdf inside client_data/."""
    results = []
    for path in sorted(CLIENT_DATA_DIR.glob("*")):
        suffix = path.suffix.lower()
        try:
            if suffix in (".txt", ".md"):
                results.append((path.name, path.read_text(encoding="utf-8", errors="ignore")))
            elif suffix == ".pdf":
                reader = PdfReader(str(path))
                results.append((path.name, "\n\n".join((page.extract_text() or "") for page in reader.pages)))
            else:
                continue
            print(f"  reading file {path.name}")
        except Exception as exc:  # noqa: BLE001
            print(f"  ! could not read {path.name}: {exc}")
    return results


# ---------- 2. Chunking ----------
def clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)          # many spaces -> one
    text = re.sub(r"\n\s*\n+", "\n\n", text)     # many blank lines -> one
    return text.strip()


def chunk_text(text: str) -> list[str]:
    """Group paragraphs until a chunk is ~CHUNK_SIZE characters.
    Why paragraphs? Cutting in the middle of a sentence would break the meaning."""
    chunks, current = [], ""
    for para in (p.strip() for p in clean(text).split("\n\n")):
        if not para:
            continue
        while len(para) > CHUNK_SIZE:            # one giant paragraph: hard-split it
            if current:
                chunks.append(current)
                current = ""
            chunks.append(para[:CHUNK_SIZE])
            para = para[CHUNK_SIZE - 100:]        # 100 chars overlap so no sentence is lost at the cut
        if current and len(current) + len(para) > CHUNK_SIZE:
            chunks.append(current)
            current = ""
        current = f"{current}\n\n{para}".strip()
    if current:
        chunks.append(current)
    return [c for c in chunks if len(c) > 30]    # drop tiny useless crumbs


# ---------- 3. Main ----------
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset-leads", action="store_true", help="delete data/leads.csv (new client = clean list)")
    args = parser.parse_args()

    cfg = load_config()
    DATA_DIR.mkdir(exist_ok=True)
    CLIENT_DATA_DIR.mkdir(exist_ok=True)

    print(f"Setting up demo for: {cfg['business_name']}")
    sources: list[tuple[str, str]] = []
    for url in cfg["website_urls"]:
        print(f"Crawling {url}")
        sources += crawl_site(url, int(cfg["max_pages"]))
    print("Reading client_data/ folder")
    sources += read_local_files()

    chunks = []
    for source, text in sources:
        for piece in chunk_text(text):
            chunks.append({"id": len(chunks), "source": source, "text": piece})

    if not chunks:
        print("\nERROR: no text found. Add website_urls in config.json or put .txt/.pdf files in client_data/.")
        return 1

    with open(KNOWLEDGE_PATH, "w", encoding="utf-8") as f:
        json.dump({"business_name": cfg["business_name"],
                   "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "chunks": chunks}, f, ensure_ascii=False, indent=2)

    if args.reset_leads and LEADS_PATH.exists():
        LEADS_PATH.unlink()
        print("Old leads.csv deleted.")

    print(f"\nDone: {len(chunks)} chunks from {len(sources)} source(s) saved to {KNOWLEDGE_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())