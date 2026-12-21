"""Cloud persistence regression tests using SQLite as a Turso SQL compatibility double.

These tests exercise the real Aarohi storage functions and SQL adapter without
claiming that a production Turso account was reached.
"""
import sqlite3

import app as aarohi
import turso_cache


class PersistentSQLiteConnection:
    def __init__(self, database):
        self.database = database

    def execute(self, sql, params=()):
        return self.database.execute(sql, tuple(params or ()))

    def commit(self):
        self.database.commit()

    def close(self):
        # Keep the in-memory database alive across fresh adapter connections.
        pass


def _configure_sqlite_turso(monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://unit-test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "unit-test-token")
    database = sqlite3.connect(":memory:")
    native = PersistentSQLiteConnection(database)
    monkeypatch.setattr(turso_cache, "_client", lambda: native)
    return database


def test_workspace_create_read_update_delete_round_trip(monkeypatch):
    _configure_sqlite_turso(monkeypatch)
    monkeypatch.setattr(aarohi, "_workspace_db_connect", turso_cache.connect_turso_primary)

    workspace = "workspace_test_123456789"
    assert aarohi._workspace_db_save(workspace, "notes.txt", "first version") == len("first version")
    assert aarohi._workspace_db_load(workspace) == {"notes.txt": "first version"}

    aarohi._workspace_db_save(workspace, "notes.txt", "updated version")
    assert aarohi._workspace_db_load(workspace) == {"notes.txt": "updated version"}

    assert aarohi._workspace_db_delete(workspace, "notes.txt") is True
    assert aarohi._workspace_db_load(workspace) == {}
    assert aarohi._workspace_db_delete(workspace, "notes.txt") is False


def test_workspace_data_isolated_between_workspace_ids(monkeypatch):
    _configure_sqlite_turso(monkeypatch)
    monkeypatch.setattr(aarohi, "_workspace_db_connect", turso_cache.connect_turso_primary)

    aarohi._workspace_db_save("workspace_alpha_123456", "same.txt", "alpha")
    aarohi._workspace_db_save("workspace_bravo_123456", "same.txt", "bravo")

    assert aarohi._workspace_db_load("workspace_alpha_123456") == {"same.txt": "alpha"}
    assert aarohi._workspace_db_load("workspace_bravo_123456") == {"same.txt": "bravo"}


def test_cloud_profile_memory_and_sessions_round_trip(monkeypatch):
    _configure_sqlite_turso(monkeypatch)
    monkeypatch.setattr(aarohi, "_workspace_db_connect", turso_cache.connect_turso_primary)

    workspace = "workspace_profile_123456"
    memory = "User prefers concise answers."
    sessions = [{
        "id": "session-1",
        "title": "Project chat",
        "updatedAt": 1_800_000_000,
        "messages": [{"role": "user", "content": "Check cloud storage."}],
        "apiHistory": [{"role": "assistant", "content": "Storage check."}],
    }]

    aarohi._profile_db_save(workspace, memory, sessions)
    stored = aarohi._profile_db_load(workspace)

    assert stored["profile_exists"] is True
    assert stored["memory"] == memory
    assert stored["sessions"] == sessions


def test_cloud_profile_isolated_between_workspace_ids(monkeypatch):
    _configure_sqlite_turso(monkeypatch)
    monkeypatch.setattr(aarohi, "_workspace_db_connect", turso_cache.connect_turso_primary)

    aarohi._profile_db_save("workspace_alpha_123456", "alpha memory", [])
    aarohi._profile_db_save("workspace_bravo_123456", "bravo memory", [])

    assert aarohi._profile_db_load("workspace_alpha_123456")["memory"] == "alpha memory"
    assert aarohi._profile_db_load("workspace_bravo_123456")["memory"] == "bravo memory"
