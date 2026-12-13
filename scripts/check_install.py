"""Install, update and uninstall in a temporary uv tool directory and home."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from check_terminal import check

ROOT = Path(__file__).resolve().parents[1]


def verify(directory: Path) -> None:
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("Install uv first.")
    home, tools, bin_dir = directory / "home", directory / "tools", directory / "bin"
    home.mkdir()
    exe = bin_dir / "todo"
    zen = bin_dir / "todo-zen"
    shared = home / "Shared Space"
    installer = ROOT / "install.sh"
    env = {
        **os.environ,
        "HOME": str(home),
        "TASK_ZEN_DIR": str(shared),
        "UV_TOOL_DIR": str(tools),
        "UV_TOOL_BIN_DIR": str(bin_dir),
        "UV_CACHE_DIR": subprocess.check_output([uv, "cache", "dir"], text=True).strip(),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "PATH": os.pathsep.join((str(bin_dir), os.environ["PATH"])),
        "TODO_PYTHON": sys.executable,
        "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
    }
    for key in ("PYTHONPATH", "VIRTUAL_ENV", "_TODO_COMPLETE", "UV_PROJECT_ENVIRONMENT"):
        env.pop(key, None)

    def run(*args: str | Path) -> str:
        return subprocess.check_output(args, cwd=directory, env=env, timeout=180, text=True)

    # Fail closed if the active version of uv doesn't honor a sandbox path.
    for args, expected in (([], tools), (["--bin"], bin_dir)):
        if Path(run(uv, "tool", "dir", *args).strip()).resolve() != expected.resolve():
            raise SystemExit("uv is not using the temporary tool directories.")
    print(run(installer), end="")
    if str(exe) not in run(installer, "status"):
        raise SystemExit("Installation did not report the expected executable.")
    run(zen, "--init")
    server = json.loads(run(zen, "mcp", "--read-only", "--print-config"))["mcpServers"]["task-zen"]
    if server != {"command": str(zen), "args": ["mcp", "--read-only"], "env": {"TASK_ZEN_DIR": str(shared)}}:
        raise SystemExit("The MCP profile lost its selected directory or command.")
    if "add_task" not in run(zen, "mcp", "--list-tools") or "add_task" in run(zen, "mcp", "--read-only", "--list-tools"):
        raise SystemExit("Unexpected MCP access mode.")
    if "install" not in run(zen, "spotlight", "--help"):
        raise SystemExit("Missing Spotlight commands.")
    run(zen, "add", "Pay all my bills tomorrow at 4 pm", "-p", "trial")
    linked = json.loads(run(zen, "list", "--json"))
    if linked[0]["custom_fields"] != {"zenDueTime": "16:00", "zenAlertMinutes": 0} or (home / ".todo").exists():
        raise SystemExit("Installed todo-zen did not isolate its workspace or parse the alert.")
    run(exe, "quick", "Check [proofs]", "-p", "press", "--tag", "review")
    data = home / ".todo"
    saved = run(exe, "list", "--json")
    rows = json.loads(saved)
    if len(rows) != 1 or rows[0]["text"] != "Check [proofs]" or rows[0]["tags"] != ["review"]:
        raise SystemExit("Could not read the task created with the installed tool.")
    project = data / "projects" / "press.md"
    original = {f: f.read_bytes() for f in (project, data / "config.yaml")}
    run(installer, "update")
    if saved != run(exe, "list", "--json") or linked != json.loads(run(zen, "list", "--json")):
        raise SystemExit("Update changed task data.")
    if sys.platform == "darwin":
        app = home / "Applications" / "Task Zen Search.app"
        run(zen, "spotlight", "install")
        if not app.is_dir() or "Spotlight off" not in run(zen, "spotlight", "status"):
            raise SystemExit("Expected a private Mac companion with task indexing off.")
        try:
            # This additional check publishes only this temporary profile's
            # synthetic titles to the local index, then removes them.
            if os.environ.get("TASK_ZEN_TEST_INDEX") == "1":
                def expect_count(number: int) -> None:
                    for _ in range(15):
                        if run(app / "Contents/MacOS/TaskZenSearch", "--count").strip() == str(number):
                            return
                        time.sleep(0.5)
                    raise SystemExit(f"Expected {number} synthetic Spotlight results.")

                run(zen, "spotlight", "enable")
                expect_count(1)
                run(zen, "add", "Practice Spotlight #garden")
                run(zen, "spotlight", "refresh")
                expect_count(2)
                run(zen, "done", "2")
                run(zen, "spotlight", "refresh")
                expect_count(1)
                run(zen, "spotlight", "disable")
                expect_count(0)
                print("Core Spotlight added, refreshed and removed synthetic titles.")
        finally:
            run(zen, "spotlight", "uninstall")
        if app.exists() or not (shared / "projects/trial.md").exists():
            raise SystemExit("Check the Mac companion uninstall.")
    run(exe, "completion", "install", "--shell", "zsh")
    run(exe, "completion", "uninstall", "--shell", "zsh")
    terminal_home = directory / "terminal"
    terminal_home.mkdir()
    check(str(exe), terminal_home)
    run(installer, "uninstall")
    if zen.exists() or zen.is_symlink() or not (shared / "projects/trial.md").is_file():
        raise SystemExit("Uninstall left todo-zen or removed the shared project.")
    if exe.exists() or exe.is_symlink() or any(f.read_bytes() != before for f, before in original.items()):
        raise SystemExit("Uninstall left an executable or changed user files.")
    print("Install, update, completion and uninstall passed. Project and config bytes are unchanged.")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="todo lifecycle ") as temp:
        verify(Path(temp))
