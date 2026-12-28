"""The real SSH door: TextQL login only, the database console only, nothing else."""
import socket
from types import SimpleNamespace

import asyncssh
import pytest

from app.bootstrap import build_container
from app.config import Settings
from app.sshd.server import start_ssh
from app.store import repo
from app.store.db import session_scope

PASSWORD = "console-test-password"


@pytest.fixture
async def door(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    s = Settings(_env_file=None, groq_api_key=None, var_dir=tmp_path / "var", ssh_port=port)
    for folder in (s.var_dir, s.sandboxes_dir):
        folder.mkdir(parents=True, exist_ok=True)
    c = build_container(s, use_embeddings=False)
    with session_scope() as db:
        repo.create_user(db, "sam", PASSWORD, "analyst")
        repo.create_user(db, "vic", PASSWORD, "viewer")
    sandbox = c.sandboxes.create("sam", "shop", "starter")
    acceptor = await start_ssh(SimpleNamespace(container=c, agent=None, terminal_counts={}), s)
    yield port, sandbox.id, s
    acceptor.close()
    await acceptor.wait_closed()


def connect(port, user="sam", password=PASSWORD):
    return asyncssh.connect("127.0.0.1", port, username=user, password=password, known_hosts=None,
                            client_keys=None, config=None, agent_path=None)


async def test_console_runs_sql_and_confirms_writes(door):
    port, _, settings = door
    async with connect(port) as conn:
        done = await conn.run(input="ssh sam@shop\nselect count(*) as n from customers;\n"
                                    "delete from customers where id = -1;\nno\nexit\nexit\n")
    assert "TextQL shell" in done.stdout and "(1 row)" in done.stdout and "Nothing was changed" in done.stdout
    assert (settings.var_dir / "ssh_host_ed25519").stat().st_mode & 0o777 == 0o600


async def test_bad_password_and_viewer_are_refused(door):
    port, _, _ = door
    for user, password in (("sam", "wrong-password"), ("vic", PASSWORD), ("nobody", PASSWORD)):
        with pytest.raises(asyncssh.PermissionDenied):
            async with connect(port, user, password):
                pass


async def test_repeated_failures_lock_the_name(door):
    port, _, _ = door
    for _ in range(5):
        with pytest.raises(asyncssh.PermissionDenied):
            async with connect(port, "sam", "wrong-password"):
                pass
    with pytest.raises(asyncssh.PermissionDenied):
        async with connect(port):
            pass


async def test_no_commands_files_or_forwarding(door):
    port, _, _ = door
    async with connect(port) as conn:
        result = await conn.run("cat /etc/passwd")
        assert result.exit_status == 1 and "console only" in result.stderr and "root:" not in result.stdout
        with pytest.raises(asyncssh.ChannelOpenError):
            await conn.open_connection("127.0.0.1", port)
        with pytest.raises(asyncssh.ChannelListenError):
            await conn.forward_remote_port("127.0.0.1", 0, "127.0.0.1", port)
        with pytest.raises((asyncssh.ChannelOpenError, asyncssh.SFTPError)):
            await conn.start_sftp_client()
