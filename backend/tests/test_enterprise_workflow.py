import json
import re

from fastapi.testclient import TestClient

from app import config as cfg
from app.main import create_app
from app.security.ratelimit import limiter
from app.store.db import session_scope
from app.workspaces.models import ActionApproval

PASSWORD = "workspace-test-password"


def _post(client, path, body=None):
    return client.post(path, json=body or {}, headers={"X-CSRF-Token": client.cookies["textql_csrf"]})


def _events(response):
    assert response.status_code == 200, response.text
    kind = None
    events = []
    for line in response.text.splitlines():
        if line.startswith("event: "):
            kind = line[7:]
        elif line.startswith("data: "):
            events.append({"type": kind, "data": json.loads(line[6:])})
    return events


def test_enterprise_workspace_access_and_single_use_approval(tmp_path, monkeypatch):
    settings = cfg.Settings(_env_file=None, admin_password=PASSWORD, groq_api_key=None,
                            var_dir=tmp_path / "var", enterprise_workspaces=True)
    settings.var_dir.mkdir()
    monkeypatch.setattr(cfg, "get_settings", lambda: settings)
    limiter.reset()
    try:
        with TestClient(create_app(use_embeddings=False)) as client:
            assert client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD}).status_code == 200
            sources = client.get("/api/datasources").json()
            assert [d["workspace_profile"] for d in sources] == ["workforce", "client_ops"]
            workforce, operations = [ds["id"] for ds in sources]
            assert len(client.get("/api/sandboxes").json()) == 2
            with client.websocket_connect(f"/ws/terminal?ds={operations}", headers={"Origin": "http://localhost:5173"}) as ws:
                assert "Client Operations" in ws.receive_json()["data"]
                assert ws.receive_json()["datasource"] == operations
                ws.send_json({"type": "input", "data": "select count(*) as total from work_orders;"})
                found = False
                while (frame := ws.receive_json())["type"] != "prompt":
                    if "total" in frame["data"]:
                        found = True
                assert found and frame["datasource"] == operations
                ws.send_json({"type": "input", "data": "update work_orders set assigned_to=1 where id=1;"})
                def until_prompt():
                    text = ""
                    while (frame := ws.receive_json())["type"] != "prompt":
                        text += frame["data"]
                    return text
                assert "one-time passkey" in until_prompt()  # enterprise changes need the same passkey as chat
                ws.send_json({"type": "input", "data": "no"})
                assert "Nothing was changed" in until_prompt()
                ws.send_json({"type": "input", "data": "update work_orders set assigned_to=1 where id=1;"})
                until_prompt()
                ws.send_json({"type": "input", "data": "yes"})  # a bare yes is no longer enough
                assert "Nothing was changed" in until_prompt()
                ws.send_json({"type": "input", "data": "update work_orders set assigned_to=1 where id=1;"})
                until_prompt()
                ws.send_json({"type": "input", "data": "passkey"})
                key = re.search(r"op_[A-Za-z0-9_-]+", until_prompt()).group(0)
                ws.send_json({"type": "input", "data": key})
                assert "1 row(s) affected" in until_prompt()
                ws.send_json({"type": "input", "data": "delete from employee_agent_passkeys;"})
                assert "security tables" in until_prompt()
            assert _post(client, "/api/sandboxes", {"template": "starter", "name": "Old"}).status_code == 409
            path = f"/api/workspaces/{workforce}"
            thread = _post(client, "/api/threads", {"datasource_id": workforce}).json()["id"]
            endpoint = f"/api/threads/{thread}"
            sql = "sql: UPDATE access_requests SET status = 'approved' WHERE id = 1 AND status = 'pending'"
            assert _post(client, f"{endpoint}/messages", {"message": sql}).status_code == 403
            key = _post(client, path + "/employee-passkey", {"employee_code": "EMP-000001"}).json()["passkey"]
            assert _post(client, path + "/unlock", {"passkey": "invalid-test-value"}).status_code == 403
            assert _post(client, path + "/unlock", {"passkey": key}).json()["agent_id"] == "agent-000001"
            events = _events(_post(client, f"{endpoint}/messages", {"message": sql}))
            approval = next(event["data"] for event in events if event["type"] == "interrupt")
            action = approval["action_id"]
            token_url = f"/api/workspace-actions/{action}/passkey"
            action_key = _post(client, token_url).json()["passkey"]
            invalid = _events(_post(client, f"{endpoint}/resume", {"payload": {"approved": True, "passkey": key}}))
            assert any(event["type"] == "interrupt" for event in invalid)
            success = _events(_post(client, f"{endpoint}/resume", {"payload": {
                "approved": True, "passkey": action_key,
            }}))
            assert any(event["type"] == "answer" and "1 row affected" in event["data"]["text"] for event in success)
            assert _post(client, token_url).status_code == 409
            assert action_key not in json.dumps(client.get(endpoint).json())
            state = client.app.state.container
            owner = state.sandboxes.list("admin")[0].owner
            from app.core.types import UserCtx

            user = UserCtx(id=1, username=owner, role="admin")
            with state.registry.engine(workforce, user).connect() as db:
                assert db.exec_driver_sql("SELECT status FROM access_requests WHERE id=1").scalar() == "approved"
                status, fp = db.exec_driver_sql(
                    "SELECT status, key_fingerprint FROM critical_action_approvals WHERE id=?", (action,),
                ).one()
                assert status == "applied" and fp != action_key
            with session_scope() as db:
                entry = db.get(ActionApproval, action)
                assert entry.status == "applied" and entry.key_digest is None
            client_thread = _post(client, "/api/threads", {"datasource_id": operations}).json()["id"]
            endpoint = f"/api/threads/{client_thread}"
            events = _events(_post(client, f"{endpoint}/messages", {
                "message": "terminal: UPDATE work_orders SET assigned_to=1, status='queued' WHERE id=1 AND status='open'",
            }))
            approval = next(event["data"] for event in events if event["type"] == "interrupt")
            assert approval["channel"] == "terminal"
            action_key = _post(client, f"/api/workspace-actions/{approval['action_id']}/passkey").json()["passkey"]
            verified = _events(_post(client, f"{endpoint}/resume", {"payload": {"approved": True, "passkey": action_key}}))
            assert any(event["type"] == "shell" and "1 row affected" in event["data"]["output"] for event in verified)
    finally:
        limiter.reset()
