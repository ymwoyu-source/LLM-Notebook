import pytest

pytestmark = pytest.mark.slow


def _make_nb(client, auth_headers):
    nb = client.post(
        "/api/notebooks",
        headers=auth_headers,
        json={"title": "kernel-test", "content": {"cells": [{"cell_type": "code", "source": ""}]}},
    )
    return nb.json()["data"]["id"]


def _exec(client, auth_headers, nb_id, source, **kwargs):
    payload = {"index": 0, "source": source}
    payload.update(kwargs)
    resp = client.post(
        f"/api/notebooks/{nb_id}/execute", headers=auth_headers, json=payload
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def test_execute_basic(client, auth_headers):
    nb_id = _make_nb(client, auth_headers)
    try:
        result = _exec(client, auth_headers, nb_id, "print(1 + 1)")
        assert result["status"] == "ok"
        texts = [o.get("text", "") for o in result["outputs"] if o.get("output_type") == "stream"]
        assert any("2" in t for t in texts)
    finally:
        client.delete(f"/api/notebooks/{nb_id}", headers=auth_headers)


def test_variable_shared(client, auth_headers):
    nb_id = _make_nb(client, auth_headers)
    try:
        _exec(client, auth_headers, nb_id, "x = 42")
        result = _exec(client, auth_headers, nb_id, "print(x)")
        texts = [o.get("text", "") for o in result["outputs"] if o.get("output_type") == "stream"]
        assert any("42" in t for t in texts)
    finally:
        client.delete(f"/api/notebooks/{nb_id}", headers=auth_headers)


def test_execute_error(client, auth_headers):
    nb_id = _make_nb(client, auth_headers)
    try:
        result = _exec(client, auth_headers, nb_id, "1 / 0")
        assert result["status"] == "error"
        assert result["outputs"]
        assert any(o.get("output_type") == "error" for o in result["outputs"])
    finally:
        client.delete(f"/api/notebooks/{nb_id}", headers=auth_headers)


def test_execute_timeout(client, auth_headers):
    nb_id = _make_nb(client, auth_headers)
    try:
        result = _exec(client, auth_headers, nb_id, "import time\nwhile True:\n    pass", timeout=2)
        assert result["status"] in ("timeout", "error")
    finally:
        client.delete(f"/api/notebooks/{nb_id}", headers=auth_headers)


def test_kernel_status_and_restart(client, auth_headers):
    nb_id = _make_nb(client, auth_headers)
    try:
        status = client.get(f"/api/notebooks/{nb_id}/kernel/status")
        assert status.status_code == 200
        _exec(client, auth_headers, nb_id, "1")
        restart = client.post(f"/api/notebooks/{nb_id}/kernel/restart", headers=auth_headers)
        assert restart.status_code == 200
        assert restart.json()["data"]["state"] == "idle"
    finally:
        client.delete(f"/api/notebooks/{nb_id}", headers=auth_headers)
