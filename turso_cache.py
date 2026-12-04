"""Optional Turso cache for public search results.

Neon/PostgreSQL remains the only canonical store for user memory, chats and files.
This module stores no user profile or private conversation history. If Turso is
missing or unavailable, reads/writes fail open and live search continues.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any

CACHE_SCHEMA = """
CREATE TABLE IF NOT EXISTS aarohi_search_cache (
    cache_key TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    payload TEXT NOT NULL,
    expires_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
)
"""
MAX_CACHE_BYTES = 128_000
MAX_CACHE_ROWS = 500


def turso_cache_configured() -> bool:
    url = os.getenv("TURSO_DATABASE_URL", "").strip()
    token = os.getenv("TURSO_AUTH_TOKEN", "").strip()
    return bool(url.startswith(("libsql://", "https://")) and token)


def _cache_key(query: str) -> str:
    normalized = " ".join(str(query or "").lower().split())
    return hashlib.sha256(("aarohi-search-v1:" + normalized).encode("utf-8")).hexdigest()


def _client():
    if not turso_cache_configured():
        return None
    import libsql
    return libsql.connect(
        database=os.environ["TURSO_DATABASE_URL"].strip(),
        auth_token=os.environ["TURSO_AUTH_TOKEN"].strip(),
    )


def check_turso_connection() -> bool:
    """Perform a real authenticated round-trip without exposing credentials."""
    if not turso_cache_configured():
        return False
    client = None
    try:
        client = _client()
        client.execute("SELECT 1").fetchone()
        return True
    except Exception:
        return False
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def get_cached_search(query: str) -> list[dict[str, Any]] | None:
    if not turso_cache_configured():
        return None
    now = int(time.time())
    client = None
    try:
        client = _client()
        client.execute(CACHE_SCHEMA)
        result = client.execute(
            "SELECT payload, expires_at FROM aarohi_search_cache WHERE cache_key = ?",
            (_cache_key(query),),
        )
        row = result.fetchone()
        if not row:
            return None
        payload, expires_at = row[0], int(row[1])
        if expires_at <= now:
            client.execute(
                "DELETE FROM aarohi_search_cache WHERE cache_key = ?",
                (_cache_key(query),),
            )
            client.commit()
            return None
        data = json.loads(payload)
        return data if isinstance(data, list) else None
    except Exception:
        return None
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def set_cached_search(query: str, results: list[dict[str, Any]]) -> bool:
    if not turso_cache_configured() or not results:
        return False
    client = None
    try:
        payload = json.dumps(results, ensure_ascii=False, separators=(",", ":"))
        if len(payload.encode("utf-8")) > MAX_CACHE_BYTES:
            return False
        now = int(time.time())
        ttl = 300 if any(word in str(query).lower() for word in (
            "news", "latest", "today", "current", "recent", "aaj", "taaza", "khabar"
        )) else 1800
        client = _client()
        client.execute(CACHE_SCHEMA)
        client.execute(
            """INSERT INTO aarohi_search_cache
               (cache_key, query, payload, expires_at, updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(cache_key) DO UPDATE SET
                 query = excluded.query,
                 payload = excluded.payload,
                 expires_at = excluded.expires_at,
                 updated_at = excluded.updated_at""",
            (_cache_key(query), str(query)[:400], payload, now + ttl, now),
        )
        client.execute(
            "DELETE FROM aarohi_search_cache WHERE expires_at <= ?",
            (now,),
        )
        client.execute(
            """DELETE FROM aarohi_search_cache
               WHERE cache_key IN (
                 SELECT cache_key FROM aarohi_search_cache
                 ORDER BY updated_at DESC LIMIT -1 OFFSET ?
               )""",
            (MAX_CACHE_ROWS,),
        )
        client.commit()
        return True
    except Exception:
        return False
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
