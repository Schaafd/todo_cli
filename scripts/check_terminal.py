#!/usr/bin/env python3
"""Exercise an installed todo in a real POSIX PTY, outside the checkout."""

import argparse
import fcntl
import json
import os
import pty
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import termios
import time
from pathlib import Path

import pyte


def check(executable: str, home: Path) -> None:
    env = {
        **os.environ,
        "HOME": str(home),
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
    }
    for key in ("NO_COLOR", "PYTHONPATH", "_TODO_COMPLETE"):
        env.pop(key, None)
    options = {"env": env, "cwd": home}

    def run(*args):
        return subprocess.check_output([executable, *args], text=True, timeout=15, **options)

    run("add", "Read proofs #press due yesterday")
    run("quick", "Review cover")
    screen = pyte.Screen(80, 24)
    stream = pyte.ByteStream(screen)
    primary, slave = pty.openpty()
    raw = bytearray()

    def resize(width: int, height: int):
        screen.resize(height, width)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", height, width, 0, 0))

    def pump():
        if select.select([primary], [], [], 0.04)[0]:
            chunk = os.read(primary, 65536)
            raw.extend(chunk)
            stream.feed(chunk)

    def expect(text: str, timeout: float = 8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            pump()
            if text in "\n".join(screen.display):
                return
            if app.poll() is not None:
                break
        raise AssertionError(f"Missing {text!r} on screen\n" + "\n".join(screen.display))

    def send(key: bytes):
        os.write(primary, key)
        # A bare Esc must be distinguishable from an ANSI escape sequence.
        deadline = time.monotonic() + 0.18
        while time.monotonic() < deadline:
            pump()

    resize(80, 24)
    app = subprocess.Popen(
        [executable, "tui"], stdin=slave, stdout=slave, stderr=slave, start_new_session=True, **options
    )
    try:
        expect("Read proofs")
        send(b"?")
        expect("Keyboard guide")
        send(b"\x1b")
        expect("Review cover")
        send(b"3")
        expect("Overdue   1/1")
        send(b"1")
        send(b"a")
        send(b"Test keyboard #press due today")
        send(b"\r")
        expect("Test keyboard")
        send(b"\r")
        expect("Edit task")
        send(b"\x05")
        send(b" saved")
        send(b"\x13")
        expect("Test keyboard saved")
        send(b"e")
        expect("Edit task")
        send(b"\x1b")
        expect("All open")
        send(b"/")
        send(b"Test keyboard")
        send(b"\r")
        expect("1/1")
        send(b"x")
        expect("No matches")
        send(b"u")
        expect("Test keyboard")
        for w, h in [(130, 32), (52, 16), (80, 24)]:
            resize(w, h)
            app.send_signal(signal.SIGWINCH)
            send(b"\x1b")
            expect("All open")
            expect("Test keyboard")
        send(b"q")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and app.poll() is None:
            pump()
        if app.poll() != 0 or b"\x1b[?1049l" not in raw or b"Traceback" in raw:
            raise AssertionError("Dashboard failed to exit cleanly and restore the terminal")
    finally:
        if app.poll() is None:
            app.terminate()
            try:
                app.wait(timeout=2)
            except subprocess.TimeoutExpired:
                app.kill()
                app.wait()
        os.close(primary)
        os.close(slave)

    rows = json.loads(run("list", "--json"))
    if len(rows) != 3 or sum(t["text"] == "Test keyboard saved" for t in rows) != 1:
        raise AssertionError("Unexpected tasks after undo")
    print("Terminal passed at 80×24, 130×32 and 52×16. Undo persisted and the terminal was restored.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", nargs="?", default="todo")
    args = parser.parse_args()
    tool = shutil.which(args.executable)
    if not tool:
        parser.error("Install todo or specify its path.")
    with tempfile.TemporaryDirectory(prefix="todo-pty-") as temp:
        check(os.path.abspath(tool), Path(temp))
