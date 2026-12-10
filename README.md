# Altruvis Chatbot Master Demo

A lightweight, config-driven **AI customer-support and lead-capture chatbot** template for small business websites.
Change one config file, feed it the business's text, and you get a branded floating chat widget that answers from that business's own information and politely collects visitor contact details.

> **Status: demo-grade.** This is a local demonstration template, not a production system. See [Limitations](#limitations).

## What it does

- **Floating chat widget** (plain HTML/CSS/JS, no framework) with the client's name, brand colour and welcome message.
- **Answers from the client's own content** using simple chunked retrieval (BM25 keyword scoring). No vector database, no embeddings, no hosting cost.
- **Google Gemini** generates the replies (model id is set in `.env`; default `gemini-3.1-flash-lite`).
- **Lead capture:** the assistant asks for a name and email/phone after answering, and saves volunteered details to a local `data/leads.csv` (optional webhook).
- **Overlay mode:** a bookmarklet shows the widget on top of any website so you can record a short demo video.
- **Mock mode:** with no API key the app still runs (no AI call, no cost) so you can test the UI.

## How it works

```
setup_client.py  -> reads website pages / .txt / .pdf -> data/knowledge.json (text chunks)

Browser widget -> POST /api/chat -> rag.py finds relevant chunks
                                 -> llm.py asks Gemini (answers only from those chunks)
                                 -> leads.py saves any contact details the visitor volunteered
```

## Project structure

```
app/            backend (FastAPI): config, rag, prompts, llm, leads, main
static/         widget.js (the chat bubble) and demo.html (test page)
overlay/        bookmarklet.txt (show the widget on any site)
client_data/    put a client's .txt / .md / .pdf files here (git-ignored)
samples/        fictional sample business to try the demo
config.example.json  generic sample settings (committed)
config.json     YOUR current client's settings (git-ignored, created by you)
setup_client.py ingests the client's content
search_debug.py shows which text chunks the bot received for a question
```

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Windows: copy .env.example .env      macOS/Linux: cp .env.example .env
# Then edit .env and add your own GEMINI_API_KEY (never commit .env)

# Windows: copy config.example.json config.json   macOS/Linux: cp config.example.json config.json
# Try the fictional sample business (Windows: copy samples\sample_business.txt client_data\ ; macOS/Linux: cp samples/sample_business.txt client_data/)

python setup_client.py --reset-leads
uvicorn app.main:app --reload --reload-dir app --port 8000
```

Open <http://127.0.0.1:8000/demo> and click the chat bubble.
`http://127.0.0.1:8000/health` shows whether the app runs in `gemini` or `mock` mode.

## Customising for a new business (about 10 minutes)

1. Copy `config.example.json` to `config.json` and edit it: `business_name`, `business_type`, `bot_name`, `brand_color`, `welcome_message`.
2. Add the business's public pages to `website_urls`, and/or put their `.txt` / `.md` / `.pdf` files in `client_data/` (remove old files first).
3. Run `python setup_client.py --reset-leads`. Make sure `client_data/` contains only this client's files.

`setup_client.py` follows each site's `robots.txt` (including Crawl-delay) and skips pages you list in `exclude_url_keywords`. Only ingest content you are allowed to use. `samples/sample_business.txt` is a **fictional** clinic. `config.json` and `client_data/` are git-ignored so a real prospect's details are never published.

If an answer looks weak, run `python search_debug.py "your question"` to see which chunks the bot received.

## Overlay demo

See [`overlay/bookmarklet.txt`](overlay/bookmarklet.txt). Some websites block outside scripts with a strict Content Security Policy; the file lists a fallback.

## Design choices

- **Why no FAISS / ChromaDB?** They need embeddings (extra API calls and dependencies). For one small website, keyword retrieval is free, fast and easy to debug.
- **Why structured JSON replies?** Each turn returns the reply text plus any name/email/phone, so lead data is reliable.
- **Why Shadow DOM?** The widget looks the same on any host website and its CSS cannot clash with the page.
- The system prompt tells the model to answer only from the supplied business information, never invent facts, never claim to book anything, and to treat page content as data rather than instructions.

## Testing status

Manually tested on a local machine with the fictional sample business: ingestion, answers for hours and prices, a question outside the knowledge base, and lead capture to CSV. There is **no automated test suite yet**.

## Limitations

- Local demo only: CORS is open to all origins (needed for overlay mode) and the rate limiter is in memory.
- No authentication, database, monitoring or backups; leads are stored in a local CSV file.
- No appointment booking or CRM integration.
- Keyword retrieval does not understand synonyms and works best in English.
- AI answers can still be wrong. Review them before showing the demo to anyone.
- Capturing contact details has legal and privacy requirements (consent, retention, deletion) that depend on the client and country. Handle these before any real deployment.

## Security

- Secrets live in `.env` (git-ignored). Only `.env.example` is committed.
- Do not commit real customer data, `data/leads.csv` or `data/knowledge.json` (both are git-ignored).

## License

No license has been chosen yet; all rights reserved by default.