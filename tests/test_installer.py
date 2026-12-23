"""Installer behavior without a network connection, credentials or real tool state."""

import io
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="the sh installer targets POSIX hosts")
INSTALL = Path(__file__).resolve().parents[1] / "install.sh"


def executable(path, body):
    path.write_text("#!/bin/sh\nset -eu\n" + body)
    path.chmod(0o755)


@pytest.fixture
def sandbox(tmp_path):
    base = tmp_path / "fake user"
    commands, temp, tools, local = [base / name for name in ("commands", "temporary", "tools", "bin")]
    for directory in (commands, temp, tools, local):
        directory.mkdir(parents=True)
    for name in (
        "awk",
        "cat",
        "chmod",
        "cp",
        "dirname",
        "gzip",
        "ln",
        "mkdir",
        "mktemp",
        "readlink",
        "rm",
        "sed",
        "sha256sum",
        "shasum",
        "tar",
        "uname",
    ):
        if target := shutil.which(name):
            (commands / name).symlink_to(target)
    with tarfile.open(base / "archive.tgz", "w:gz") as archive:
        for file in ("pyproject.toml", "uv.lock", "src/todo_cli/__init__.py"):
            entry = tarfile.TarInfo("todo_cli-master/" + file)
            data = b"repository checkout\n"
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))

    executable(
        commands / "curl",
        """
echo curl >> "$HOME/actions"
echo "$*" >> "$HOME/requests"
while [ "$#" -gt 0 ]; do
    case "$1" in
        -o|--output) file=$2; shift ;;
        https://*) url=$1 ;;
    esac
    shift
done
case "$url" in
    https://codeload.github.com/Schaafd/todo_cli/tar.gz/refs/heads/master)
        if { [ -f "$HOME/timeout" ] && [ ! -f "$HOME/attempted" ]; } || [ -f "$HOME/timeout-always" ]; then
            printf 'first request' > "$HOME/attempted"
            printf 'incomplete' > "$file"
            exit 28
        fi
        cp "$HOME/archive.tgz" "$file" ;;
    https://github.com/astral-sh/uv/releases/download/*)
        printf 'bad download' > "$file" ;;
    *) exit 45 ;;
esac
""",
    )
    executable(
        commands / "uv",
        """
case "$1 $2" in
    "tool dir")
        if [ "${3-}" = "--bin" ]; then echo "$UV_TOOL_BIN_DIR"; else echo "$UV_TOOL_DIR"; fi ;;
    "export --frozen")
        cat uv.lock > "$HOME/selected"
        printf 'package==1\\n' ;;
    "tool install")
        echo install >> "$HOME/actions"
        executable=$UV_TOOL_DIR/todo-cli/bin/todo
        mkdir -p "$UV_TOOL_DIR/todo-cli/bin"
        printf '#!/bin/sh\\necho "todo, version 1"\\n' > "$executable"
        chmod +x "$executable"
        ln -sf "$executable" "$UV_TOOL_BIN_DIR/todo" ;;
    "tool uninstall") echo uninstall >> "$HOME/actions"; rm -rf "$UV_TOOL_DIR/todo-cli" "$UV_TOOL_BIN_DIR/todo" ;;
    *) exit 46 ;;
esac
""",
    )
    env = {
        "PATH": str(commands),
        "HOME": str(base),
        "TMPDIR": str(temp),
        "UV_TOOL_BIN_DIR": str(local),
        "UV_TOOL_DIR": str(tools),
    }

    def run(*args, pipe=True):
        return subprocess.run(
            ["/bin/sh", "-s", "--", *args] if pipe else ["/bin/sh", str(INSTALL), *args],
            input=INSTALL.read_text() if pipe else None,
            env=env,
            check=False,
            cwd=base,
            capture_output=True,
            text=True,
            timeout=10,
        )

    return base, run


def test_install_from_stdin_ignores_caller_files_and_cleans_up(sandbox):
    home, run = sandbox
    (home / "uv.lock").write_text("wrong directory")
    (home / "pyproject.toml").write_text("wrong project")
    response = run()
    assert response.returncode == 0, response.stderr
    assert (home / "selected").read_text().strip() == "repository checkout"
    assert (home / "bin/todo").is_file()
    assert "export PATH=" in response.stdout
    assert not list((home / "temporary").iterdir())
    assert not (home / ".todo").exists()
    assert run("update").returncode == 0
    assert run("uninstall").returncode == 0
    assert run("uninstall").returncode == 0
    assert (home / "actions").read_text().splitlines().count("uninstall") == 1
    assert not (home / "bin/todo").is_symlink()


def test_local_install_uses_the_checkout(sandbox):
    home, run = sandbox
    response = run(pipe=False)
    assert response.returncode == 0, response.stderr
    assert (home / "selected").read_bytes() == (INSTALL.parent / "uv.lock").read_bytes()
    assert (home / "actions").read_text().splitlines() == ["install"]


@pytest.mark.parametrize("action", ["install", "update", "uninstall"])
def test_unrelated_executable_cannot_be_overwritten_or_removed(sandbox, action):
    home, run = sandbox
    executable(home / "bin/todo", 'echo unexpected > "$HOME/ran"')
    original = (home / "bin/todo").read_bytes()
    response = run(action)
    assert response.returncode != 0 and "todo" in response.stderr
    assert (home / "bin/todo").read_bytes() == original
    assert not (home / "ran").exists()
    assert not (home / "actions").exists()


def test_bad_uv_download_stops_before_extraction(sandbox):
    home, run = sandbox
    (home / "commands/uv").unlink()
    result = run(pipe=False)
    assert result.returncode != 0 and "checksum" in result.stderr.lower(), result.stderr
    assert not list((home / "temporary").iterdir())
    assert not (home / "bin/todo").exists()


def test_help_and_invalid_subcommands_never_install_tools(sandbox):
    home, run = sandbox
    (home / "commands/uv").unlink()
    assert run("--help").returncode == 0
    assert run("invalid").returncode == 2
    assert not (home / "actions").exists()


def test_interrupted_download_uses_fresh_connection_and_installs_once(sandbox):
    home, run = sandbox
    (home / "timeout").touch()
    result = run()
    assert result.returncode == 0, result.stderr
    assert (home / "actions").read_text().splitlines() == ["curl", "curl", "install"]
    first = (home / "requests").read_text().splitlines()[0]
    assert "--speed-time 20" in first and "--speed-limit" in first
    assert "retry" in result.stderr.lower()
    assert not list((home / "temporary").iterdir())


def test_repeated_timeouts_do_not_install_partial_archives(sandbox):
    home, run = sandbox
    (home / "timeout-always").touch()
    result = run()
    assert result.returncode != 0 and "download failed" in result.stderr.lower()
    assert (home / "actions").read_text().splitlines() == ["curl"] * 3
    assert "--speed-limit" not in (home / "requests").read_text().splitlines()[-1]
    assert not list((home / "temporary").iterdir())
    assert not (home / "bin/todo").exists()


@pytest.mark.parametrize("action", ["install", "update"])
def test_preserve_unrelated_zen_launcher(sandbox, action):
    home, run = sandbox
    executable(home / "bin/todo-zen", 'echo unexpected > "$HOME/ran"')
    original = (home / "bin/todo-zen").read_bytes()
    response = run(action, pipe=False)
    assert response.returncode != 0 and "todo-zen" in response.stderr
    assert (home / "bin/todo-zen").read_bytes() == original
    assert not (home / "ran").exists()
    assert not (home / "actions").exists()
