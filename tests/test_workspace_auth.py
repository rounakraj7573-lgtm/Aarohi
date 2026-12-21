"""Authentication regression tests for private workspace identity access."""
import pytest
from fastapi import HTTPException
from starlette.requests import Request

import app


def make_request(workspace_id=""):
    headers = []
    if workspace_id is not None:
        headers.append((b"x-aarohi-workspace-id", workspace_id.encode("ascii")))
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers})


def test_private_workspace_identity_authorizes_without_shared_access_code(monkeypatch):
    monkeypatch.delenv("AAROHI_ACCESS_CODE", raising=False)
    app.require_access(make_request("0123456789abcdef0123456789abcdef"))


@pytest.mark.parametrize("workspace_id", ["", "short", "not valid id", "a" * 81])
def test_invalid_workspace_identity_is_rejected(workspace_id):
    with pytest.raises(HTTPException) as error:
        app.require_access(make_request(workspace_id))
    assert error.value.status_code == 401
