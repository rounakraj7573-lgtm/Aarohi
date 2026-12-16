from __future__ import annotations

import json

import turso_cache


class FakeResult:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class FakeTursoClient:
    def __init__(self, store):
        self.store = store
        self.closed = False
        self.committed = False

    def execute(self, sql, params=()):
        normalized = " ".join(sql.split()).upper()
        if normalized.startswith("SELECT 1"):
            return FakeResult((1,))
        if normalized.startswith("CREATE TABLE"):
            return FakeResult()
        if normalized.startswith("SELECT PAYLOAD"):
            return FakeResult(self.store.get(params[0]))
        if normalized.startswith("INSERT INTO AAROHI_SEARCH_CACHE"):
            key, query, payload, expires_at, updated_at = params
            self.store[key] = (payload, expires_at, updated_at, query)
            return FakeResult()
        if normalized.startswith("DELETE FROM AAROHI_SEARCH_CACHE WHERE CACHE_KEY"):
            self.store.pop(params[0], None)
            return FakeResult()
        if normalized.startswith("DELETE FROM AAROHI_SEARCH_CACHE WHERE EXPIRES_AT"):
            for key in list(self.store):
                if self.store[key][1] <= params[0]:
                    self.store.pop(key, None)
            return FakeResult()
        if normalized.startswith("DELETE FROM AAROHI_SEARCH_CACHE"):
            # The bounded-row cleanup query is covered by the production SQL;
            # this fake keeps the test focused on cache read/write semantics.
            return FakeResult()
        raise AssertionError("Unexpected SQL in Turso cache test: " + normalized)

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def configure(monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://example.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "unit-test-token")


def test_turso_cache_round_trip_and_normalized_key(monkeypatch):
    configure(monkeypatch)
    store = {}
    monkeypatch.setattr(turso_cache, "_client", lambda: FakeTursoClient(store))
    payload = [{"title": "Example", "url": "https://example.test/story"}]

    assert turso_cache.set_cached_search("  Latest   AI News ", payload) is True
    assert turso_cache.get_cached_search("latest ai news") == payload


def test_turso_news_cache_expires_after_five_minutes(monkeypatch):
    configure(monkeypatch)
    store = {}
    now = [1_800_000_000]
    monkeypatch.setattr(turso_cache, "_client", lambda: FakeTursoClient(store))
    monkeypatch.setattr(turso_cache.time, "time", lambda: now[0])

    assert turso_cache.set_cached_search("latest world news", [{"title": "Story"}])
    now[0] += 301
    assert turso_cache.get_cached_search("latest world news") is None


def test_turso_cache_fails_open_when_service_is_unavailable(monkeypatch):
    configure(monkeypatch)

    def unavailable():
        raise RuntimeError("offline")

    monkeypatch.setattr(turso_cache, "_client", unavailable)
    assert turso_cache.get_cached_search("AI research") is None
    assert turso_cache.set_cached_search("AI research", [{"title": "Result"}]) is False
    assert turso_cache.check_turso_connection() is False


def test_turso_cache_is_disabled_without_both_credentials(monkeypatch):
    monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    monkeypatch.delenv("TURSO_AUTH_TOKEN", raising=False)
    assert turso_cache.turso_cache_configured() is False
    assert turso_cache.get_cached_search("news") is None
    assert turso_cache.set_cached_search("news", [{"title": "Story"}]) is False


class NativeLibsqlResult:
    """Shape returned by libsql releases that expose rows/rows_affected."""

    def __init__(self, rows=(), rows_affected=0):
        self.rows = list(rows)
        self.rows_affected = rows_affected


class FakeNativeLibsqlConnection:
    def __init__(self):
        self.last_sql = None
        self.last_params = None
        self.closed = False
        self.committed = False

    def execute(self, sql, params=()):
        self.last_sql = sql
        self.last_params = params
        if sql.startswith("DELETE"):
            return NativeLibsqlResult(rows_affected=1)
        return NativeLibsqlResult(rows=[("demo.txt", "persisted")])

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_turso_primary_adapter_normalizes_libsql_resultset(monkeypatch):
    configure(monkeypatch)
    native = FakeNativeLibsqlConnection()
    monkeypatch.setattr(turso_cache, "_client", lambda: native)

    connection = turso_cache.connect_turso_primary()
    selected = connection.execute(
        "SELECT name, content FROM aarohi_workspace_files WHERE workspace_id = %s",
        ("workspace_1234567890",),
    )
    assert selected.fetchall() == [("demo.txt", "persisted")]

    deleted = connection.execute(
        "DELETE FROM aarohi_workspace_files WHERE workspace_id = %s AND name = %s",
        ("workspace_1234567890", "demo.txt"),
    )
    assert deleted.rowcount == 1
    connection.__exit__(None, None, None)
    assert native.closed is True


def test_turso_result_adapter_supports_dbapi_cursor(monkeypatch):
    configure(monkeypatch)

    class DbApiResult:
        rowcount = 2

        def fetchone(self):
            return ("one",)

        def fetchall(self):
            return [("one",), ("two",)]

    class DbApiConnection:
        def execute(self, sql, params=()):
            return DbApiResult()

        def commit(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(turso_cache, "_client", DbApiConnection)
    connection = turso_cache.connect_turso_primary()
    result = connection.execute("SELECT %s", ("value",))
    assert result.fetchone() == ("one",)
    assert result.fetchall() == [("one",), ("two",)]
    assert result.rowcount == 2
