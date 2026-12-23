"""Pytest configuration and shared fixtures."""

import asyncio
import inspect
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

# Ensure src directory is in Python path for all tests
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def pytest_configure(config):
    """Never let a test or its module imports inherit a real task profile."""
    home = TemporaryDirectory(prefix="todo-test-home-")
    config.add_cleanup(home.cleanup)
    environment = pytest.MonkeyPatch()
    config.add_cleanup(environment.undo)
    environment.setenv("HOME", home.name)
    environment.setenv("USERPROFILE", home.name)
    environment.setenv("XDG_CONFIG_HOME", str(Path(home.name) / ".config"))
    environment.setenv("XDG_DATA_HOME", str(Path(home.name) / ".local/share"))
    environment.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")


@pytest.fixture
def row_clock(monkeypatch):
    """Control only the row effect. Leave the Textual event loop on real time."""
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr("todo_cli.tui.widgets.monotonic", lambda: clock.now)
    monkeypatch.setattr("todo_cli.tui.effects.monotonic", lambda: clock.now)
    return clock


@pytest.fixture
def isolated_cli_config(tmp_path, monkeypatch):
    """Provide a CLI config path that cannot touch the user's real ~/.todo."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))

    from todo_cli.config import Config, ConfigModel
    from todo_cli.storage import reset_storage

    Config._instance = None
    reset_storage()

    data_dir = tmp_path / "todo-data"
    backup_dir = tmp_path / "todo-backups"
    config = ConfigModel(data_dir=str(data_dir), backup_dir=str(backup_dir))
    config_path = tmp_path / "config.yaml"
    config_path.write_text(config.to_yaml(), encoding="utf-8")

    yield config_path, data_dir, backup_dir

    Config._instance = None
    reset_storage()


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem):
    """Execute async tests without external plugins."""
    testfunction = pyfuncitem.obj
    if inspect.iscoroutinefunction(testfunction):
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            sig = inspect.signature(testfunction)
            call_kwargs = {name: pyfuncitem.funcargs[name] for name in sig.parameters}
            loop.run_until_complete(testfunction(**call_kwargs))
        finally:
            asyncio.set_event_loop(None)
            loop.close()
        return True
    return None
