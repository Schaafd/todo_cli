"""Use the shipping Python model at both ends of a Swift read/edit/write."""

import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from icalendar import Calendar

from todo_cli.domain import Priority, Project, Todo, TodoStatus
from todo_cli.services.export import CSVExporter, ICalExporter, JSONExporter, MarkdownExporter
from todo_cli.storage import ProjectMarkdownFormat

folder = Path(sys.argv[2])
stamp = datetime(2026, 10, 31, 14, 12, 30, 61723, tzinfo=UTC)
due = datetime.fromisoformat("2027-03-14T00:05:00.001199+13:00")
p = Project(
    name="study",
    display_name="Study room",
    description="Notes and plans.\n\n- [ ] This describes the project\n- [x] A second example, not a real task",
    markdown_notes="Keep these words.\n\n" + chr(96) * 3 + "md\n- [ ] An example\n" + chr(96) * 3,
    custom_fields={"flag": 1},
    created=stamp,
    modified=stamp,
)
tasks = [
    Todo(
        id=4,
        text="Read @home, @work & <!-- id:9 --> [PIN] 漢字",
        project="study",
        description="A paragraph\n\nwith <metadata>.",
        tags=["one", "two"],
        context=["phone", "home"],
        assignees=["Liv"],
        stakeholders=["Sascha"],
        waiting_for=["Alex + Rei"],
        notes=["a\nb", "c"],
        priority=Priority.HIGH,
        effort="4h",
        progress=0.25,
        time_spent=12,
        time_estimate=0,
        pinned=True,
        due_date=due,
        start_date=stamp,
        created=stamp,
        modified=stamp,
        scheduled_date=stamp,
        defer_until=stamp,
        energy_level="low",
        delegated_to="Cam",
        custom_fields={"arr": [4, -3.14, True, None, {"label": "a-->b"}], "n": 9007199254740993},
        url="https://example.com",
        location="Studio",
        files=["case study.pdf"],
        children=[5],
        blocks=[9],
        recurrence="weekly:friday",
    ),
    Todo(
        id=5,
        parent_id=4,
        project="study",
        text="Subtask",
        status=TodoStatus.IN_PROGRESS,
        # ICU and Python classify combining marks, joiners and fractions
        # differently. A disagreement can silently append tags to the title.
        tags=["not one token", "cafe\u0301"],
        context=["नमस्ते", "س\u200cت"],
        assignees=["Chlo\u0308e"],
        stakeholders=["Room_2½"],
        effort="2½",
        created=stamp,
        modified=stamp,
    ),
    Todo(
        id=9,
        text="Wait",
        project="study",
        status=TodoStatus.BLOCKED,
        depends_on=[4],
        tags=["PhaseⅢ", "2½"],
        context=["x‿y"],
        created=stamp,
        modified=stamp,
    ),
    Todo(
        id=11, text="Past", project="study", status=TodoStatus.CANCELLED, archived=True, created=stamp, modified=stamp
    ),
    Todo(
        id=15,
        text="Release",
        project="study",
        status=TodoStatus.COMPLETED,
        completed_date=stamp,
        created=stamp,
        modified=stamp,
    ),
]
if sys.argv[1] == "seed":
    folder.mkdir(parents=True, exist_ok=True)
    for kind, exporter in [
        ("csv", CSVExporter()),
        ("json", JSONExporter()),
        ("ics", ICalExporter()),
        ("md", MarkdownExporter()),
    ]:
        raw = exporter.export_todos(tasks, include_completed=True, include_metadata=True)
        (folder / f"cli.{kind}").write_bytes(raw.encode("utf-8"))
    (folder / "study.md").write_text(ProjectMarkdownFormat.to_markdown(p, tasks))
    travel = Project(name="Grüße漢字🌄", display_name="Long weekend 🌄", created=stamp, modified=stamp)
    (folder / "travel.md").write_text(
        ProjectMarkdownFormat.to_markdown(
            travel, [Todo(id=1, text="Get train tickets", project=travel.name, created=stamp, modified=stamp)]
        )
    )
    sys.exit(0)

with (folder / "mobile.csv").open(encoding="utf-8-sig", newline="") as spreadsheet:
    imported = list(csv.DictReader(spreadsheet))
    assert len(imported) == len(tasks)
    assert imported[0]["text"] == tasks[0].text and imported[0]["description"] == tasks[0].description
mobile = [Todo.from_dict(row) for row in json.loads((folder / "mobile.json").read_text())["todos"]]
for original, returned in zip(tasks, mobile, strict=True):
    assert original.text == returned.text and original.status == returned.status
    assert original.pinned == returned.pinned and original.project == returned.project
    assert original.created == returned.created and original.completed_date == returned.completed_date
    assert original.tags == returned.tags and original.notes == returned.notes
    assert original.parent_id == returned.parent_id and original.depends_on == returned.depends_on
    assert original.due_date == returned.due_date
entries = Calendar.from_ical((folder / "mobile.ics").read_bytes()).walk("VTODO")
assert [str(entry["summary"]) for entry in entries] == [task.text for task in tasks]
assert entries[0].decoded("due") == tasks[0].due_date.date()
print("CLI and Task Zen exchanged CSV, JSON and iCalendar tasks.")

travel, rail = ProjectMarkdownFormat.from_markdown((folder / "travel.md").read_text())
assert travel.name == "Grüße漢字🌄" and travel.display_name == "Long weekend 🌄"
assert travel.stats["total_tasks"] == travel.stats["completed_tasks"] == 1
assert travel.progress == 1 and rail[0].completed
assert rail[0].completed_date == datetime(2026, 12, 12, 20, 21, 22, 885006, tzinfo=UTC)
project, result = ProjectMarkdownFormat.from_markdown((folder / "study.md").read_text())
assert project.display_name == p.display_name and project.custom_fields == p.custom_fields
assert project.description == p.description
assert project.markdown_notes == p.markdown_notes
rows = {t.id: t.to_dict() for t in result}
for task in tasks:
    before, after = task.to_dict(), rows[task.id]
    if task.id == 4:
        before["text"] += " ✓"
        before["modified"] = after["modified"]
    assert before == after, json.dumps(
        {k: [v, after[k]] for k, v in before.items() if v != after[k]}, indent=2, ensure_ascii=False
    )
new_project, captured = ProjectMarkdownFormat.from_markdown((folder / "weekend.md").read_text())
assert new_project.name == "weekend" and len(captured) == 1
new = captured[0]
assert new.text == "Hike" and new.priority == Priority.HIGH and new.context == ["home"]
assert new.time_estimate == 45 and new.due_date.date().isoformat() == "2026-12-13"
assert new.completed and new.pinned and new.notes == ["Bring rain gear"]
print("Python → Swift → Python: all task fields, project prose and new project verified.")
