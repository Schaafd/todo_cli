"""Install, update and uninstall in a temporary uv tool directory and home."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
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
    for key in ("PYTHONPATH", "VIRTUAL_ENV", "_TODO_COMPLETE", "UV_PROJECT_ENVIRONMENT",
                "TODO_VOICE", "TASK_ZEN_VOICE_MODEL"):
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
    if "add_task" not in run(zen, "mcp", "--list-tools") or "add_task" in run(
        zen, "mcp", "--read-only", "--list-tools"
    ):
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
    if sys.version_info[:2] == (3, 12):
        # Exercise the optional native wheels on each OS without touching
        # a microphone, downloading a language model or needing PortAudio.
        python = tools / "todo-cli" / "bin" / "python"
        run(python, "-I", "-c", "import importlib.util as u; assert u.find_spec('vosk') is None")
        env["TODO_VOICE"] = "1"
        run(installer, "update")
        run(python, "-I", "-c", "import vosk, importlib.util as u; assert u.find_spec('sounddevice')")
        del env["TODO_VOICE"]
    run(installer, "update")
    if sys.version_info[:2] == (3, 12):
        run(python, "-I", "-c", "import importlib.util as u; assert u.find_spec('vosk') is None")
    if saved != run(exe, "list", "--json") or linked != json.loads(run(zen, "list", "--json")):
        raise SystemExit("Update changed task data.")
    # The public wheel must leave the separate native app and Keychain alone.
    native = subprocess.run(
        [zen, "spotlight", "install"], env=env, cwd=directory, timeout=30, capture_output=True, text=True
    )
    if native.returncode != 1 or "separate Mac companion" not in native.stderr or (home / "Applications").exists():
        raise SystemExit("Unexpected native installation from the public wheel.")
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
        verify(Path(temp).resolve())
