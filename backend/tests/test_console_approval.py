"""Console changes in enterprise workspaces need what chat needs: unlock (workforce) and a single-use passkey."""
import re

from fastapi.testclient import TestClient

from app import config as cfg
from app.main import create_app
from app.security.ratelimit import limiter
from tests.test_enterprise_workflow import PASSWORD, _post


def test_workforce_console_write_and_undo_need_unlock_and_passkey(tmp_path, monkeypatch):
    settings = cfg.Settings(_env_file=None, admin_password=PASSWORD, groq_api_key=None,
                            var_dir=tmp_path / "var", enterprise_workspaces=True)
    settings.var_dir.mkdir()
    monkeypatch.setattr(cfg, "get_settings", lambda: settings)
    limiter.reset()
    with TestClient(create_app(use_embeddings=False)) as client:
        client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
        ds = client.get("/api/datasources").json()[0]["id"]
        with client.websocket_connect(f"/ws/terminal?ds={ds}", headers={"Origin": "http://localhost:5173"}) as ws:
            def say(line=None):
                if line is not None:
                    ws.send_json({"type": "input", "data": line})
                text = ""
                while (frame := ws.receive_json())["type"] != "prompt":
                    text += frame["data"]
                return re.sub(r"\x1b\[[0-9;]*m", "", text)

            def apply():
                key = re.search(r"op_[A-Za-z0-9_-]+", say("passkey")).group(0)
                return say(key)

            read = "select status from access_requests where id=1;"
            write = "update access_requests set status='approved' where id=1;"
            say()
            assert "Unlock your employee agent" in say(write)
            path = f"/api/workspaces/{ds}"
            employee = _post(client, path + "/employee-passkey", {"employee_code": "EMP-000001"}).json()["passkey"]
            _post(client, path + "/unlock", {"passkey": employee})
            say(write)
            assert "Nothing was changed" in say("op_not-the-right-key")
            say(write)
            snapshot = re.search(r"Snapshot (\w+) taken", apply()).group(1)
            assert "approved" in say(read)
            assert "one-time passkey" in say(f"restore {snapshot}")
            assert f"Restored snapshot {snapshot}" in apply()
            assert "pending" in say(read)
    limiter.reset()
