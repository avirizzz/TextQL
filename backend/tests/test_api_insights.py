from app.store import repo
from app.store.db import session_scope
from test_api_sql import post
from test_api_terminal import client, login  # noqa: F401


def test_prefs_memory_metrics_audit(client):
    login(client)
    prefs = client.get("/api/me/preferences").json()
    prefs["verbosity"] = "brief"
    put = client.put("/api/me/preferences", json=prefs, headers={"X-CSRF-Token": client.cookies["textql_csrf"]})
    assert put.status_code == 200 and client.get("/api/me/preferences").json()["verbosity"] == "brief"
    assert client.get("/api/me/memory").json() == []
    assert "runs" in client.get("/api/metrics/summary?hours=24").json()
    assert client.get("/api/audit/verify").json()["ok"] is True
    assert any(e["action"] == "me.preferences" for e in client.get("/api/audit").json())
    assert client.get("/api/evals/latest").status_code in (200, 404)


def test_feedback_only_for_own_runs_and_viewer_cannot_read_audit(client):
    login(client)
    me = client.get("/api/auth/me").json()["user"]
    with session_scope() as s:
        repo.create_user(s, "vera", "viewer-password-1", "viewer")
        run = repo.start_run(s, me["id"], "retail", "how many regions?", None, "11111111-1111-1111-1111-111111111111")
        repo.finish_run(s, run.id, status="completed", sql="SELECT COUNT(*) FROM regions")
    ok = post(client, "/api/runs/11111111-1111-1111-1111-111111111111/feedback", {"rating": "up"})
    assert ok.status_code == 204
    assert post(client, "/api/runs/22222222-2222-2222-2222-222222222222/feedback", {"rating": "up"}).status_code == 404
    assert len(client.get("/api/runs").json()) == 1
    client.post("/api/auth/logout", headers={"X-CSRF-Token": client.cookies["textql_csrf"]})
    r = client.post("/api/auth/login", json={"username": "vera", "password": "viewer-password-1"})
    assert r.status_code == 200
    assert client.get("/api/audit").status_code == 403
    assert client.get("/api/runs").json() == []


def test_upload_rejects_bad_types_and_imports_csv(client):
    login(client)
    h = {"X-CSRF-Token": client.cookies["textql_csrf"]}
    bad = client.post("/api/uploads", files={"file": ("x.exe", b"MZ....", "application/octet-stream")}, headers=h)
    assert bad.status_code in (400, 415)
    up = client.post("/api/uploads", files={"file": ("pets.csv", b"name,age\nrex,3\nfido,5\n", "text/csv")}, headers=h)
    assert up.status_code == 201, up.text
    sid = post(client, "/api/sandboxes", {"name": "pets box", "template": "blank"}).json()["id"]
    imp = post(client, f"/api/uploads/{up.json()['id']}/import", {"sandbox_id": sid, "table": "pets"})
    assert imp.status_code == 200 and imp.json()["rows"] == 2
