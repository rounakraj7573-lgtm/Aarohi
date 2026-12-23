from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app as aarohi


client = TestClient(aarohi.app)


@pytest.fixture(autouse=True)
def reset_in_memory_state():
    aarohi._requests.clear()
    aarohi._global_requests.clear()
    aarohi._workspace_files.clear()
    aarohi._workspace_last_seen.clear()
    yield
    aarohi._requests.clear()
    aarohi._global_requests.clear()
    aarohi._workspace_files.clear()
    aarohi._workspace_last_seen.clear()


def access_headers(workspace_id="ws_0123456789abcdef0123456789abcdef"):
    return {"X-Aarohi-Workspace-ID": workspace_id}


def test_health_response_has_no_store_and_security_headers():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_search_intent_does_not_force_web_for_normal_questions():
    assert aarohi._explicit_search_intent("Explain how a black hole works") is False
    assert aarohi._explicit_search_intent("Calculate 87543 * 2947") is False
    assert aarohi._explicit_search_intent("Explain this without using web search") is False
    assert aarohi._explicit_search_intent("Find the latest news about AI") is True
    assert aarohi._explicit_search_intent("Search the web for Python documentation") is True


def test_global_news_search_uses_bounded_country_sweep_and_deduplicates(monkeypatch):
    calls = []

    def fake_country_search(query, rss_edition=None):
        calls.append((query, rss_edition))
        country = query.split()[0]
        return [{
            "title": country + " headline",
            "href": "https://news.example/" + country.lower(),
            "published_at": "2026-12-10T07:00:00+00:00",
            "publisher": "news.example",
        }]

    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_country_search)
    results = aarohi._run_web_search_uncached("10 important news stories from around the world published in the last 7 days")

    assert len(calls) == 12
    assert len(results) == 10
    assert len({item["country_query"] for item in results}) == 10
    assert len({item["href"] for item in results}) == 10
    assert all(item["continent_query"] for item in results)


def test_global_news_search_does_not_duplicate_syndicated_articles(monkeypatch):
    def fake_country_search(query, rss_edition=None):
        return [{
            "title": "Syndicated headline",
            "href": "https://publisher.example/shared-story",
            "published_at": "2026-12-10T07:00:00+00:00",
        }]

    monkeypatch.setattr(aarohi, "_run_web_search_single", fake_country_search)
    results = aarohi._run_web_search_uncached("important worldwide news last 7 days")

    assert len(results) == 1
    assert results[0]["country_query"] == aarohi._WORLD_NEWS_TARGETS[0][0]


def test_homepage_head_probe_returns_success_without_body():
    response = client.head("/")
    assert response.status_code == 200
    assert response.content == b""
    assert response.headers["content-type"].startswith("text/html")


def test_frontend_assets_and_mobile_menu_are_served():
    page = client.get("/")
    script = client.get("/app.js")
    styles = client.get("/styles.css")

    assert page.status_code == script.status_code == styles.status_code == 200
    assert 'id="mobile-menu"' in page.text
    assert "Cloud AI · local files" in page.text
    assert "exportAarohiBackup" in script.text
    assert "importAarohiBackup" in script.text
    assert "isDurableCloudStorageAvailable(healthData)" in script.text
    assert '"postgresql_configured"' in script.text
    assert 'healthData.workspace_connection === "connected"' in script.text
    assert "@media(max-width:760px)" in styles.text


def test_cors_preflight_allows_configured_frontend_origin():
    origin = aarohi.allowed_origins[0]
    response = client.options(
        "/api/providers",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-aarohi-workspace-id",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "x-aarohi-workspace-id" in response.headers["access-control-allow-headers"].lower()


def test_provider_route_requires_private_workspace_identity(monkeypatch):
    denied = client.get("/api/providers")
    allowed = client.get("/api/providers", headers=access_headers())

    assert denied.status_code == 401
    assert allowed.status_code == 200
    assert isinstance(allowed.json()["providers"], list)


def test_chat_endpoint_uses_selected_provider_and_aarohi_identity(monkeypatch):
    monkeypatch.setenv("ALLOWED_PROVIDERS", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    captured = {}

    async def fake_completion(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="My name is Aarohi."))]
        )

    monkeypatch.setattr(aarohi.litellm, "acompletion", fake_completion)
    response = client.post(
        "/api/chat",
        headers=access_headers(),
        json={
            "provider": "gemini",
            "messages": [{"role": "user", "content": "What is your name?"}],
        },
    )

    assert response.status_code == 200
    assert response.json()["reply"] == "My name is Aarohi."
    assert response.json()["provider"] == "gemini"
    assert response.json()["model"] == "gemini-2.5-flash"
    assert captured["model"] == "gemini/gemini-2.5-flash"
    assert "You are Aarohi" in captured["messages"][0]["content"]


def test_workspace_file_crud_and_namespace_isolation(monkeypatch):
    headers = access_headers()
    saved = client.put(
        "/api/workspace/files",
        headers=headers,
        json={"name": "notes.txt", "content": "Aarohi workspace test"},
    )
    read = client.get("/api/workspace/files/notes.txt", headers=headers)
    other_workspace = client.get(
        "/api/workspace/files/notes.txt",
        headers=access_headers("ws_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"),
    )
    listed = client.get("/api/workspace/files", headers=headers)
    deleted = client.delete("/api/workspace/files/notes.txt", headers=headers)
    missing = client.get("/api/workspace/files/notes.txt", headers=headers)

    assert saved.status_code == 200 and saved.json()["saved"] is True
    assert read.status_code == 200 and read.json()["content"] == "Aarohi workspace test"
    assert other_workspace.status_code == 404
    assert listed.status_code == 200 and listed.json()["temporary"] is True
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True
    assert missing.status_code == 404


def test_workspace_rejects_path_traversal_and_oversized_utf8_file(monkeypatch):
    headers = access_headers()
    traversal = client.put(
        "/api/workspace/files",
        headers=headers,
        json={"name": "../secrets.txt", "content": "no"},
    )
    oversized = client.put(
        "/api/workspace/files",
        headers=headers,
        json={"name": "large.txt", "content": "🙂" * 4097},
    )

    assert traversal.status_code == 400
    assert oversized.status_code == 413
    assert "16 KB" in oversized.json()["detail"]


def test_workspace_api_labels_memory_fallback_as_temporary(monkeypatch):
    monkeypatch.delenv("AAROHI_ACCESS_CODE", raising=False)
    monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    monkeypatch.delenv("TURSO_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL_POOLED", raising=False)
    response = client.get("/api/workspace/files", headers=access_headers())
    assert response.status_code == 200
    assert response.json()["temporary"] is True
    assert response.json()["storage"] == "memory"


def test_python_runner_uses_labeled_restricted_zero_cost_fallback(monkeypatch):
    monkeypatch.delenv("TENSORLAKE_API_KEY", raising=False)
    response = client.post(
        "/api/code/run",
        headers=access_headers(),
        json={"code": "answer = 6 * 7\nprint(answer)"},
    )

    assert response.status_code == 200
    assert response.json()["output"] == "42"
    assert response.json()["execution"] == "Aarohi restricted Python evaluator"
    assert "No imports" in response.json()["limitations"]


def test_restricted_python_fallback_rejects_imports(monkeypatch):
    monkeypatch.delenv("TENSORLAKE_API_KEY", raising=False)
    response = client.post(
        "/api/code/run",
        headers=access_headers(),
        json={"code": "import os"},
    )

    assert response.status_code == 400
    assert "Restricted Python mode" in response.json()["detail"]


def test_restricted_python_rejects_resource_exhaustion_inputs():
    with pytest.raises(ValueError, match="Text result too large"):
        aarohi.run_safe_python('print("x" * 2001)')
    with pytest.raises(ValueError, match="Number too large"):
        aarohi.run_safe_python("print(" + ("9" * 30) + ")")
    with pytest.raises(ValueError, match="Only basic numeric and text operations"):
        aarohi.run_safe_python('print(1 + "not a number")')
    with pytest.raises(ValueError, match="too deeply|too complex"):
        aarohi.run_safe_python("print(" + "-" * 50 + "1" + ")")


def test_tensorlake_runner_requires_explicit_zero_cost_confirmation(monkeypatch):
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key")
    monkeypatch.delenv("TENSORLAKE_ZERO_COST_CONFIRMED", raising=False)
    assert aarohi._tensorlake_zero_cost_enabled() is False
    with pytest.raises(RuntimeError, match="zero-cost allowance is verified"):
        aarohi.run_tensorlake_python("print(1)")


def test_tensorlake_runner_uses_bounded_isolated_sandbox(monkeypatch):
    import sys
    import types

    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key")
    monkeypatch.setenv("TENSORLAKE_ZERO_COST_CONFIRMED", "true")
    calls = {}
    class FakeSandbox:
        def run(self, command, args):
            calls["run"] = (command, args)
            return SimpleNamespace(stdout="42\\n", stderr="", exit_code=0)
        def terminate(self):
            calls["terminated"] = True
    class FakeSandboxFactory:
        @staticmethod
        def create(**kwargs):
            calls["create"] = kwargs
            return FakeSandbox()
    package = types.ModuleType("tensorlake")
    package.__path__ = []
    sandbox_module = types.ModuleType("tensorlake.sandbox")
    sandbox_module.Sandbox = FakeSandboxFactory
    monkeypatch.setitem(sys.modules, "tensorlake", package)
    monkeypatch.setitem(sys.modules, "tensorlake.sandbox", sandbox_module)

    result = aarohi.run_tensorlake_python("print(6 * 7)")
    assert result["output"] == "42\\n"
    assert result["exit_code"] == 0
    assert calls["create"] == {
        "cpus": 1.0, "memory_mb": 1024, "timeout_secs": 120,
        "allow_internet_access": False,
    }
    assert calls["run"] == ("timeout", ["20s", "python3", "-I", "-c", "print(6 * 7)"])
    assert calls["terminated"] is True


def test_tensorlake_runner_cleans_up_after_execution_failure(monkeypatch):
    import sys
    import types

    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key")
    monkeypatch.setenv("TENSORLAKE_ZERO_COST_CONFIRMED", "true")
    calls = {"terminated": False}
    class FakeSandbox:
        def run(self, command, args):
            raise RuntimeError("simulated sandbox failure")
        def terminate(self):
            calls["terminated"] = True
    class FakeSandboxFactory:
        @staticmethod
        def create(**kwargs):
            return FakeSandbox()
    package = types.ModuleType("tensorlake")
    package.__path__ = []
    sandbox_module = types.ModuleType("tensorlake.sandbox")
    sandbox_module.Sandbox = FakeSandboxFactory
    monkeypatch.setitem(sys.modules, "tensorlake", package)
    monkeypatch.setitem(sys.modules, "tensorlake.sandbox", sandbox_module)

    with pytest.raises(RuntimeError, match="simulated sandbox failure"):
        aarohi.run_tensorlake_python("print(1)")
    assert calls["terminated"] is True


def test_page_parser_removes_navigation_scripts_and_cookie_text():
    parser = aarohi._PageTextParser()
    parser.feed(
        "<html><head><title>Sample title</title><script>alert(1)</script></head>"
        "<body><nav>Menu links</nav><main><h1>Important article text</h1>"
        '<div class="cookie-banner">Cookie preferences</div>'
        "<p>More verified page content.</p></main></body></html>"
    )
    content = " ".join(parser.parts)

    assert "Sample title" in " ".join(parser.title)
    assert "Important article text" in content
    assert "More verified page content" in content
    assert "Menu links" not in content
    assert "Cookie preferences" not in content
    assert "alert(1)" not in content


def test_public_url_validator_rejects_local_and_private_addresses(monkeypatch):
    with pytest.raises(ValueError):
        aarohi._validate_public_http_url("http://localhost/admin")
    with pytest.raises(ValueError):
        aarohi._validate_public_http_url("https://user:pass@example.com")

    monkeypatch.setattr(
        aarohi.socket,
        "getaddrinfo",
        lambda host, port, type: [(None, None, None, None, ("192.168.1.5", port))],
    )
    with pytest.raises(ValueError, match="publicly reachable"):
        aarohi._validate_public_http_url("https://private.example")


def test_public_url_validator_accepts_public_dns_result(monkeypatch):
    monkeypatch.setattr(
        aarohi.socket,
        "getaddrinfo",
        lambda host, port, type: [(None, None, None, None, ("8.8.8.8", port))],
    )
    parsed = aarohi._validate_public_http_url("https://example.com/path")
    assert parsed.hostname == "example.com"
    assert parsed.path == "/path"


def test_calculator_handles_arithmetic_and_rejects_code_execution():
    assert aarohi.safe_calculate("2 + 3 * 4") == 14
    with pytest.raises(ValueError):
        aarohi.safe_calculate("__import__('os').system('id')")


def test_provider_allowlist_exposes_only_configured_approved_providers(monkeypatch):
    monkeypatch.setenv("ALLOWED_PROVIDERS", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GROQ_API_KEY", "another-unit-test-key")
    monkeypatch.setenv("GROQ_MODEL", "llama-test-model")

    providers = aarohi.configured_providers()
    assert [provider["id"] for provider in providers] == ["gemini"]


def test_rate_limit_blocks_requests_after_configured_threshold(monkeypatch):
    monkeypatch.setattr(aarohi, "RATE_LIMIT", 1)
    monkeypatch.setattr(aarohi, "GLOBAL_RATE_LIMIT", 10)
    aarohi.check_rate_limit("unit-test-client")
    with pytest.raises(aarohi.HTTPException) as error:
        aarohi.check_rate_limit("unit-test-client")
    assert error.value.status_code == 429


def test_frontend_chat_backup_keeps_local_fallback_and_supports_cloud_sync():
    frontend = Path(aarohi.BASE_DIR, "static", "app.js").read_text(encoding="utf-8")
    assert 'localStorage.getItem(CHAT_STORE_KEY)' in frontend
    assert 'localStorage.setItem(CHAT_STORE_KEY' in frontend
    assert 'localStorage.getItem("aarohi_saved_memory")' in frontend
    assert 'fetch(API_BASE + "/api/profile"' in frontend
    assert 'const pythonLabel = pythonMode === "isolated_cloud" ? "Cloud Python ready" : "Restricted Python"' in frontend
    assert 'data.limitations ? "\\n\\nLimitations: "' in frontend
    assert "function loadCloudProfile()" in frontend
    assert "function syncCloudProfile()" in frontend


def test_chat_falls_back_to_next_configured_free_provider(monkeypatch):
    monkeypatch.setenv("ALLOWED_PROVIDERS", "gemini,groq")
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-gemini-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-groq-key")
    monkeypatch.setenv("GROQ_MODEL", "llama-test-model")
    attempts = []

    async def fake_completion(**kwargs):
        attempts.append(kwargs["model"])
        if kwargs["model"].startswith("gemini/"):
            raise RuntimeError("simulated selected-provider outage")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Fallback response."))]
        )

    monkeypatch.setattr(aarohi.litellm, "acompletion", fake_completion)
    response = client.post(
        "/api/chat",
        headers=access_headers(),
        json={
            "provider": "gemini",
            "messages": [{"role": "user", "content": "Hello"}],
        },
    )

    assert response.status_code == 200
    assert response.json()["reply"] == "Fallback response."
    assert response.json()["provider"] == "groq"
    assert response.json()["provider_used"] == "groq"
    assert response.json()["fallback_used"] is True
    assert attempts == ["gemini/gemini-test-model", "groq/llama-test-model"]


def test_agent_falls_back_to_next_configured_free_provider(monkeypatch):
    monkeypatch.setenv("ALLOWED_PROVIDERS", "gemini,groq")
    monkeypatch.setenv("GEMINI_API_KEY", "unit-test-gemini-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-groq-key")
    monkeypatch.setenv("GROQ_MODEL", "llama-test-model")
    attempts = []

    async def fake_completion(**kwargs):
        attempts.append(kwargs["model"])
        if kwargs["model"].startswith("gemini/"):
            raise RuntimeError("simulated selected-provider outage")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Agent fallback response."))]
        )

    monkeypatch.setattr(aarohi.litellm, "acompletion", fake_completion)
    response = client.post(
        "/api/agent",
        headers=access_headers(),
        json={"provider": "gemini", "task": "Say hello"},
    )

    assert response.status_code == 200
    assert response.json()["reply"] == "Agent fallback response."
    assert response.json()["provider_used"] == "groq"
    assert response.json()["fallback_used"] is True
    assert attempts == ["gemini/gemini-test-model", "groq/llama-test-model"]


def test_backup_export_and_restore_include_workspace_with_limits():
    frontend = Path(aarohi.BASE_DIR, "static", "app.js").read_text(encoding="utf-8")
    assert "workspace: readLocalWorkspace()" in frontend
    assert "const importedWorkspace = parsed.workspace === undefined ? readLocalWorkspace() : {}" in frontend
    assert "WORKSPACE_MAX_FILES" in frontend
    assert "WORKSPACE_MAX_FILE_BYTES" in frontend
    assert "WORKSPACE_MAX_TOTAL_BYTES" in frontend
    assert "localStorage.setItem(WORKSPACE_STORE_KEY, JSON.stringify(importedWorkspace))" in frontend
    assert "Workspace restore could not be verified." in frontend


def test_mobile_viewport_supports_safe_areas_and_reduced_motion():
    html = Path(aarohi.BASE_DIR, "static", "index.html").read_text(encoding="utf-8")
    styles = Path(aarohi.BASE_DIR, "static", "styles.css").read_text(encoding="utf-8")
    assert "viewport-fit=cover" in html
    assert "100dvh" in styles
    assert "env(safe-area-inset-bottom)" in styles
    assert "prefers-reduced-motion: reduce" in styles


def test_workspace_routes_use_durable_database_when_configured(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/aarohi")
    stored = {}

    def fake_load(workspace_id):
        return dict(stored.get(workspace_id, {}))

    def fake_save(workspace_id, name, content):
        stored.setdefault(workspace_id, {})[name] = content
        return len(content.encode("utf-8"))

    def fake_delete(workspace_id, name):
        return stored.get(workspace_id, {}).pop(name, None) is not None

    monkeypatch.setattr(aarohi, "_workspace_db_load", fake_load)
    monkeypatch.setattr(aarohi, "_workspace_db_save", fake_save)
    monkeypatch.setattr(aarohi, "_workspace_db_delete", fake_delete)

    headers = access_headers("ws_cccccccccccccccccccccccccccccccc")
    saved = client.put(
        "/api/workspace/files",
        headers=headers,
        json={"name": "notes.txt", "content": "persist this"},
    )
    listed = client.get("/api/workspace/files", headers=headers)
    read = client.get("/api/workspace/files/notes.txt", headers=headers)
    deleted = client.delete("/api/workspace/files/notes.txt", headers=headers)

    assert saved.status_code == 200
    assert saved.json()["storage"] == "postgresql"
    assert saved.json()["temporary"] is False
    assert listed.json()["files"] == [{"name": "notes.txt", "size": 12}]
    assert listed.json()["storage"] == "postgresql"
    assert read.json()["content"] == "persist this"
    assert deleted.json()["deleted"] is True
    assert "ws_cccccccccccccccccccccccccccccccc" not in stored or not stored["ws_cccccccccccccccccccccccccccccccc"]


def test_health_accepts_explicit_neon_database_url(monkeypatch):
    import sys

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://unit.test/aarohi")
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)

    class FakeConnection:
        def execute(self, sql):
            assert sql == "SELECT 1"

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=lambda *a, **k: FakeConnection()))
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["neon_storage"] == "configured"
    assert response.json()["neon_connection"] == "connected"


def test_health_skips_legacy_neon_probe_when_turso_is_primary(monkeypatch):
    import sys
    import turso_cache

    monkeypatch.setenv("DATABASE_URL", "postgresql://unit.test/aarohi")
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://unit-test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "unit-test-token")

    def unexpected_neon_connect(*args, **kwargs):
        raise AssertionError("Legacy Neon must not be probed while Turso is primary.")

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=unexpected_neon_connect))
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: True)
    monkeypatch.setattr(turso_cache, "check_turso_connection", lambda: True)

    response = client.get("/api/health")
    data = response.json()

    assert response.status_code == 200
    assert data["neon_storage"] == "configured"
    assert data["neon_connection"] == "skipped_turso_primary"
    assert data["neon_error_type"] is None
    assert data["turso_cache"] == "configured"
    assert data["turso_connection"] == "connected"
    assert data["storage_architecture"] == "turso_primary_neon_legacy"
    assert data["workspace_storage"] == "turso_configured"
    assert data["workspace_connection"] == "connected"


def test_health_redacts_neon_connection_error_hint(monkeypatch):
    import sys

    secret_dsn = "postgresql://private-user:private-password@db.example/private-db"

    class FakeProgrammingError(Exception):
        sqlstate = None

    class FakeConnection:
        def execute(self, sql):
            raise FakeProgrammingError("invalid connection option 'sslmode'; " + secret_dsn)

        def close(self):
            pass

    monkeypatch.setenv("DATABASE_URL", secret_dsn)
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=lambda *a, **k: FakeConnection()))

    response = client.get("/api/health")
    data = response.json()

    assert data["neon_connection"] == "unavailable"
    assert data["neon_error_type"] == "FakeProgrammingError"
    assert data["neon_error_hint"] == (
        "Database driver rejected connection parameter 'sslmode'. "
        "Check its spelling and driver support in the hosting dashboard; the value is hidden."
    )
    assert "private-password" not in response.text
    assert "private-user" not in response.text
    assert "private-db" not in response.text


def test_health_does_not_echo_unrecognized_programming_error(monkeypatch):
    import sys

    class FakeProgrammingError(Exception):
        sqlstate = None

    class FakeConnection:
        def execute(self, sql):
            raise FakeProgrammingError("sensitive driver details private-token-123")

        def close(self):
            pass

    monkeypatch.setenv("DATABASE_URL", "postgresql://unit.test/aarohi")
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=lambda *a, **k: FakeConnection()))

    response = client.get("/api/health")
    data = response.json()

    assert data["neon_connection"] == "unavailable"
    assert data["neon_error_hint"] == "Driver rejected a connection option or connection-string parameter."
    assert "private-token-123" not in response.text
    assert "sensitive driver details" not in response.text


def test_health_exposes_safe_neon_sqlstate_diagnostic(monkeypatch):
    import sys

    class FakeProgrammingError(Exception):
        sqlstate = "42501"

    class FakeConnection:
        def execute(self, sql):
            raise FakeProgrammingError("sensitive database message")

        def close(self):
            pass

    monkeypatch.setenv("DATABASE_URL", "postgresql://unit.test/aarohi")
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)
    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=lambda *a, **k: FakeConnection()))

    response = client.get("/api/health")
    data = response.json()

    assert data["neon_connection"] == "unavailable"
    assert data["neon_error_type"] == "FakeProgrammingError"
    assert data["neon_error_code"] == "42501"
    assert "sensitive database message" not in response.text
    assert data["neon_error_hint"] == "PostgreSQL rejected the request (SQLSTATE available)."


def test_health_falls_back_to_standard_database_url_when_neon_url_fails(monkeypatch):
    import sys

    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://bad-neon.invalid/aarohi")
    monkeypatch.setenv("DATABASE_URL", "postgresql://working-render.invalid/aarohi")
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)

    class FakeConnection:
        def __init__(self):
            self.closed = False

        def execute(self, sql):
            assert sql == "SELECT 1"

        def close(self):
            self.closed = True

    connection = FakeConnection()
    attempts = []

    def fake_connect(url, **kwargs):
        attempts.append(url)
        if "bad-neon.invalid" in url:
            raise aarohi.HTTPException(status_code=503, detail="unavailable")
        return connection

    monkeypatch.setitem(sys.modules, "psycopg", SimpleNamespace(connect=fake_connect))
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["neon_connection"] == "connected"
    assert attempts == [
        "postgresql://bad-neon.invalid/aarohi",
        "postgresql://working-render.invalid/aarohi",
    ]
    assert connection.closed is True


def test_health_distinguishes_configured_but_unavailable_neon(monkeypatch):
    import sys

    monkeypatch.setenv("DATABASE_URL", "postgresql://unit.test/aarohi")
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)
    monkeypatch.setitem(
        sys.modules,
        "psycopg",
        SimpleNamespace(connect=lambda *a, **k: (_ for _ in ()).throw(ConnectionError("offline"))),
    )

    response = client.get("/api/health")
    data = response.json()

    assert response.status_code == 200
    assert data["workspace_storage"] == "postgresql_configured"
    assert data["neon_storage"] == "configured"
    assert data["neon_connection"] == "unavailable"
    assert data["turso_connection"] == "not_configured"


def test_health_reports_cloud_workspace_and_python_modes(monkeypatch):
    import sys

    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/aarohi")
    monkeypatch.delenv("TENSORLAKE_API_KEY", raising=False)
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)
    monkeypatch.setitem(
        sys.modules,
        "psycopg",
        SimpleNamespace(connect=lambda *a, **k: SimpleNamespace(
            execute=lambda sql: None,
            close=lambda: None,
        )),
    )
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["workspace_storage"] == "postgresql_configured"
    assert response.json()["neon_connection"] == "connected"
    assert response.json()["turso_connection"] == "not_configured"
    assert response.json()["python_runner_configured"] is False
    assert response.json()["python_mode"] == "restricted_zero_cost"


def test_health_does_not_report_remote_runner_from_key_alone(monkeypatch):
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.delenv("TENSORLAKE_ZERO_COST_CONFIRMED", raising=False)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["python_runner_configured"] is False
    assert response.json()["python_mode"] == "restricted_zero_cost"


def test_health_reports_remote_runner_only_after_zero_cost_confirmation(monkeypatch):
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.setenv("TENSORLAKE_ZERO_COST_CONFIRMED", "true")
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["python_runner_configured"] is True
    assert response.json()["python_mode"] == "isolated_cloud"


def test_cloud_profile_empty_memory_is_authoritative(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/aarohi")
    monkeypatch.setattr(
        aarohi,
        "_profile_db_load",
        lambda workspace_id: {"memory": "", "sessions": [], "profile_exists": True},
    )
    response = client.get("/api/profile", headers=access_headers("ws_dddddddddddddddddddddddddddddddd"))

    assert response.status_code == 200
    assert response.json()["profile_exists"] is True
    assert response.json()["memory"] == ""


def test_frontend_uses_cloud_profile_as_memory_authority():
    frontend = Path(aarohi.BASE_DIR, "static", "app.js").read_text(encoding="utf-8")
    assert 'cloud.profile_exists === true && typeof cloud.memory === "string"' in frontend
    assert 'else localStorage.removeItem("aarohi_saved_memory")' in frontend
    assert "Keep cloud sync enabled so a later save can retry after a transient outage." in frontend


def test_cloud_profile_routes_round_trip_memory_and_chat_history(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/aarohi")
    stored = {}

    def fake_load(workspace_id):
        return dict(stored.get(workspace_id, {"memory": "", "sessions": []}))

    def fake_save(workspace_id, memory, sessions):
        stored[workspace_id] = {"memory": memory, "sessions": sessions}

    monkeypatch.setattr(aarohi, "_profile_db_load", fake_load)
    monkeypatch.setattr(aarohi, "_profile_db_save", fake_save)
    headers = access_headers("ws_eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee")

    saved = client.put(
        "/api/profile",
        headers=headers,
        json={
            "memory": "Prefers simple Hinglish",
            "sessions": [{
                "id": "chat-1",
                "title": "Aarohi test",
                "updatedAt": 123,
                "messages": [{"role": "user", "content": "Hello"}],
                "apiHistory": [{"role": "assistant", "content": "Hi"}],
            }],
        },
    )
    loaded = client.get("/api/profile", headers=headers)

    assert saved.status_code == 200
    assert saved.json()["saved"] is True
    assert loaded.status_code == 200
    assert loaded.json()["storage"] == "postgresql"
    assert loaded.json()["memory"] == "Prefers simple Hinglish"
    assert loaded.json()["sessions"][0]["messages"][0]["content"] == "Hello"


def test_cloud_profile_requires_access_and_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    denied = client.get("/api/profile")
    unavailable = client.get("/api/profile", headers=access_headers())
    assert denied.status_code == 401
    assert unavailable.status_code == 503


def test_website_reader_revalidates_and_pins_redirect_targets(monkeypatch):
    requested = []

    def fake_request(url, headers, timeout=10.0):
        requested.append(url)
        if "127.0.0.1" in url:
            raise ValueError("Only publicly reachable websites are allowed.")
        return {
            "status": 302,
            "headers": {"location": "http://127.0.0.1/private"},
            "body": b"",
            "url": url,
        }

    monkeypatch.setattr(aarohi, "_pinned_http_request", fake_request)
    with pytest.raises(ValueError, match="publicly reachable"):
        aarohi.fetch_public_website("https://example.com/article")
    assert requested == ["https://example.com/article", "http://127.0.0.1/private"]


def test_pinned_http_request_uses_the_prevalidated_numeric_ip(monkeypatch):
    calls = []

    class FakeResponse:
        status = 200
        headers = {"content-type": "text/html"}
        def read(self, limit):
            return b"ok"

    class FakeConnection:
        def __init__(self, host, port, pinned_ip, timeout):
            calls.append(("init", host, port, pinned_ip, timeout))
        def request(self, method, target, headers):
            calls.append(("request", method, target, headers.get("Host")))
        def getresponse(self):
            return FakeResponse()
        def close(self):
            calls.append(("close",))

    monkeypatch.setattr(
        aarohi,
        "_public_http_addresses",
        lambda url: (aarohi.urlparse(url), ["93.184.216.34"]),
    )
    monkeypatch.setattr(aarohi, "_PinnedHTTPSConnection", FakeConnection)
    response = aarohi._pinned_http_request(
        "https://example.com/article?q=1", {"User-Agent": "test"}
    )
    assert response["status"] == 200
    assert calls[0][1:4] == ("example.com", 443, "93.184.216.34")
    assert calls[1][1:3] == ("GET", "/article?q=1")


def test_website_reader_rejects_non_html_and_oversized_content(monkeypatch):
    monkeypatch.setattr(
        aarohi,
        "_pinned_http_request",
        lambda *args, **kwargs: {
            "status": 200,
            "headers": {"content-type": "application/pdf"},
            "body": b"%PDF",
            "url": "https://example.com/document.pdf",
        },
    )
    with pytest.raises(ValueError, match="HTML or XHTML"):
        aarohi.fetch_public_website("https://example.com/document.pdf")

    monkeypatch.setattr(
        aarohi,
        "_pinned_http_request",
        lambda *args, **kwargs: {
            "status": 200,
            "headers": {"content-type": "text/html", "content-length": "1000001"},
            "body": b"x" * 10,
            "url": "https://example.com/large",
        },
    )
    with pytest.raises(ValueError, match="too large"):
        aarohi.fetch_public_website("https://example.com/large")


def test_website_reader_accepts_xhtml_content_type(monkeypatch):
    body = (
        b"<html xmlns='http://www.w3.org/1999/xhtml'><head>"
        b"<title>XHTML article</title></head><body><main>"
        b"<h1>Important XHTML content</h1>"
        b"<p>This page contains enough readable content for the reader.</p>"
        b"</main></body></html>"
    )
    monkeypatch.setattr(
        aarohi,
        "_pinned_http_request",
        lambda *args, **kwargs: {
            "status": 200,
            "headers": {"content-type": "application/xhtml+xml; charset=utf-8"},
            "body": body,
            "url": "https://example.com/article",
        },
    )
    page = aarohi.fetch_public_website("https://example.com/article")
    assert page["title"] == "XHTML article"
    assert "Important XHTML content" in page["content"]



def test_wikipedia_reader_rejects_lookalike_and_credential_urls():
    with pytest.raises(ValueError, match="Wikipedia"):
        aarohi.fetch_wikipedia_article("https://en.wikipedia.org.evil.example/wiki/Test")
    with pytest.raises(ValueError, match="Wikipedia"):
        aarohi.fetch_wikipedia_article("https://user:pass@en.wikipedia.org/wiki/Test")


def test_wikipedia_reader_uses_public_text_api_after_html_block(monkeypatch):
    calls = []

    class FakeResponse:
        def __init__(self, payload, status=200):
            self.payload = payload
            self.status_code = status
        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("blocked")
        def json(self):
            return self.payload

    def fake_get(url, **kwargs):
        calls.append(url)
        return FakeResponse({
            "title": "Test Article",
            "extract": "This is a sufficiently long article extract from the Wikimedia public text API. " * 3,
        })

    monkeypatch.setattr(aarohi.httpx, "get", fake_get)
    result = aarohi.fetch_wikipedia_article("https://en.wikipedia.org/wiki/Test_Article")
    assert result["reader"] == "Wikipedia REST API"
    assert result["title"] == "Test Article"
    assert "public text API" in result["content"]
    assert calls and "api/rest_v1/page/summary/" in calls[0]


def test_website_reader_prefers_semantic_article_content():
    parser = aarohi._PageTextParser()
    parser.feed(
        "<html><body><aside>Sidebar recommendation content that should not win.</aside>"
        "<main><article><h1>Primary article headline</h1>"
        "<p>" + ("Primary article body text. " * 8) + "</p></article></main>"
        "<div>Additional page chrome outside the article.</div></body></html>"
    )
    semantic = " ".join(parser.semantic_parts)
    visible = " ".join(parser.parts)
    selected = semantic if len(semantic) >= 80 else visible
    assert "Primary article headline" in selected
    assert "Sidebar recommendation content" not in selected
    assert "Additional page chrome" not in selected


def test_website_reader_void_tags_do_not_break_article_scope():
    parser = aarohi._PageTextParser()
    parser.feed(
        "<html><body><main><h1>Article begins</h1><img src='cover.jpg'>"
        "<p>" + ("Readable article sentence. " * 6) + "</p>"
        "<br><article>Nested article section remains included.</article>"
        "</main><aside>Sidebar stays excluded.</aside></body></html>"
    )
    semantic = " ".join(parser.semantic_parts)
    assert "Article begins" in semantic
    assert "Readable article sentence" in semantic
    assert "Nested article section" in semantic
    assert "Sidebar stays excluded" not in semantic


def test_public_github_reader_reads_text_file_without_auth(monkeypatch):
    class FakeResponse:
        def __init__(self, payload, status_code=200):
            self._payload = payload
            self.status_code = status_code

        def json(self):
            return self._payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("HTTP error")

    class FakeClient:
        def __init__(self, **kwargs):
            self.calls = []

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, headers=None):
            self.calls.append(url)
            if url == "https://api.github.com/repos/octo/repo":
                return FakeResponse({
                    "full_name": "octo/repo", "description": "Example repository",
                    "default_branch": "main", "stargazers_count": 12,
                    "html_url": "https://github.com/octo/repo",
                })
            return FakeResponse({
                "type": "file", "path": "README.md", "size": 5,
                "content": "SGVsbG8=", "html_url": "https://github.com/octo/repo/blob/main/README.md",
            })

    monkeypatch.setattr(aarohi.httpx, "Client", FakeClient)
    result = aarohi.fetch_public_github("https://github.com/octo/repo/blob/main/README.md")

    assert result["tool"] == "github_reader"
    assert result["repository"] == "octo/repo"
    assert result["kind"] == "file"
    assert result["content"] == "Hello"


def test_public_github_reader_rejects_non_github_hosts():
    with pytest.raises(ValueError, match="Only public"):
        aarohi.fetch_public_github("https://github.evil.example/octo/repo")


def test_tensorlake_runner_uses_free_isolated_profile_and_cleans_up(monkeypatch):
    import tensorlake.sandbox as tensorlake_sandbox

    captured = {}

    class FakeSandbox:
        @classmethod
        def create(cls, **kwargs):
            captured["create"] = kwargs
            return cls()

        def run(self, command, args):
            captured["command"] = command
            captured["args"] = args
            return SimpleNamespace(stdout="42\\n", stderr="", exit_code=0)

        def terminate(self):
            captured["terminated"] = True

    monkeypatch.setattr(tensorlake_sandbox, "Sandbox", FakeSandbox)
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.setenv("TENSORLAKE_ZERO_COST_CONFIRMED", "true")

    result = aarohi.run_tensorlake_python("print(6 * 7)")

    assert captured["create"]["cpus"] == 1.0
    assert captured["create"]["memory_mb"] == 1024
    assert captured["create"]["allow_internet_access"] is False
    assert captured["command"] == "timeout"
    assert captured["args"][:3] == ["20s", "python3", "-I"]
    assert captured["terminated"] is True
    assert result["output"] == "42\\n"
    assert result["exit_code"] == 0
    assert result["limits"]["network"] == "disabled"


def test_tensorlake_runner_timeout_still_terminates_sandbox(monkeypatch):
    import tensorlake.sandbox as tensorlake_sandbox

    captured = {"terminated": False}

    class FakeSandbox:
        @classmethod
        def create(cls, **kwargs):
            return cls()

        def run(self, command, args):
            return SimpleNamespace(stdout="", stderr="timed out", exit_code=124)

        def terminate(self):
            captured["terminated"] = True

    monkeypatch.setattr(tensorlake_sandbox, "Sandbox", FakeSandbox)
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.setenv("TENSORLAKE_ZERO_COST_CONFIRMED", "true")

    with pytest.raises(TimeoutError, match="20-second"):
        aarohi.run_tensorlake_python("while True: pass")
    assert captured["terminated"] is True


def test_tensorlake_runner_requires_server_side_api_key(monkeypatch):
    monkeypatch.delenv("TENSORLAKE_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="zero-cost allowance is verified"):
        aarohi.run_tensorlake_python("print('hello')")


def test_tensorlake_key_alone_never_enables_remote_execution(monkeypatch):
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.delenv("TENSORLAKE_ZERO_COST_CONFIRMED", raising=False)
    assert aarohi._tensorlake_zero_cost_enabled() is False
    with pytest.raises(RuntimeError, match="zero-cost allowance is verified"):
        aarohi.run_tensorlake_python("print('must not call provider')")


def test_tensorlake_remote_execution_requires_explicit_zero_cost_confirmation(monkeypatch):
    monkeypatch.setenv("TENSORLAKE_API_KEY", "unit-test-key-not-a-real-secret")
    monkeypatch.setenv("TENSORLAKE_ZERO_COST_CONFIRMED", "true")
    assert aarohi._tensorlake_zero_cost_enabled() is True



def test_database_url_normalizes_dotenv_quotes_and_supports_pooled_fallback(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        '"postgresql://quoted-user:quoted-password@db.example/app?sslmode=require"',
    )
    monkeypatch.setenv(
        "DATABASE_URL_POOLED",
        "postgresql://pool-user:pool-password@pool.example/app?sslmode=require",
    )
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)

    assert aarohi._workspace_database_urls() == [
        "postgresql://quoted-user:quoted-password@db.example/app?sslmode=require",
        "postgresql://pool-user:pool-password@pool.example/app?sslmode=require",
    ]
    assert aarohi._workspace_database_url_diagnostics() == {
        "source": "DATABASE_URL",
        "query_keys": ["sslmode"],
    }


def test_database_connection_candidates_retry_without_channel_binding(monkeypatch):
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL",
        '"postgresql://user:password@db.example/app?sslmode=require&channel_binding=require"',
    )
    monkeypatch.delenv("DATABASE_URL_POOLED", raising=False)

    assert aarohi._workspace_database_connection_candidates() == [
        "postgresql://user:password@db.example/app?sslmode=require&channel_binding=require",
        "postgresql://user:password@db.example/app?sslmode=require",
    ]


def test_database_url_pooled_is_used_when_primary_url_is_missing(monkeypatch):
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL_POOLED",
        "postgresql://pool-user:pool-password@pool.example/app?sslmode=require",
    )

    assert aarohi._workspace_database_urls() == [
        "postgresql://pool-user:pool-password@pool.example/app?sslmode=require"
    ]
    assert aarohi._workspace_database_url_diagnostics() == {
        "source": "DATABASE_URL_POOLED",
        "query_keys": ["sslmode"],
    }


def test_health_exposes_only_database_url_source_and_query_key_names(monkeypatch):
    import sys

    secret_dsn = (
        "postgresql://private-user:private-password@db.example/private-db"
        "?sslmode=require&channel_binding=require&options=private-value"
    )
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", secret_dsn)
    monkeypatch.setattr(aarohi, "turso_cache_configured", lambda: False)

    class FakeConnection:
        def execute(self, sql):
            raise aarohi.HTTPException(status_code=503, detail="unavailable")

        def close(self):
            pass

    class FakeProgrammingError(Exception):
        sqlstate = None

    class FailingConnection:
        def execute(self, sql):
            raise FakeProgrammingError("unrecognized driver parameter")

        def close(self):
            pass

    monkeypatch.setitem(
        sys.modules,
        "psycopg",
        SimpleNamespace(connect=lambda *a, **k: FailingConnection()),
    )
    response = client.get("/api/health")
    data = response.json()

    assert data["neon_url_source"] == "DATABASE_URL"
    assert data["neon_url_query_keys"] == ["channel_binding", "options", "sslmode"]
    assert "private-user" not in response.text
    assert "private-password" not in response.text
    assert "private-value" not in response.text
    assert "db.example" not in response.text


def test_turso_sql_adapter_translates_postgres_storage_queries():
    from turso_cache import TursoPrimaryConnection

    sql = """CREATE TABLE IF NOT EXISTS aarohi_user_profiles (
        workspace_id TEXT PRIMARY KEY,
        memory TEXT NOT NULL DEFAULT '',
        sessions JSONB NOT NULL DEFAULT '[]'::jsonb,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )"""
    translated = TursoPrimaryConnection._sqlite_sql(sql)

    assert "sessions TEXT NOT NULL DEFAULT '[]'" in translated
    assert "CURRENT_TIMESTAMP" in translated
    assert "::jsonb" not in translated
    assert TursoPrimaryConnection._sqlite_sql(
        "SELECT name, octet_length(content) FROM files WHERE workspace_id = %s"
    ) == "SELECT name, length(CAST(content AS BLOB)) FROM files WHERE workspace_id = ?"


def test_turso_is_primary_for_persistent_memory_and_workspace(monkeypatch):
    import sqlite3
    import sys

    from types import SimpleNamespace

    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://aarohi-test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "unit-test-token-not-a-real-secret")
    monkeypatch.delenv("NEON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL_POOLED", raising=False)

    database_uri = "file:aarohi-turso-test?mode=memory&cache=shared"
    anchor = sqlite3.connect(database_uri, uri=True, check_same_thread=False)

    def fake_connect(database, auth_token):
        assert database == "libsql://aarohi-test.turso.io"
        assert auth_token == "unit-test-token-not-a-real-secret"
        return sqlite3.connect(database_uri, uri=True, check_same_thread=False)

    monkeypatch.setitem(sys.modules, "libsql", SimpleNamespace(connect=fake_connect))

    from turso_cache import check_turso_connection
    assert check_turso_connection() is True
    assert anchor.execute("SELECT COUNT(*) FROM aarohi_storage_health_probe").fetchone()[0] == 0

    headers = access_headers("ws_ffffffffffffffffffffffffffffffff")
    saved_file = client.put(
        "/api/workspace/files",
        headers=headers,
        json={"name": "persistent.txt", "content": "Saved in Turso"},
    )
    read_file = client.get("/api/workspace/files/persistent.txt", headers=headers)
    list_files = client.get("/api/workspace/files", headers=headers)

    saved_profile = client.put(
        "/api/profile",
        headers=headers,
        json={
            "memory": "Remember the Turso test",
            "sessions": [{
                "id": "session-1",
                "title": "Persistent chat",
                "updatedAt": 123,
                "messages": [{"role": "user", "content": "Hello from another request"}],
                "apiHistory": [],
            }],
        },
    )
    read_profile = client.get("/api/profile", headers=headers)
    deleted_file = client.delete("/api/workspace/files/persistent.txt", headers=headers)
    missing_file = client.get("/api/workspace/files/persistent.txt", headers=headers)

    assert aarohi._workspace_storage_kind() == "turso"
    assert saved_file.status_code == 200 and saved_file.json()["storage"] == "turso"
    assert read_file.status_code == 200 and read_file.json()["content"] == "Saved in Turso"
    assert list_files.status_code == 200 and list_files.json()["storage"] == "turso"
    assert saved_profile.status_code == 200 and saved_profile.json()["storage"] == "turso"
    assert read_profile.status_code == 200
    assert read_profile.json()["memory"] == "Remember the Turso test"
    assert read_profile.json()["sessions"][0]["messages"][0]["content"] == "Hello from another request"
    assert deleted_file.status_code == 200 and deleted_file.json()["storage"] == "turso"
    assert missing_file.status_code == 404
    anchor.close()

def test_public_url_rejects_mixed_public_and_private_dns_answers(monkeypatch):
    public = ("93.184.216.34", 0)
    private = ("127.0.0.1", 0)
    monkeypatch.setattr(
        aarohi.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (aarohi.socket.AF_INET, aarohi.socket.SOCK_STREAM, 6, "", public),
            (aarohi.socket.AF_INET, aarohi.socket.SOCK_STREAM, 6, "", private),
        ],
    )
    with pytest.raises(ValueError, match="publicly reachable"):
        aarohi._public_http_addresses("https://example.com/")


def test_pinned_https_connection_preserves_original_hostname_for_tls_sni(monkeypatch):
    captured = {}

    class FakeSocket:
        def close(self):
            captured["closed"] = True

    class FakeContext:
        def wrap_socket(self, raw_socket, server_hostname):
            captured["raw_socket"] = raw_socket
            captured["server_hostname"] = server_hostname
            return "verified-tls-socket"

    raw_socket = FakeSocket()
    monkeypatch.setattr(aarohi.socket, "create_connection", lambda address, timeout: (captured.update(address=address, timeout=timeout) or raw_socket))
    connection = aarohi._PinnedHTTPSConnection("publisher.example", 443, "93.184.216.34", 4.0)
    connection._context = FakeContext()
    connection.connect()
    assert captured["address"] == ("93.184.216.34", 443)
    assert captured["server_hostname"] == "publisher.example"
    assert connection.sock == "verified-tls-socket"


def test_pinned_http_request_caps_downloaded_response_body(monkeypatch):
    class FakeResponse:
        status = 200
        headers = {"content-type": "text/html"}
        def read(self, limit):
            assert limit == 1_000_001
            return b"x" * limit

    class FakeConnection:
        def __init__(self, *args, **kwargs):
            pass
        def request(self, *args, **kwargs):
            pass
        def getresponse(self):
            return FakeResponse()
        def close(self):
            pass

    monkeypatch.setattr(
        aarohi,
        "_public_http_addresses",
        lambda url: (aarohi.urlparse(url), ["93.184.216.34"]),
    )
    monkeypatch.setattr(aarohi, "_PinnedHTTPSConnection", FakeConnection)
    response = aarohi._pinned_http_request("https://example.com/", {})
    assert len(response["body"]) == 1_000_001
    with pytest.raises(ValueError, match="too large"):
        aarohi.fetch_public_website("https://example.com/")
