"""Use the same local profile from the terminal and its optional PWA."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

from todo_cli.cli.tasks import main
from todo_cli.config import load_config
from todo_cli.domain import Project, Todo
from todo_cli.services.operation_history import OperationHistory
from todo_cli.storage import Storage
from todo_cli.web.server import app, get_todo_storage


@pytest.fixture
def shared_profile(isolated_cli_config):
    path = isolated_cli_config[0]
    storage = Storage(load_config(path))

    def run(*args):
        response = CliRunner().invoke(main, ["--config", str(path), *args])
        assert response.exit_code == 0, response.output
        return response.output

    app.dependency_overrides[get_todo_storage] = lambda: storage
    try:
        with TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 51000)) as client:
            yield run, client, storage
    finally:
        app.dependency_overrides.pop(get_todo_storage, None)


def test_web_task_ids_follow_cli_and_completion_is_consistent(shared_profile):
    run, client, _ = shared_profile
    run("quick", "Print", "-p", "press")
    created = client.post("/api/tasks", json={"title": "Plan", "project": "studio"})
    assert created.status_code == 200, created.text
    assert created.json()["id"] == "2"
    assert client.get("/api/tasks/2").json()["title"] == "Plan"
    updated = client.put("/api/tasks/2", json={"priority": "critical", "status": "completed"})
    assert updated.status_code == 200, updated.text
    task = json.loads(run("show", "2", "--json"))
    assert task["completed"] and task["completed_date"] and task["priority"] == "critical"
    reopened = client.put("/api/tasks/studio:2", json={"status": "in_progress"})
    assert reopened.status_code == 200 and reopened.json()["status"] == "in_progress"
    task = json.loads(run("show", "2", "--json"))
    assert not task["completed"] and task["completed_date"] is None
    assert len(client.get("/api/tasks", params={"status": "in_progress"}).json()) == 1
    assert client.delete("/api/tasks/2").status_code == 200
    assert [r["text"] for r in json.loads(run("list", "--json"))] == ["Print"]


def test_web_edit_keeps_other_contexts_and_completion_history(shared_profile):
    run, client, _ = shared_profile
    run("add", "Send proofs @home @work @phone")
    before = json.loads(run("show", "1", "--json"))
    assert before["context"] == ["home", "work", "phone"]
    edited = client.put("/api/tasks/1", json={"title": "Send final proofs", "context": "home"})
    assert edited.status_code == 200 and edited.json()["context"] == "home"
    assert json.loads(run("show", "1", "--json"))["context"] == before["context"]
    changed = client.put("/api/tasks/1", json={"context": "office", "status": "completed"})
    assert changed.json()["context"] == "office"
    finished = json.loads(run("show", "1", "--json"))
    assert finished["context"] == ["office", "work", "phone"] and finished["completed_date"]
    # The web dropdown can change the first context, even to one already present.
    client.put("/api/tasks/1", json={"context": "work", "status": "completed"})
    repeated = json.loads(run("show", "1", "--json"))
    assert repeated["completed_date"] == finished["completed_date"]
    assert repeated["context"] == ["work", "phone"]
    client.put("/api/tasks/1", json={"context": "", "status": "cancelled"})
    reopened = json.loads(run("show", "1", "--json"))
    assert reopened["context"] == ["phone"]
    assert reopened["status"] == "cancelled" and not reopened["completed"] and not reopened["completed_date"]


def test_shared_schedule_survives_legacy_web_edits_and_clear(shared_profile):
    run, client, storage = shared_profile
    run("add", "Plan tomorrow at 4 pm 30 minutes before")
    project, tasks, first = storage.find_task(1)
    first.custom_fields.update(zenOrder=-42, zenReminder="opaque-link")
    storage.save_project(project, tasks)
    info = client.get("/api/tasks/1").json()
    assert info["due_time"] == "16:00" and info["reminder_minutes"] == 30 and info["manual_order"] == -42
    assert "opaque-link" not in json.dumps(info)
    assert client.put("/api/tasks/1", json={"title": "Plan trip", "status": "blocked"}).status_code == 200
    updated = client.put("/api/tasks/1", json={"due_date": "2027-01-04"}).json()
    assert updated["due_time"] == "16:00" and updated["reminder_minutes"] == 30
    for bad in [{"due_time": "16:99"}, {"reminder_minutes": True}, {"reminder_minutes": 17},
                {"due_date": None, "due_time": "10:15"}]:
        assert client.put("/api/tasks/1", json=bad).status_code == 422
    assert client.get("/api/tasks/1").json() == updated
    assert client.put("/api/tasks/1", json={"reminder_minutes": None}).json()["reminder_minutes"] is None
    assert client.put("/api/tasks/1", json={"due_date": None}).json()["due_date"] is None
    stored = json.loads(run("show", "1", "--json"))
    assert stored["custom_fields"] == {"zenOrder": -42, "zenReminder": "opaque-link"}
    assert stored["status"] == "blocked"
    assert "due_time" not in client.put("/api/tasks/1", json={"due_date": "2027-01-05"}).json()
    created = client.post("/api/tasks", json={"title": "Tea", "due_time": "4 pm", "reminder_minutes": 1440})
    assert created.status_code == 200 and created.json()["due_time"] == "16:00"
    assert "16:00 · remind 1d" in run("--plain", "list", "--all")


def test_web_refuses_bad_input_and_ambiguous_id(shared_profile):
    run, client, storage = shared_profile
    for extra in ({"due_date": "oops"}, {"title": "Two\nlines"}, {"priority": "tiny"}):
        assert client.post("/api/tasks", json={"title": "X", **extra}).status_code == 422
    assert not json.loads(run("list", "--json"))
    for name in ("first", "second"):
        storage.save_project(Project(name=name), [Todo(id=1, text=name, project=name)])
    assert client.delete("/api/tasks/1").status_code == 409
    assert client.put("/api/tasks/1", json={"title": "ambiguous"}).status_code == 409
    assert client.get("/api/tasks/second:1").json()["title"] == "second"
    assert len(storage.get_all_todos()) == 2


def test_web_preserves_prerequisites_and_profile_defaults(shared_profile):
    run, client, _ = shared_profile
    run("quick", "One")
    created = client.post("/api/tasks", json={"title": "Two", "priority": "urgent"})
    assert created.status_code == 200 and created.json()["project"] == "inbox"
    assert created.json()["priority"] == "critical"
    run("dep", "add", "2", "1")
    assert client.get("/api/tasks/2").json()["dependencies"] == ["1"]
    assert client.delete("/api/tasks/1").status_code == 409
    assert len(json.loads(run("list", "--json"))) == 2


def test_web_reload_keeps_the_selected_profile(monkeypatch, isolated_cli_config):
    import importlib
    import os

    from todo_cli.config import Config
    from todo_cli.web import server

    config_path = isolated_cli_config[0]
    profile = load_config(config_path)
    monkeypatch.delenv("_TODO_CLI_WEB_CONFIG", raising=False)

    def start_in_fresh_process(target, **options):
        assert options["reload"]
        assert options.get("factory")
        assert all(Path(directory).is_dir() for directory in options["reload_dirs"])
        module, function = target.split(":")
        Config._instance = Config._path = None
        assert getattr(importlib.import_module(module), function)() is app
        assert server.get_todo_storage().config.data_dir == profile.data_dir

    monkeypatch.setattr(server.uvicorn, "run", start_in_fresh_process)
    server.start_server(debug=True)
    assert "_TODO_CLI_WEB_CONFIG" not in os.environ


@pytest.mark.parametrize("port", ["-1", "0", "65536"])
def test_web_rejects_invalid_ports_before_start(port, isolated_cli_config, monkeypatch):
    from todo_cli.web import server

    monkeypatch.setattr(server, "start_server", lambda **kwargs: pytest.fail("server should not start"))
    result = CliRunner().invoke(main, ["--config", str(isolated_cli_config[0]), "web", "start", "--port", port])
    assert result.exit_code == 2
    assert "--port" in result.stderr


def test_local_homepage_and_script_render_with_the_installed_templates(shared_profile):
    _, client, _ = shared_profile
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "app.js" in response.text
    script = client.get("/static/js/app.js")
    assert script.status_code == 200 and len(script.content) > 100


def test_web_requests_are_same_origin_and_private(shared_profile):
    _, client, _ = shared_profile
    assert client.get("/api/tasks").headers["cache-control"] == "no-store"
    assert client.get("/health").headers["cache-control"] == "no-store"
    assert client.get("/").headers["x-frame-options"] == "DENY"
    assert client.get("/api/tasks", headers={"Origin": "http://127.0.0.1:8000"}).status_code == 200
    assert client.get("/api/tasks", headers={"Origin": "https://example.org"}).status_code == 403
    assert client.get("/api/tasks", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200
    assert client.post("/api/backups", headers={"Origin": "null"}).status_code == 403
    assert client.get("/api/tasks", headers={"Host": "example.org"}).status_code == 403
    assert client.get("/api/backups").json() == []


def test_cli_and_local_web_use_only_the_selected_profile_for_backups(shared_profile):
    run, client, storage = shared_profile
    run("quick", "Pack the tripod", "-p", "outings")
    directory = storage.config.get_backup_path()
    first = client.post("/api/backups")
    assert first.status_code == 200
    filename = first.json()["filename"]
    assert (directory / filename).is_file()
    assert "Valid" in run("backup", "verify", filename)
    run("quick", "Charge battery", "-p", "outings")
    assert OperationHistory(storage.config).list_records()
    restored = client.post(f"/api/backups/{filename}/restore")
    assert restored.status_code == 200
    safety = restored.json()["safety_backup"]
    assert (directory / safety).is_file()
    assert "Charge battery" not in run("list")
    assert "Pack the tripod" in run("list")
    assert not OperationHistory(storage.config).list_records()
    assert {row["filename"] for row in client.get("/api/backups").json()} == {safety, filename}
    run("backup", "restore", safety, "--force")
    assert "Charge battery" in run("list")


def test_companion_board_and_auto_sync_stay_free_within_workspace(shared_profile, monkeypatch):
    run, client, storage = shared_profile
    run("quick", "Private work")
    storage.config.task_zen = True
    monkeypatch.setattr("todo_cli.access.in_icloud", lambda _: True)
    assert client.get("/api/tasks?board=true").status_code == 200
    assert client.get("/api/tasks").status_code == 200
    from todo_cli.core.errors import ValidationError

    def outside_test_folder(_):
        raise ValidationError("Outside the selected test folder")

    monkeypatch.setattr("todo_cli.access.check_workspace_path", outside_test_folder)
    for request in [client.get("/api/tasks"), client.post("/api/tasks", json={"title": "Changed"})]:
        assert request.status_code == 403 and "Private work" not in request.text
    assert [item.text for item in storage.get_all_todos()] == ["Private work"]


def test_local_web_cli_refuses_accidental_public_binding(shared_profile, monkeypatch):
    import todo_cli.web.server as server
    monkeypatch.setattr(server, "start_server", lambda **kw: pytest.fail("Allowed network exposure"))
    result = CliRunner().invoke(main, ["web", "start", "--host", "0.0.0.0"])
    assert result.exit_code != 0 and "--allow-lan" in result.output


@pytest.mark.parametrize("private", ["task_zen", "icloud"])
@pytest.mark.parametrize("address,peer", [
    ("192.0.2.10", "127.0.0.1"),
    ("127.0.0.1", "192.0.2.10"),
    ("192.0.2.10", "192.0.2.11"),
])
def test_private_workspace_stays_on_device_after_web_reload(shared_profile, monkeypatch, private, address, peer):
    """Exercise the ASGI boundary in memory. No real sockets or iCloud files."""
    from starlette.websockets import WebSocketDisconnect
    from todo_cli.web import server

    run, local, storage = shared_profile
    run("quick", "Sample draft")
    profile = storage.config
    monkeypatch.setattr(server, "get_config", lambda: profile)
    with TestClient(app, base_url=f"http://{address}:8000", client=(peer, 51000)) as other:
        # Standalone LAN sharing still works until the active profile changes.
        assert other.get("/api/tasks").status_code == 200
        with other.websocket_connect(f"ws://{address}:8000/ws/example") as stream:
            stream.send_json({"action": "ping"})
            assert stream.receive_json() == {"type": "pong"}
            if private == "task_zen":
                profile.task_zen = True
            else:
                monkeypatch.setattr("todo_cli.access.in_icloud", lambda _: True)
            stream.send_json({"action": "ping"})
            with pytest.raises(WebSocketDisconnect) as closed:
                stream.receive_json()
            assert closed.value.code == 1008
        for response in (other.get("/api/tasks"), other.post("/api/tasks", json={"title": "Wrong device"})):
            assert response.status_code == 403
            assert "Sample draft" not in response.text and str(profile.data_dir) not in response.text
        with pytest.raises(WebSocketDisconnect) as refused, other.websocket_connect(f"ws://{address}:8000/ws/example"):
            pytest.fail("A new connection should also be refused")
        assert refused.value.code == 1008
        assert local.get("/api/tasks").status_code == 200
        with local.websocket_connect("ws://127.0.0.1:8000/ws/example") as stream:
            stream.send_json({"action": "ping"})
            assert stream.receive_json() == {"type": "pong"}
        assert [item.text for item in storage.get_all_todos()] == ["Sample draft"]


def test_direct_web_start_keeps_the_private_profile_local(shared_profile, monkeypatch):
    from todo_cli.core.errors import ValidationError
    from todo_cli.web import server

    profile = shared_profile[2].config
    profile.task_zen = True
    monkeypatch.setattr(server, "get_config", lambda: profile)
    calls = []
    monkeypatch.setattr(server.uvicorn, "run", lambda *_, **kwargs: calls.append(kwargs["host"]))
    for host in ("localhost", "::1", "127.0.0.1"):
        server.start_server(host=host)
    for host in ("0.0.0.0", "::", "192.0.2.10"):
        with pytest.raises(ValidationError, match="localhost"):
            server.start_server(host=host)
    assert calls == ["localhost", "::1", "127.0.0.1"]


@pytest.mark.parametrize("delivery", ["user", "project"])
def test_server_updates_cannot_follow_a_remote_client_into_a_private_profile(shared_profile, monkeypatch, delivery):
    from starlette.websockets import WebSocketDisconnect
    from todo_cli.web import server

    profile = shared_profile[2].config
    monkeypatch.setattr(server, "get_config", lambda: profile)
    updates = server.realtime_manager
    with TestClient(app, client=("192.0.2.10", 51000)) as remote, remote.websocket_connect("/ws/example") as stream:
        stream.send_json({"action": "subscribe", "project_id": "garden"})
        assert stream.receive_json() == {"type": "subscribed", "project_id": "garden"}
        profile.task_zen = True
        # No incoming ping to trigger a new access check.
        if delivery == "user":
            remote.portal.call(updates.send_to_user, "example", "update", {"title": "Private"})
        else:
            remote.portal.call(updates.broadcast_to_project, "garden", "update", {"title": "Private"})
        with pytest.raises(WebSocketDisconnect) as closed:
            stream.receive_json()
        assert closed.value.code == 1008
    assert "garden" not in updates.project_subscribers


def test_local_workspace_rejects_unusable_subscriptions_without_losing_the_stream(shared_profile):
    with shared_profile[1].websocket_connect("ws://127.0.0.1:8000/ws/example") as stream:
        for action in ("subscribe", "unsubscribe"):
            for bad in (["garden"], {"garden": 1}, "bad\nname"):
                stream.send_json({"action": action, "project_id": bad})
        stream.send_json({"action": "subscribe", "project_id": "garden"})
        assert stream.receive_json() == {"type": "subscribed", "project_id": "garden"}
        stream.send_json({"action": "unsubscribe", "project_id": "garden"})
        assert stream.receive_json() == {"type": "unsubscribed", "project_id": "garden"}


def test_local_stream_accepts_project_numbers_and_ignores_binary_frames(shared_profile):
    with shared_profile[1].websocket_connect("ws://127.0.0.1:8000/ws/example") as stream:
        stream.send_bytes(b"bad frame")
        stream.send_text("{")
        stream.send_json({"action": "subscribe", "project_id": 21})
        stream.send_json({"action": "ping"})
        assert stream.receive_json() == {"type": "subscribed", "project_id": 21}
        assert stream.receive_json() == {"type": "pong"}


def test_private_workspace_handles_ipv6_and_does_not_trust_forwarding_headers(shared_profile, monkeypatch):
    from todo_cli.web import server
    profile = shared_profile[2].config
    profile.task_zen = True
    monkeypatch.setattr(server, "get_config", lambda: profile)
    with TestClient(app, base_url="http://[::1]:8000", client=("::1", 51000)) as local:
        assert local.get("/api/tasks").status_code == 200
    headers = {"Host": "localhost", "X-Forwarded-For": "127.0.0.1", "Origin": "http://localhost"}
    for peer in (None, ("192.0.2.7", 51000)):
        with TestClient(app, base_url="http://127.0.0.1:8000", client=peer) as other:
            assert other.get("/api/tasks", headers=headers).status_code == 403
