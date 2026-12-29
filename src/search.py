"""Phase 2: search chunks by meaning (embeddings) and by exact words."""
import json
import math
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

MODEL = "gemini-embedding-001"
INDEX = Path("index.json")


def embed(texts: list[str], task: str) -> list[list[float]]:
    load_dotenv()
    client = genai.Client()
    vectors = []
    for i in range(0, len(texts), 50):
        response = client.models.embed_content(
            model=MODEL, contents=texts[i:i + 50],
            config=types.EmbedContentConfig(task_type=task))
        vectors += [e.values for e in response.embeddings]
    return vectors


def text_of(c: dict) -> str:
    return f"{c['file']} {c['name']}\n{c['code']}"


def words(text: str) -> set[str]:
    """analyze_frame and FrameRequest both yield the word 'frame'."""
    parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", text)
    return {p.lower() for p in parts}


def cosine(a, b) -> float:
    norm = math.hypot(*a) * math.hypot(*b)
    return sum(x * y for x, y in zip(a, b)) / norm if norm else 0.0


def build_index() -> None:
    chunks = json.loads(Path("chunks.json").read_text(encoding="utf-8"))
    # Very long chunks are cut to stay within the embedding input limit
    vectors = embed([text_of(c)[:6000] for c in chunks], "RETRIEVAL_DOCUMENT")
    for chunk, vector in zip(chunks, vectors):
        chunk["vector"] = vector
    INDEX.write_text(json.dumps(chunks), encoding="utf-8")
    print(f"Indexed {len(chunks)} chunks")


def search(question: str, top: int = 3) -> list[dict]:
    chunks = json.loads(INDEX.read_text(encoding="utf-8"))
    query = embed([question], "CODE_RETRIEVAL_QUERY")[0]
    asked = words(question)
    meaning = [cosine(query, c["vector"]) for c in chunks]
    keyword = [len(asked & words(text_of(c))) for c in chunks]

    # Reciprocal rank fusion: combine the two rankings
    scores = [0.0] * len(chunks)
    for values in (meaning, keyword):
        order = sorted(range(len(chunks)), key=lambda i: -values[i])
        for rank, i in enumerate(order):
            if values[i] > 0:
                scores[i] += 1 / (60 + rank)
    best = sorted(range(len(chunks)), key=lambda i: -scores[i])[:top]
    return [chunks[i] for i in best]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit('Usage: python -m src.search index | "your question"')
    if sys.argv[1] == "index":
        build_index()
    else:
        for c in search(" ".join(sys.argv[1:])):
            print(f"{c['file']}:{c['start']}-{c['end']}  {c['name']}")