"""Turso primary storage for Aarohi user data plus an optional public-search cache.

Turso stores user memory, chat history and workspace files when configured.
The search cache remains isolated from private user data.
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
    """Verify authenticated read/write access without retaining probe data."""
    if not turso_cache_configured():
        return False
    import uuid
    client = None
    try:
        client = _client()
        client.execute("SELECT 1").fetchone()
        client.execute("CREATE TABLE IF NOT EXISTS aarohi_storage_health_probe (probe_id TEXT PRIMARY KEY, checked_at INTEGER NOT NULL)")
        probe_id = uuid.uuid4().hex
        client.execute("INSERT INTO aarohi_storage_health_probe (probe_id, checked_at) VALUES (?, ?)", (probe_id, int(time.time())))
        client.execute("DELETE FROM aarohi_storage_health_probe WHERE probe_id = ?", (probe_id,))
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


class TursoResultAdapter:
    """Expose a small DB-API cursor surface over libsql ResultSet variants."""

    def __init__(self, result):
        self._result = result

    @property
    def rowcount(self) -> int:
        # libsql ResultSet versions expose rows_affected; DB-API cursors use
        # rowcount. Normalize both so workspace DELETE can detect missing files.
        value = getattr(self._result, "rowcount", None)
        if value is None:
            value = getattr(self._result, "rows_affected", 0)
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    def fetchone(self):
        fetch = getattr(self._result, "fetchone", None)
        if callable(fetch):
            return fetch()
        rows = getattr(self._result, "rows", None) or []
        return rows[0] if rows else None

    def fetchall(self):
        fetch = getattr(self._result, "fetchall", None)
        if callable(fetch):
            return fetch()
        return list(getattr(self._result, "rows", None) or [])


class TursoPrimaryConnection:
    """DB-API adapter for the SQL subset shared by Aarohi storage code."""

    def __init__(self):
        self.connection = _client()

    @staticmethod
    def _sqlite_sql(sql: str) -> str:
        import re
        sql = sql.replace("JSONB", "TEXT").replace("TIMESTAMPTZ", "TEXT")
        sql = re.sub(r"::jsonb\b", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"NOW\(\)", "CURRENT_TIMESTAMP", sql, flags=re.IGNORECASE)
        sql = re.sub(r"octet_length\(content\)", "length(CAST(content AS BLOB))", sql, flags=re.IGNORECASE)
        return sql.replace("%s", "?")

    def execute(self, sql: str, params=()):
        result = self.connection.execute(self._sqlite_sql(sql), tuple(params or ()))
        return TursoResultAdapter(result)

    def commit(self):
        return self.connection.commit()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            if exc_type is None:
                self.connection.commit()
        finally:
            self.connection.close()
        return False


def connect_turso_primary() -> TursoPrimaryConnection:
    """Open the canonical Turso database for user data."""
    if not turso_cache_configured():
        raise RuntimeError("Turso primary storage is not configured.")
    return TursoPrimaryConnection()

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
