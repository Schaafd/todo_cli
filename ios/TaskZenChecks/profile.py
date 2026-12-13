"""Run the actual todo-zen bridge with a private, synthetic home directory."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

launcher = shutil.which("todo-zen")
assert launcher, "Install this checkout’s todo-zen entry point"
checker = Path(sys.argv[1])
assert shutil.which("todo"), "Install this checkout's CLI or run with uv run"


with tempfile.TemporaryDirectory() as temp:
    home = Path(temp).resolve()
    folder = home / "Sam's shared plans"
    source = home / ".todo"
    env = dict(
        os.environ, HOME=str(home), TASK_ZEN_DIR=str(folder), PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring"
    )

    def zen(*args, expect=True):
        process = subprocess.run([launcher, *args], env=env, capture_output=True, text=True, check=False)
        assert (process.returncode == 0) == expect, (args, process.stdout, process.stderr)
        return process.stdout

    zen("info", expect=False)
    assert not source.exists() and not folder.exists()
    zen("--init")
    zen("add", "Paint the stairs #studio @home tomorrow at 4 pm ~high")
    original = (folder / "projects" / "studio.md").read_bytes()
    assert not source.exists() and "Sam's shared plans" in zen("info")
    zen("--init", expect=False)
    zen("--config", "wrong.yaml", "info", expect=False)
    zen("backup", "create", "--name", "bridge")
    assert not (folder / "backups").exists() and not (folder / "config.yaml").exists()
    subprocess.run([checker, "--bridge", folder, home / "phone"], env=env, check=True)
    tasks = json.loads(zen("list", "--all", "--limit", "0", "--json"))
    assert len(tasks) == 2
    assert any(t["text"] == "Paint the stairs" and t["completed"] and t["context"] == ["home"] for t in tasks)
    assert any(t["text"] == "Hang art" and t["project"] == "gallery" and t["pinned"] for t in tasks)
    assert next(t["custom_fields"] for t in tasks if t["id"] == 2)["zenAlertMinutes"] == 30
    manual = json.loads(zen("list", "--all", "--sort", "manual", "--json"))
    assert [task["id"] for task in manual] == [2, 1]
    assert manual[0]["custom_fields"]["zenOrder"] == 0
    zen("edit", "2", "Hang the prints", "--at", "11:45", "--remind", "1d")
    subprocess.run([checker, "--bridge-return", folder, home / "phone"], env=env, check=True)

    async def check_assistant():
        server = StdioServerParameters(command=launcher, args=["mcp"], env=env)
        async with stdio_client(server) as (read, write), ClientSession(read, write) as client:
            await client.initialize()

            async def tool(name, **params):
                result = await client.call_tool(name, params)
                assert not result.isError, name
                assert "zenReminder" not in str(result.structuredContent)
                return result.structuredContent

            task = await tool("get_task", task_id=2)
            assert task["manual_order"] == 0 and task["text"] == "Hang the prints"
            await tool(
                "update_task",
                task_id=2,
                expected_modified=task["modified"],
                changes={"text": "Frame the prints", "due_time": "14:45", "reminder_minutes": 30},
            )
            process = await asyncio.create_subprocess_exec(
                checker, "--bridge-assistant", folder, home / "phone", env=env
            )
            assert await process.wait() == 0
            merged = await tool("get_task", task_id=2)
            assert merged["text"] == "Frame the prints" and merged["status"] == "completed"
            assert merged["due_time"] == "14:45" and merged["reminder_minutes"] == 30
            assert (await tool("list_tasks"))["total"] == 0
            assert (await tool("list_tasks", view="all"))["total"] == 2

    asyncio.run(check_assistant())
    assert json.loads(zen("list", "--all", "--project", "gallery", "--json"))[0]["custom_fields"]["zenReminder"] == "g1"
    print("MCP and a simulated Reminders completion merged. Search identity and the original link survived.")
    assert not source.exists()

    source.mkdir()
    (source / "projects").mkdir()
    (source / "projects" / "studio.md").write_bytes(original)
    (source / "do-not-copy").write_text("Private settings")
    zen("--copy-from", source, expect=False)
    assert (folder / "projects" / "studio.md").read_bytes() != original
    env["TASK_ZEN_DIR"] = str(home / "New")
    zen("--copy-from", source)
    assert (home / "New" / "projects" / "studio.md").read_bytes() == original
    assert not (home / "New" / "do-not-copy").exists()
    assert not json.loads(zen("list", "--json"))[0]["completed"]
    zen("done", "1")
    assert (source / "projects" / "studio.md").read_bytes() == original
    (home / "New" / "projects" / ".available.md.icloud").touch()
    zen("list", expect=False)
    print("todo-zen → Swift → todo-zen passed. Isolated profile, backup and copy guards verified.")
