from test_api_terminal import ORIGIN, client, login  # noqa: F401 (client is a fixture)


def post(client, path, body):
    return client.post(path, json=body, headers={**ORIGIN, "X-CSRF-Token": client.cookies["textql_csrf"]})


def make_sandbox(client):
    r = post(client, "/api/sandboxes", {"name": "scratch", "template": "starter"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_read_validate_plan_and_primary_write_refused(client):
    login(client)
    ok = post(client, "/api/sql/run", {"datasource_id": "retail", "sql": "SELECT region_id, name FROM regions"})
    assert ok.status_code == 200 and ok.json()["result"]["row_count"] > 0
    assert post(client, "/api/sql/validate", {"datasource_id": "retail", "sql": "SELECT * FROM nope"}).json()["ok"] is False
    assert post(client, "/api/sql/plan", {"datasource_id": "retail", "sql": "SELECT * FROM regions"}).json()["steps"]
    assert post(client, "/api/sql/run", {"datasource_id": "retail", "sql": "DELETE FROM regions"}).status_code == 403
    assert post(client, "/api/sql/run", {"datasource_id": "retail", "sql": "DROP TABLE regions"}).status_code == 403


def test_sandbox_write_needs_single_use_approval(client):
    login(client)
    sid = make_sandbox(client)
    sql = "UPDATE stores SET city = 'Testville' WHERE store_id = 1"
    first = post(client, "/api/sql/run", {"datasource_id": sid, "sql": sql})
    assert first.status_code == 409 and first.json()["needs_approval"]
    token = first.json()["approval_token"]
    # a token only works for the exact statement it was issued for
    other = post(client, "/api/sql/run", {"datasource_id": sid, "sql": sql + " ", "approval_token": token})
    assert other.status_code in (403, 409)
    token = post(client, "/api/sql/run", {"datasource_id": sid, "sql": sql}).json()["approval_token"]
    done = post(client, "/api/sql/run", {"datasource_id": sid, "sql": sql, "approval_token": token})
    assert done.status_code == 200 and done.json()["write"]["rows_affected"] == 1
    replay = post(client, "/api/sql/run", {"datasource_id": sid, "sql": sql, "approval_token": token})
    assert replay.status_code == 403
    got = post(client, "/api/sql/run", {"datasource_id": sid, "sql": "SELECT city FROM stores WHERE store_id = 1"})
    assert got.json()["result"]["rows"] == [["Testville"]]


def test_transpile_and_unauthenticated(client):
    out = client.post("/api/sql/validate", json={"datasource_id": "retail", "sql": "SELECT 1"}, headers=ORIGIN)
    assert out.status_code == 401
    login(client)
    t = post(client, "/api/sql/transpile", {"sql": "SELECT date('now')", "source": "sqlite", "target": "postgres"})
    assert t.status_code == 200 and t.json()["ok"]
    assert post(client, "/api/sql/fix", {"datasource_id": "retail", "sql": "SELECT 1", "error": "x"}).status_code == 503


def test_create_empty_workspace(client):
    login(client)
    r = post(client, "/api/workspaces", {"name": "Greenleaf Clinic"})
    assert r.status_code == 201 and r.json()["tables"] == 0
    assert r.json()["id"] in {d["id"] for d in client.get("/api/datasources").json()}
    assert post(client, "/api/workspaces", {"name": "../etc"}).status_code == 422
