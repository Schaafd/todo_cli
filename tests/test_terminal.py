"""Public terminal contracts across real process boundaries and in-process Click."""

import json
import os
import subprocess
import sys

import click
import pytest
from click.testing import CliRunner
from rich.cells import cell_len

from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel


@pytest.fixture
def run(isolated_cli_config):
    def invoke(*args, **kwargs):
        return CliRunner().invoke(main, ["--config", str(isolated_cli_config[0]), *args], **kwargs)

    return invoke


def test_help_imports_no_services_or_ui_and_creates_no_data(tmp_path):
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from todo_cli.cli import main; main(['--help'], standalone_mode=False); "
                "print(','.join(sorted(sys.modules)),file=sys.stderr)"
            ),
        ],
        env={**os.environ, "HOME": str(tmp_path)},
        text=True,
        capture_output=True,
    )
    assert proc.returncode == 0
    assert not (tmp_path / ".todo").exists()
    assert "fastapi" not in proc.stderr and "textual" not in proc.stderr
    assert "todo_cli.sync.providers" not in proc.stderr
    assert not {"frontmatter", "fuzzywuzzy", "parsedatetime"}.intersection(proc.stderr.strip().split(","))


def test_block_and_unblock_are_undoable_and_never_complete_a_dependency(run):
    assert run("quick", "Proof").exit_code == 0
    assert run("quick", "Print").exit_code == 0
    assert run("dep", "add", "2", "1").exit_code == 0
    assert run("block", "2").exit_code == 0
    assert "already blocked" in run("block", "2").output
    assert "Print" in run("list", "--status", "blocked").output
    assert run("unblock", "2").exit_code == 0
    assert "Print" not in run("list", "--status", "blocked").output
    assert "Proof" in run("list", "--status", "pending").output
    assert run("undo").exit_code == 0
    assert "Print" in run("list", "--status", "blocked").output
    assert run("done", "1").exit_code == 0
    assert run("block", "1").exit_code != 0


def test_two_explicit_configs_in_one_process_are_independent(run, tmp_path):
    assert run("quick", "Isolated").exit_code == 0
    second = tmp_path / "second.yaml"
    second.write_text(ConfigModel(data_dir=str(tmp_path / "second")).to_yaml())
    result = CliRunner().invoke(main, ["--config", str(second), "list"])
    assert "No todos found" in result.output


def test_malformed_config_cannot_fall_back_and_mutate_default(isolated_cli_config):
    path = isolated_cli_config[0]
    path.write_text("[broken")
    result = CliRunner().invoke(main, ["--config", str(path), "add", "Should fail"])
    assert result.exit_code == 1
    assert "Configuration error" in result.output and "Traceback" not in result.output
    assert not (path.parent / "home" / ".todo" / "projects" / "inbox.md").exists()


def test_discovery_and_aliases(run):
    for args in [("-h",), ("--version",), ("help", "list"), ("ui", "-h")]:
        assert run(*args).exit_code == 0
    assert run("a", "Buy", "tea", "due", "today").exit_code == 0
    assert "Buy tea" in run("ls").output
    assert run("done", "1").exit_code == 0
    assert "Buy tea" not in run("ls").output
    assert run("reopen", "1").exit_code == 0
    assert "Buy tea" in run("today").output
    assert run("rm", "1", input="n\n").exit_code == 0
    assert "Buy tea" in run("show", "1").output


def test_json_and_plain_output_keep_literal_text_and_project(run):
    title = "Email a+b@example.org [red]on Friday[/red] :fire:"
    assert run("quick", title, "-p", "studio").exit_code == 0
    result = run("list", "--json")
    assert result.exit_code == 0
    rows = json.loads(result.output)
    assert len(rows) == 1 and rows[0]["text"] == title and rows[0]["project"] == "studio"
    assert json.loads(run("show", "1", "--json").output) == rows[0]
    plain = run("--plain", "list", env={"FORCE_COLOR": "1"})
    assert title in plain.output and "studio" in plain.output and "\x1b" not in plain.output
    assert plain.output.isascii()
    assert json.loads(run("search", "missing-text", "--json").output) == []


def test_global_limit_date_filters_and_closed_visibility(run):
    for title in ["First due yesterday", "Second due today", "Third due tomorrow", "Last"]:
        assert run("add", title).exit_code == 0
    assert run("done", "4").exit_code == 0

    def ids(*args):
        return [row["id"] for row in json.loads(run("list", "--json", *args).output)]

    assert ids("--limit", "2") == [1, 2]
    assert ids("--today") == [2]
    assert ids("--overdue") == [1]
    assert ids("--status", "completed") == [4]
    assert set(ids("--all")) == {1, 2, 3, 4}
    assert run("list", "--limit", "-1").exit_code != 0


def test_tag_and_due_queries_match_and_saved_queries_use_data_dir(run, isolated_cli_config):
    assert run("add", "Design @product due today").exit_code == 0
    assert run("add", "Plan due tomorrow").exit_code == 0
    assert run("search", "tag:product due:today", "--save", "design").exit_code == 0
    assert (isolated_cli_config[1] / "saved_queries.yaml").exists()
    for query in ("@design", "tag:product", "is:today", "due:today", "due:<=today"):
        assert [row["text"] for row in json.loads(run("search", query, "--json").output)] == ["Design"]


@pytest.mark.parametrize("columns", [32, 48, 64, 80, 120])
def test_splash_is_compact_responsive_and_shows_undated_tasks(run, columns):
    assert run("quick", "Buy tea").exit_code == 0
    out = run(env={"TERM": "xterm-256color", "COLUMNS": str(columns), "LINES": "24", "NO_COLOR": "1"}).output
    assert "\x1b" not in out
    assert "Buy tea" in out and "todo tui" in out
    assert len(out.splitlines()) <= 22
    assert max(map(cell_len, out.splitlines())) <= columns
    assert "v1.0.0" not in out


def test_dumb_terminal_shows_tasks_without_dashboard_or_escapes(run):
    assert run("quick", "Buy tea").exit_code == 0
    result = run(env={"TERM": "dumb", "COLUMNS": "32", "FORCE_COLOR": "1"})
    assert result.exit_code == 0
    assert "Buy tea" in result.output and "1 open" in result.output
    assert "todo tui" not in result.output and "\x1b" not in result.output


def test_splash_shows_each_open_task_only_once(run):
    for task in ("Urgent [PIN] due yesterday", "TodayItem due today", "LaterItem due 2099-01-01", "Undated"):
        assert run("add", task).exit_code == 0
    output = run().output
    for title in ("Urgent", "TodayItem", "LaterItem", "Undated"):
        assert output.count(title) == 1
    assert "Urgent" in run("--no-banner").output


def test_command_errors_do_not_corrupt_stdout(run):
    result = run("show", "999", "--json")
    assert result.exit_code == 1
    assert not result.stdout and "not found" in result.stderr


def test_calendar_and_sync_subcommands_dispatch_once(run):
    for cmd in (("calendar", "list"), ("calendar", "status"), ("sync", "status")):
        result = run(*cmd)
        assert result.exit_code == 0, result.output
        assert "Usage:" not in result.output


def test_board_plain_groups_and_reports_keep_full_captures(run):
    title = "Send the [red]final[/red] manuscript for printing"
    assert run("quick", title, "--tag", "book", "--context", "office").exit_code == 0
    for args in [("board", "--group-by", "context"), ("recommend", "--explain")]:
        result = run("--plain", *args, env={"COLUMNS": "40"})
        assert result.exit_code == 0
        assert result.output.isascii() and title in result.output, result.output
    assert "office" in run("--plain", "board", "--group-by", "context").output
    assert run("recommend", "--time", "-5").exit_code != 0
    assert json.loads(run("recommend", "--json").output)[0]["task"]["id"] == 1


def test_one_tab_independent_theme_and_data_and_monochrome(run):
    assert run("quick", "See the colors").exit_code == 0
    color = {"FORCE_COLOR": "1", "NO_COLOR": None, "TERM": "xterm-256color", "COLORTERM": "truecolor"}
    original = run(env=color).output
    assert "\x1b[" in original
    assert run("theme", "set", "nord").exit_code == 0
    changed = run(env=color).output
    assert "See the colors" in changed and original != changed
    assert "\x1b[" not in run("--no-color", env=color).output
    assert run("theme", "set", "nord", "--variant", "does-not-exist").exit_code != 0


def test_plain_output_has_no_artwork_or_wrapped_metadata(run):
    assert run("quick", "A report", "--tag", "paper", "--context", "office").exit_code == 0
    plain = run("--plain", "list", env={"COLUMNS": "20"}).output
    assert "@paper" in plain and "ctx:office" in plain and len(plain.splitlines()) == 1
    assert run("list", "--today", "--overdue").exit_code != 0


def test_accent_keeps_hue_on_light_and_dark_backgrounds():
    from todo_cli.theme_engine.utils import calculate_contrast_ratio, readable_color

    for color, bg in [("#0184bc", "#fafafa"), ("#bf616a", "#2e3440")]:
        result = readable_color(color, bg, 4.5)
        assert result not in ("#000000", "#ffffff")
        assert calculate_contrast_ratio(result, bg) >= 4.5


def test_queries_reject_typoes_and_support_real_phrases_and_ranges(run):
    assert run("quick", "Friday Report", "--tag", "Work", "-p", "Writing room").exit_code == 0
    assert run("add", "Archive due yesterday").exit_code == 0
    for query, expected in [
        ('project:"Writing room"', [1]),
        ('"Friday Report"', [1]),
        ("id:1,2", [1, 2]),
        ("tag:other,work", [1]),
        ("due:yesterday..today", [2]),
        ("is:open", [1, 2]),
        ("NOT (is:overdue OR text:Missing)", [1]),
    ]:
        result = run("search", query, "--json", "--sort", "id")
        assert result.exit_code == 0 and [t["id"] for t in json.loads(result.stdout)] == expected, query
    for query in ["badfield:today", "status:", "text:hello AND", '"malformed', "is:nonsense", "due:2026-02-31"]:
        result = run("search", query, "--json")
        assert result.exit_code != 0 and not result.stdout and result.stderr, query


def test_broken_saved_queries_and_unknown_config_fields_are_preserved(run, isolated_cli_config):
    path, data, _ = isolated_cli_config
    path.write_text(path.read_text() + "\nother_integration: preserve-this\n")
    assert run("theme", "set", "nord").exit_code == 0
    assert "preserve-this" in path.read_text()
    saved = data / "saved_queries.yaml"
    saved.write_text("queries: [invalid")
    result = run("search", "ok", "--save", "named")
    assert result.exit_code and saved.read_text() == "queries: [invalid"


def test_display_options_also_work_after_a_command_and_respect_terminator(run):
    assert run("quick", "--", "--plain").exit_code == 0
    colors = {"FORCE_COLOR": "1", "NO_COLOR": None, "TERM": "xterm-256color"}
    for command in ("ls", "dashboard", "list"):
        result = run(command, "--plain", env=colors)
        assert result.exit_code == 0 and "--plain" in result.output and result.output.isascii()
        assert "\x1b[" not in result.output
        colorless = run(command, "--no-color", env=colors)
        assert colorless.exit_code == 0 and "\x1b[" not in colorless.output


def test_capture_options_preview_and_positional_edit(run):
    fields = ("--priority", "high", "--due", "today", "--tag", "ink", "-c", "desk")
    title = ("Proof", "spine", "@art")
    preview = run("a", *title, *fields, "--dry-run")
    assert preview.exit_code == 0 and "HIGH" in preview.output and "@ink" in preview.output
    assert json.loads(run("list", "--json").output) == []
    assert run("a", *title, *fields).exit_code == 0
    assert run("quick", *title, *fields).exit_code == 0
    structured, literal = json.loads(run("today", "--json").stdout)
    assert structured["tags"] == ["art", "ink"] and structured["context"] == ["desk"]
    assert literal["text"] == "Proof spine @art" and literal["tags"] == ["ink"]
    assert run("e", "1", "Revise", "cover", "--due", "none").exit_code == 0
    assert run("edit", "1", "Conflict", "--text", "other").exit_code != 0
    edited = json.loads(run("show", "1", "--json").stdout)
    assert edited["text"] == "Revise cover" and edited["due_date"] is None


def test_click_examples_keep_line_breaks_and_completion_is_lazy(run, monkeypatch):
    assert "\n    todo add" in run("add", "--help").output
    import click

    import todo_cli.cli.tasks as tasks

    loaded = []
    original = tasks.import_module

    def watch(*args, **kwargs):
        loaded.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(tasks, "import_module", watch)
    suggestions = main.shell_complete(click.Context(main), "")
    assert "analytics" in [item.value for item in suggestions] and not loaded


def test_real_shell_completion_respects_selected_profile(run, isolated_cli_config, tmp_path):
    assert run("quick", "Write", "-p", "publication").exit_code == 0
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "from todo_cli.cli import main; main(prog_name='todo')",
            "--config",
            str(isolated_cli_config[0]),
            "list",
            "-p",
            "pu",
        ],
        env={
            **os.environ,
            "HOME": str(tmp_path / "unused"),
            "_TODO_COMPLETE": "bash_complete",
            "COMP_CWORD": "5",
            "COMP_WORDS": f"todo --config {isolated_cli_config[0]} list -p pu",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    assert "publication" in proc.stdout
    assert not (tmp_path / "unused" / ".todo").exists()


def test_minimal_profile_uses_matching_backup_directory(tmp_path):
    custom = tmp_path / "profile"
    assert ConfigModel.from_yaml(f"data_dir: {custom}\n").get_backup_path() == custom / "backups"


@pytest.mark.parametrize("shell", ["bash", "zsh"])
def test_shell_completion_can_load_in_a_clean_login_shell(run, tmp_path, shell):
    from pathlib import Path

    if not Path("/bin", shell).exists():
        pytest.skip(f"{shell} unavailable")
    generated = run("completion", "show", "--shell", shell)
    script = tmp_path / "script"
    script.write_text(generated.stdout)
    if shell == "bash":
        argv = ["/bin/bash", "--noprofile", "--norc", "-c", 'source "$1" && complete -p todo']
    else:
        argv = [
            "/bin/zsh",
            "-f",
            "-c",
            'autoload -Uz compinit && compinit -D && source "$1" && whence _todo_completion',
        ]
    proc = subprocess.run([*argv, shell, str(script)], capture_output=True, text=True)
    assert proc.returncode == 0 and "_todo_completion" in proc.stdout, proc.stderr


def test_every_registered_command_has_working_help(run):
    """Catch import failures in groups that normally stay lazy."""

    def visit(command, path=()):
        result = run(*path, "--help")
        assert result.exit_code == 0, (path, result.exception, result.output)
        assert result.output.strip(), path
        yield path
        if isinstance(command, click.Group):
            ctx = click.Context(command)
            for name in command.list_commands(ctx):
                subcommand = command.get_command(ctx, name)
                assert subcommand is not None
                yield from visit(subcommand, (*path, name))

    paths = set(visit(main))
    assert {("tui",), ("list",), ("backup", "restore"), ("completion", "install")} <= paths


def test_splash_explains_list_without_promising_unlimited_results(run):
    assert run("quick", "Preview task").exit_code == 0
    result = run(env={"COLUMNS": "100", "LINES": "25", "TERM": "xterm-256color"})
    assert result.exit_code == 0
    assert "todo list open tasks" in result.output
