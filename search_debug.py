"""
search_debug.py - "What did the bot actually see?"  A debugging helper for YOU.

When the chatbot gives a weak answer, the cause is usually one of two things:
  (a) the right text was never ingested, or
  (b) the search did not pick that text for the question.
This script shows exactly which chunks the search returns, so you can tell which one it is.

Usage:
    python search_debug.py "What areas do you serve?"   # top chunks for a question
    python search_debug.py --sources                    # how many chunks came from each page/file
"""
import sys
from collections import Counter

from app import rag
from app.config import load_config


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1

    chunks = rag.load_chunks()
    if not chunks:
        print("No knowledge found. Run:  python setup_client.py")
        return 1

    if sys.argv[1] == "--sources":
        for source, n in Counter(c["source"] for c in chunks).most_common():
            print(f"{n:4d} chunks  {source}")
        print(f"\nTotal: {len(chunks)} chunks")
        return 0

    question = " ".join(sys.argv[1:])
    top_k = int(load_config()["top_k"])
    print(f"Question: {question}\nThe bot would receive these {top_k} chunks:\n")
    for i, chunk in enumerate(rag.search(question, top_k=top_k), start=1):
        print(f"--- #{i} | source: {chunk['source']} | {len(chunk['text'])} characters ---")
        print(chunk["text"][:700])
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())