"""Exercise the recording workspaces with the production sandbox installer."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from app.config import REPO_DIR
from app.db.sandbox import SandboxManager

TEMPLATES = REPO_DIR / "data" / "templates"


@pytest.fixture
def sandbox_database(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[sqlite3.Connection]:
    template = request.param
    manager = SandboxManager(tmp_path, TEMPLATES)
    sandbox = manager.create("operator", template, template)
    with closing(sqlite3.connect(manager.db_path(sandbox.id))) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        yield db


@pytest.mark.parametrize("sandbox_database", ["workforce"], indirect=True)
def test_workforce_profiles_and_playable_review(sandbox_database: sqlite3.Connection) -> None:
    db = sandbox_database
    assert db.execute("SELECT count(*) FROM employees").fetchone() == (2400,)
    assert db.execute("SELECT count(*) FROM employee_agents").fetchone() == (2400,)
    assert db.execute(
        """SELECT e.employee_code, a.id, a.status
        FROM employees AS e JOIN employee_agents AS a ON a.employee_id = e.id
        WHERE e.id = 1"""
    ).fetchone() == ("EMP-000001", "agent-000001", "active")
    assert db.execute("SELECT count(*) FROM employee_agent_passkeys").fetchone() == (0,)
    assert db.execute("SELECT count(*) FROM critical_action_approvals").fetchone() == (0,)
    assert db.execute(
        """SELECT a.status, s.sensitivity FROM access_requests AS a
        JOIN access_systems AS s ON s.id = a.system_id WHERE a.request_code = 'AR-000001'"""
    ).fetchone() == ("pending", "critical")
    assert db.execute(
        """SELECT hr.assigned_to, task.status FROM hr_cases AS hr
        JOIN workflow_tasks AS task ON task.case_id = hr.id WHERE hr.case_code = 'HR-000001'"""
    ).fetchone() == (None, "queued")
    assert db.execute(
        "SELECT count(*) FROM leave_requests WHERE start_date > end_date OR start_date < requested_at"
    ).fetchone() == (0,)


@pytest.mark.parametrize("sandbox_database", ["client_ops"], indirect=True)
def test_client_estate_and_playable_incident(sandbox_database: sqlite3.Connection) -> None:
    db = sandbox_database
    assert db.execute("SELECT count(*) FROM managed_assets").fetchone() == (11520,)
    assert db.execute("SELECT count(*) FROM service_measurements").fetchone() == (32256,)
    assert db.execute(
        """SELECT c.name, i.severity, i.owner_team, i.status, o.assigned_to, o.due_at
        FROM clients AS c JOIN incidents AS i ON i.client_id = c.id
        JOIN work_orders AS o ON o.incident_id = i.id WHERE o.order_code = 'WO-000001'"""
    ).fetchone() == ("Harborline Logistics", "critical", None, "open", None, "2026-12-12 10:00:00")
    assert db.execute(
        """SELECT count(*) FROM service_measurements AS m JOIN client_sites AS p ON p.id = m.site_id
        WHERE p.client_id = 1 AND m.service_id = 1 AND m.uptime_basis_points < 9950"""
    ).fetchone() == (18,)
    assert db.execute(
        """SELECT s.response_minutes, s.recovery_minutes FROM sla_targets AS s
        JOIN contracts AS c ON c.id = s.contract_id
        JOIN incidents AS i ON i.client_id = c.client_id AND i.service_id = c.service_id AND i.severity = s.severity
        WHERE i.incident_code = 'INC-000001'"""
    ).fetchone() == (15, 120)
