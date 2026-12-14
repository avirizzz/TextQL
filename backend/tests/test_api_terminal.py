import re
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import config as cfg
from app.api import terminal
from app.main import create_app
from app.security.audit import list_audit
from app.security.ratelimit import limiter
from app.store.db import session_scope
from app.store.repo import create_user, update_user

ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "isolated-test-password"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    settings = cfg.Settings(_env_file=None, admin_password=PASSWORD, groq_api_key=None,
                            var_dir=tmp_path / "var", cookie_secure=False, max_upload_mb=1, enterprise_workspaces=False)
    for path in (settings.var_dir, settings.sandboxes_dir, settings.uploads_dir):
        path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(cfg, "get_settings", lambda: settings)
    limiter.reset()
    with TestClient(create_app(use_embeddings=False)) as test:
        yield test
    limiter.reset()


def login(client, name="admin"):
    response = client.post("/api/auth/login", json={"username": name, "password": PASSWORD})
    assert response.status_code == 200, response.text
    assert client.get("/api/auth/me").json()["user"]["username"] == name


def read_prompt(ws):
    output = []
    while True:
        message = ws.receive_json()
        if message["type"] == "prompt":
            return ANSI.sub("", "".join(output)), message.get("datasource")
        assert message["type"] == "output"
        output.append(message["data"])


def command(ws, line):
    ws.send_json({"type": "input", "data": line})
    return read_prompt(ws)


def test_login_and_shell_switch_datasources(client):
    assert client.get("/api/health").json()["llm"] is False
    login(client)
    with client.websocket_connect("/ws/terminal?ds=retail", headers=ORIGIN) as ws:
        banner, datasource = read_prompt(ws)
        assert "TextQL database console" in banner and datasource == "retail"
        ws.send_json({"type": "ping"})
        output, datasource = command(ws, "select name from regions order by name;")
        assert "North" in output and "(4 rows)" in output and datasource == "retail"
        assert "AI is unavailable" in command(ws, "ask how many regions?")[0]
        assert "read-only primary" in command(ws, "delete from regions;")[0]
        assert command(ws, "exit")[1] is None
        assert command(ws, "ssh admin@school")[1] == "school"
        assert command(ws, "exit")[1] is None
        ws.send_json({"type": "input", "data": "exit"})
        assert ws.receive_json()["type"] == "output"
        assert ws.receive_json() == {"type": "exit"}
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1000


def test_socket_requires_cookie_trusted_origin_and_terminal_role(client):
    with pytest.raises(WebSocketDisconnect) as anonymous, client.websocket_connect("/ws/terminal", headers=ORIGIN) as ws:
        ws.receive_json()
    assert anonymous.value.code == 4401
    with session_scope() as db:
        create_user(db, "reader", PASSWORD, role="viewer")
    login(client, "reader")
    with (pytest.raises(WebSocketDisconnect) as foreign,
          client.websocket_connect("/ws/terminal", headers={"Origin": "https://untrusted.example"})):
        pass
    assert foreign.value.code == 1008
    with (pytest.raises(WebSocketDisconnect) as viewer,
          client.websocket_connect("/ws/terminal?ds=retail", headers=ORIGIN) as ws):
        ws.receive_json()
    assert viewer.value.code == 4403


def test_sandbox_requires_explicit_confirmation_and_audits_the_write(client):
    login(client)
    created = client.post("/api/sandboxes", json={"name": "terminal-test", "template": "starter"},
                          headers={"X-CSRF-Token": client.cookies["textql_csrf"]})
    assert created.status_code == 201, created.text
    ds_id = created.json()["id"]
    sql = "create table terminal_check (id integer);"
    with client.websocket_connect(f"/ws/terminal?ds={ds_id}", headers=ORIGIN) as ws:
        assert read_prompt(ws)[1] == ds_id
        assert "Type 'yes'" in command(ws, sql)[0]
        assert "Cancelled" in command(ws, "no")[0]
        assert "terminal_check" not in command(ws, ".tables")[0]
        assert "Type 'yes'" in command(ws, sql)[0]
        assert "Snapshot" in command(ws, "yes")[0]
        assert "terminal_check" in command(ws, ".tables")[0]
    with session_scope() as db:
        audit = list_audit(db, action="shell.write_applied")
        assert audit and audit[0].target == ds_id
        assert "sql" not in audit[0].detail


def test_role_changes_drop_an_open_terminal_and_tagged_results_are_masked(client):
    with session_scope() as db:
        analyst = create_user(db, "analyst", PASSWORD, role="analyst")
    login(client, "analyst")
    with client.websocket_connect("/ws/terminal?ds=retail", headers=ORIGIN) as ws:
        read_prompt(ws)
        output, _ = command(ws, "select full_name from customers limit 1;")
        assert "***" in output
        with session_scope() as db:
            update_user(db, analyst.id, role="viewer")
        with pytest.raises(WebSocketDisconnect) as closed:
            command(ws, ".tables")
        assert closed.value.code == 4403


@pytest.mark.parametrize(("data", "code"), [("not json", 1008), ("x" * (32 * 1024 + 1), 1009)])
def test_malformed_or_oversized_terminal_frames_are_closed(client, data, code):
    login(client)
    with client.websocket_connect("/ws/terminal", headers=ORIGIN) as ws:
        assert read_prompt(ws)[1] is None
        ws.send_text(data)
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == code


def test_idle_terminal_closes_even_with_keepalive(client, monkeypatch):
    monkeypatch.setattr(terminal, "IDLE_SECONDS", 0.05)
    login(client)
    with client.websocket_connect("/ws/terminal", headers=ORIGIN) as ws:
        read_prompt(ws)
        ws.send_json({"type": "ping"})
        assert "inactivity" in ws.receive_json()["data"]
        assert ws.receive_json() == {"type": "exit"}


def test_terminal_limits_messages_per_connection(client, monkeypatch):
    monkeypatch.setattr(terminal, "MAX_FRAMES", 2)
    login(client)
    with client.websocket_connect("/ws/terminal", headers=ORIGIN) as ws:
        read_prompt(ws)
        command(ws, "whoami")
        command(ws, "whoami")
        with pytest.raises(WebSocketDisconnect) as closed:
            command(ws, "whoami")
        assert closed.value.code == 1008


def test_request_body_limit_applies_with_and_without_content_length(client):
    body = b"x" * (2 * 1024 * 1024)
    for content in (body, iter([body[:1024], body[1024:]])):
        response = client.post("/api/auth/login", content=content, headers={"Content-Type": "application/json"})
        assert response.status_code == 413
