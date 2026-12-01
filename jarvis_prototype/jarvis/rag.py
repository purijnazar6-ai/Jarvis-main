"""Small per-user local knowledge store with lexical retrieval."""
from __future__ import annotations

import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path

from . import config

MAX_CHUNKS = 100
MAX_DOCUMENT_CHARS = 12_000
CHUNK_CHARS = 900
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _path(user_id: str) -> Path:
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", user_id)[:80] or "local"
    return config.DATA_DIR / "knowledge" / f"{safe_id}.json"


def _load(user_id: str) -> list[dict[str, str]]:
    try:
        value = json.loads(_path(user_id).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(value, list):
        return []
    return [
        {"title": item["title"][:120], "text": item["text"][:CHUNK_CHARS]}
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("title"), str)
        and isinstance(item.get("text"), str)
    ][-MAX_CHUNKS:]


def add_text(user_id: str, title: str, text: str) -> int:
    """Split and store user-provided text locally; return chunks written."""
    title = " ".join(title.split())[:120]
    text = text.strip()[:MAX_DOCUMENT_CHARS]
    if not title or not text:
        return 0

    chunks: list[str] = []
    remaining = text
    while remaining:
        if len(remaining) <= CHUNK_CHARS:
            chunks.append(remaining)
            break
        split_at = remaining.rfind(" ", 0, CHUNK_CHARS + 1)
        split_at = split_at if split_at >= CHUNK_CHARS // 2 else CHUNK_CHARS
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[max(split_at - 100, 1):].strip()

    records = _load(user_id)
    records.extend({"title": title, "text": chunk} for chunk in chunks if chunk)
    records = records[-MAX_CHUNKS:]
    path = _path(user_id)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(path.parent, 0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".knowledge-", dir=path.parent, text=True)
    try:
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(json.dumps(records, ensure_ascii=False, indent=2) + "\n")
        os.replace(temporary_name, path)
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return len(chunks)


def titles(user_id: str) -> list[str]:
    return list(dict.fromkeys(item["title"] for item in _load(user_id)))


def search(user_id: str, query: str, *, limit: int = 3) -> list[dict[str, str]]:
    """Rank matching chunks by inverse-document-frequency weighted term overlap."""
    terms = [term.casefold() for term in _TOKEN_RE.findall(query)]
    if not terms:
        return []
    documents = _load(user_id)
    if not documents:
        return []
    query_terms = set(terms)
    doc_tokens = [Counter(token.casefold() for token in _TOKEN_RE.findall(doc["text"])) for doc in documents]
    frequencies = Counter(token for counts in doc_tokens for token in counts)
    scored: list[tuple[float, dict[str, str]]] = []
    for doc, counts in zip(documents, doc_tokens):
        score = sum(
            (1 + (len(documents) / (1 + frequencies[term]))) * counts[term]
            for term in query_terms
        )
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda result: result[0], reverse=True)
    return [dict(doc) for _, doc in scored[:max(1, min(limit, 5))]]


def clear(user_id: str) -> None:
    _path(user_id).unlink(missing_ok=True)
