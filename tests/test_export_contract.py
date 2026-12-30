"""An export is useful only when the destination can read what was saved."""

import csv
import io
import json
from datetime import datetime, timezone

import pytest
import yaml
from click.testing import CliRunner
from icalendar import Calendar

from todo_cli.cli.tasks import main
from todo_cli.config import ConfigModel
from todo_cli.domain import Todo
from todo_cli.storage import Storage


@pytest.fixture
def export(isolated_cli_config):
    path, *_ = isolated_cli_config
    storage = Storage(ConfigModel.from_yaml(path.read_text()))
    task = Todo(
        1,
        "Check <cover> & spine, edition 2",
        description="One <two>\nNext",
        notes=["Proofs & <binding>", "Contact studio"],
        due_date=datetime(2027, 1, 3),
        custom_fields={"paper": "linen"},
        tags=["print"],
        blocks=[2],
    )
    storage.add_todo(task)
    storage.add_todo(Todo(2, "Undated", depends_on=[1]))
    storage.add_todo(Todo(3, "Finished", completed=True))

    def invoke(fmt, *args):
        output = path.parent / f"report.{fmt}"
        result = CliRunner().invoke(main, ["--config", str(path), "export", fmt, "-o", str(output), *args])
        return result, output

    return invoke


@pytest.mark.parametrize("fmt", ["json", "yaml"])
def test_data_formats_keep_notes_links_and_custom_fields(export, fmt):
    result, output = export(fmt, "--no-completed")
    assert result.exit_code == 0, result.output
    data = (json.loads if fmt == "json" else yaml.safe_load)(output.read_text())
    assert data["todos_count"] == 2
    first, second = data["todos"]
    assert first["custom_fields"]["paper"] == "linen" and len(first["notes"]) == 2
    assert first["blocks"] == [second["id"]] and second["depends_on"] == [first["id"]]


def test_calendar_serializes_dates_counts_and_text(export):
    before = datetime.now(timezone.utc).replace(microsecond=0)
    result, output = export("ical")
    assert result.exit_code == 0, result.output
    items = Calendar.from_ical(output.read_bytes()).walk("VTODO")
    assert len(items) == 1 and "1 total" in result.output
    assert items[0].decoded("due").isoformat() == "2027-01-03"
    assert items[0].decoded("dtstamp") >= before
    assert str(items[0]["summary"]) == "Check <cover> & spine, edition 2"
    assert b"\r\n" in output.read_bytes()


def test_html_escapes_literals_and_includes_notes(export):
    result, output = export("html")
    assert result.exit_code == 0
    html = output.read_text()
    assert "&lt;cover&gt; &amp; spine" in html and "Proofs &amp; &lt;binding&gt;" in html
    assert "Contact studio" in html


@pytest.mark.parametrize("fmt", ["csv", "tsv", "md", "pdf"])
def test_report_formats_are_readable(export, fmt):
    result, output = export(fmt, "--no-completed")
    assert result.exit_code == 0 and output.exists(), result.output
    if fmt == "pdf":
        assert output.read_bytes().startswith(b"%PDF-")
    elif fmt == "md":
        assert "Undated" in output.read_text() and "Finished" not in output.read_text()
    else:
        with output.open(newline="") as stream:
            rows = list(csv.DictReader(stream, delimiter="," if fmt == "csv" else "\t"))
        assert len(rows) == 2 and rows[1]["text"] == "Undated"


def test_export_requires_opt_in_to_replace_a_file(export):
    _, output = export("json")
    output.write_text("manual report")
    assert export("json")[0].exit_code != 0 and output.read_text() == "manual report"
    assert export("json", "--force", "--no-metadata")[0].exit_code == 0
    assert "custom_fields" not in json.loads(output.read_text())["todos"][0]


def test_analytics_csv_keeps_untrusted_metrics_and_values_literal(tmp_path):
    from todo_cli.cli.analytics_commands import _export_to_csv

    path = tmp_path / "metrics.csv"
    _export_to_csv({"@group": {"＝test": "  +note", "count": -3}}, str(path))
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    assert rows[1] == ["\t@GROUP", "\t＝test", "\t  +note"]
    assert rows[2] == ["\t@GROUP", "count", "-3"]


def test_project_report_csv_treats_project_as_a_name(isolated_cli_config):
    from todo_cli.services.project_analytics import ProjectAnalyzer

    analyzer = ProjectAnalyzer()
    dashboard = analyzer.generate_project_dashboard("@studio", [])
    rows = list(csv.reader(io.StringIO(analyzer.export_project_data(dashboard, "csv"))))
    assert rows[1] == ["Project", "\t@studio"]


def test_time_report_csv_keeps_labels_as_text(isolated_cli_config):
    from todo_cli.services.time_tracking import TimeAnalyzer, TimeEntry

    entry = TimeEntry("entry", datetime(2026, 1, 2, 10), datetime(2026, 1, 2, 11),
                      project="=home", tags=["+reading", "art"], context="＠here", description="-draft")
    output = TimeAnalyzer(None)._export_to_csv([entry])
    row = next(csv.DictReader(io.StringIO(output)))
    assert row["Project"] == "\t=home"
    assert row["Tags"] == "\t+reading;art"
    assert row["Context"] == "\t＠here"
    assert row["Description"] == "\t-draft"
    assert row["Duration (hours)"] == "1.00"


@pytest.mark.parametrize("fmt", ["json", "txt", "pdf"])
def test_export_preserves_a_report_created_while_rendering(export, isolated_cli_config, monkeypatch, fmt):
    import os

    output = isolated_cli_config[0].parent / f"report.{fmt}"
    sync = os.fsync

    def another_writer(fd):
        sync(fd)
        if any(output.parent.glob(f".{output.name}.*.tmp")) and not output.exists():
            output.write_bytes(b"the earlier report")

    monkeypatch.setattr(os, "fsync", another_writer)
    result, _ = export(fmt)
    assert result.exit_code != 0
    assert output.read_bytes() == b"the earlier report"
    assert not list(output.parent.glob(f".{output.name}.*.tmp"))
    assert export(fmt, "--force")[0].exit_code == 0
    assert output.read_bytes() != b"the earlier report"


def test_pdf_wraps_the_entire_title(tmp_path):
    import shutil
    import subprocess

    from todo_cli.services.export import ExportFormat, ExportManager

    if not shutil.which("pdftotext"):
        pytest.skip("Optional Poppler PDF text inspection")
    path = tmp_path / "long.pdf"
    task = Todo(1, "Proof " * 45 + "finalpagemarker")
    ExportManager().export_todos([task], ExportFormat.PDF, str(path))
    assert "finalpagemarker" in subprocess.check_output(["pdftotext", str(path), "-"], text=True)


def test_project_pdf_is_a_real_pdf(tmp_path):
    import base64

    from todo_cli.services.export import ExportFormat, ExportManager

    path = tmp_path / "projects.pdf"
    report = ExportManager().export_projects(
        [{"name": "Studio", "description": "Proofs", "stats": {"open": 9}}], ExportFormat.PDF, str(path)
    )
    assert isinstance(report, str)
    assert path.read_bytes() == base64.b64decode(report)
    assert path.read_bytes().startswith(b"%PDF-")


def test_pdf_pagination_escaping_and_filter(tmp_path):
    import shutil
    import subprocess

    from todo_cli.services.export import ExportFormat, ExportManager

    path = tmp_path / "report.pdf"
    rows = [Todo(i, "Prepare draft " + str(i)) for i in range(1, 80)]
    rows.extend([Todo(80, "Omit this", completed=True), Todo(81, r"Café (budget) \ wrap" + "X" * 220)])
    ExportManager().export_todos(rows, ExportFormat.PDF, str(path), include_completed=False)
    data = path.read_bytes()
    assert data.count(b"/Type /Page") - data.count(b"/Type /Pages") >= 2
    assert b"Omit this" not in data
    if shutil.which("pdftotext"):
        text = subprocess.check_output(["pdftotext", str(path), "-"], text=True)
        assert "Prepare draft 1" in text and "Prepare draft 79" in text
        assert r"Café (budget) \ wrap" in text
        assert text.count("X") == 220
