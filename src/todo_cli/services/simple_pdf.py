"""Text-only reports using PDF's built-in fonts, with no image codecs."""

import base64
from datetime import datetime
from io import BytesIO
from textwrap import wrap
from typing import Any

import pydyf

from ..domain import Todo


def sanitize_text_for_pdf(text: str) -> str:
    """Use the standard fonts' Windows Latin encoding on every platform."""
    return (
        "".join(c if c.isprintable() or c == "\n" else " " for c in text).encode("cp1252", "replace").decode("cp1252")
    )


class _Report:
    # A4 with 44 pt margins. Courier always advances 0.6 em. Headings use a
    # conservative full em so a long unbroken project name also stays in bounds.
    def __init__(self, title: str):
        self.pdf = pydyf.PDF()
        self.fonts = pydyf.Dictionary()
        for name, face in [("Body", "Courier"), ("Head", "Helvetica-Bold")]:
            font = pydyf.Dictionary(
                {"Type": "/Font", "Subtype": "/Type1", "BaseFont": "/" + face, "Encoding": "/WinAnsiEncoding"}
            )
            self.pdf.add_object(font)
            self.fonts[name] = font.reference
        self._page()
        self.write(title, size=17, heading=True)
        self.write(datetime.now().strftime("Generated on %B %d, %Y at %H:%M"), size=9)

    def _page(self) -> None:
        self.content = pydyf.Stream()
        self.pdf.add_object(self.content)
        self.pdf.add_page(
            pydyf.Dictionary(
                {
                    "Type": "/Page",
                    "Parent": self.pdf.pages.reference,
                    "MediaBox": pydyf.Array([0, 0, 595, 842]),
                    "Resources": pydyf.Dictionary({"Font": self.fonts}),
                    "Contents": self.content.reference,
                }
            )
        )
        self.y = 794

    def write(self, text: str, *, size: int = 10, heading: bool = False, indent: int = 0) -> None:
        columns = int((507 - indent) / (size if heading else size * 0.6))
        for paragraph in sanitize_text_for_pdf(text).splitlines():
            for line in wrap(paragraph, width=columns, break_on_hyphens=False):
                if self.y < 44 + size + (22 if heading else 0):
                    self._page()
                self.content.begin_text()
                self.content.set_font_size("Head" if heading else "Body", size)
                self.content.set_color_rgb(*((0.04, 0.32, 0.34) if heading else (0.08, 0.13, 0.22)))
                self.content.set_text_matrix(1, 0, 0, 1, 44 + indent, self.y - size)
                # Let the writer escape parentheses and backslashes. Never
                # interpolate a title or description into PDF instructions.
                self.content.show_text_string(line.encode("cp1252"))
                self.content.end_text()
                self.y -= size + 4

    def section(self, title: str) -> None:
        self.y -= 10
        self.write(title, size=13, heading=True)
        self.y -= 4

    def bytes(self) -> bytes:
        buffer = BytesIO()
        self.pdf.write(buffer)
        return buffer.getvalue()


class SimplePDFGenerator:
    def generate_todos_pdf(self, todos: list[Todo], **kwargs: Any) -> bytes:
        report = _Report(kwargs.get("project_name") or "Todo Export")
        tasks = [t for t in todos if kwargs.get("include_completed", True) or not t.completed]
        completed = sum(t.completed for t in tasks)
        overdue = sum(t.is_overdue() and not t.completed for t in tasks)
        report.section("Summary")
        report.write(
            f"Total: {len(tasks)}  |  Completed: {completed}  |  Pending: {len(tasks) - completed}  |  Overdue: {overdue}"
        )

        labels = {
            "pending": "Pending Tasks",
            "in_progress": "In Progress",
            "completed": "Completed Tasks",
            "blocked": "Blocked Tasks",
            "cancelled": "Cancelled Tasks",
        }
        by_project = kwargs.get("group_by_project", False)
        groups: dict[str, list[Todo]] = {}
        for task in tasks:
            key = (task.project or "Inbox") if by_project else task.status.value
            groups.setdefault(key, []).append(task)
        for key in sorted(groups, key=str.casefold) if by_project else labels:
            if not (rows := groups.get(key)):
                continue
            report.section(f"{key if by_project else labels[key]} ({len(rows)})")
            for todo in rows:
                checkbox = "[X]" if todo.completed else "[ ]"
                priority = f"({todo.priority.value.upper()}) " if todo.priority.value != "medium" else ""
                report.write(f"{checkbox} {priority}{todo.text}")
                if kwargs.get("include_metadata", True):
                    info = []
                    if by_project:
                        info.append(labels[todo.status.value])
                    elif todo.project:
                        info.append(f"Project: {todo.project}")
                    if todo.due_date:
                        late = " (OVERDUE)" if todo.is_overdue() and not todo.completed else ""
                        info.append(f"Due: {todo.due_date:%Y-%m-%d}{late}")
                    if todo.tags:
                        info.append(f"Tags: {', '.join(todo.tags)}")
                    if todo.assignees:
                        info.append(f"Assigned: {', '.join(todo.assignees)}")
                    report.write(" | ".join(info), size=9, indent=24)
                report.y -= 6
        return report.bytes()


class TextPDFExporter:
    """Use the same base64 transport for both kinds of binary report."""

    def export_todos(self, todos: list[Todo], **kwargs: Any) -> str:
        return base64.b64encode(SimplePDFGenerator().generate_todos_pdf(todos, **kwargs)).decode("ascii")

    def export_projects(self, projects: list[dict[str, Any]], **kwargs: Any) -> str:
        report = _Report("Projects")
        for project in projects:
            report.section(str(project.get("name") or "Unnamed"))
            report.write(str(project.get("description") or ""))
            for key, value in (project.get("stats") or {}).items():
                report.write(f"{key.replace('_', ' ').title()}: {value}")
        return base64.b64encode(report.bytes()).decode("ascii")

    def get_file_extension(self) -> str:
        return "pdf"
