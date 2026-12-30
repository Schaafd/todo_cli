"""
Export System for Todo CLI

This module provides comprehensive export functionality supporting multiple formats
including JSON, CSV, Markdown, iCal, and custom formats for integration and backup.
"""

import csv
import json
import os
from abc import ABC, abstractmethod
from datetime import datetime, time, timedelta
from enum import Enum
from html import escape
from io import StringIO
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..domain import Priority, Todo, TodoStatus
from ..domain.schedule import read_schedule
from ..utils.datetime import ensure_aware, now_utc


class ExportFormat(Enum):
    """Supported export formats"""

    JSON = "json"
    CSV = "csv"
    MARKDOWN = "markdown"
    TSV = "tsv"
    ICAL = "ical"  # iCalendar format
    XML = "xml"
    YAML = "yaml"
    HTML = "html"
    PDF = "pdf"


class BaseExporter(ABC):
    """Abstract base class for exporters"""

    @abstractmethod
    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        """Export todos to string format"""
        pass

    @abstractmethod
    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects to string format"""
        pass

    @abstractmethod
    def get_file_extension(self) -> str:
        """Get recommended file extension"""
        pass


def _structured_export(todos: List[Todo], fmt: str, *, include_completed=True, include_metadata=True, **kwargs):
    """Share the full task schema with storage, backup and CLI JSON."""
    basic = {
        "id",
        "text",
        "completed",
        "project",
        "priority",
        "status",
        "tags",
        "context",
        "assignees",
        "stakeholders",
        "due_date",
        "created",
    }
    rows = []
    for task in todos:
        if include_completed or not task.completed:
            row = task.to_dict()
            rows.append(row if include_metadata else {k: v for k, v in row.items() if k in basic})
    return {"export_timestamp": now_utc().isoformat(), "export_format": fmt, "todos_count": len(rows), "todos": rows}


class JSONExporter(BaseExporter):
    """Export to JSON format"""

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        data = _structured_export(todos, "json", **kwargs)
        return json.dumps(data, indent=2, ensure_ascii=False)

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects to JSON"""
        export_data = {
            "export_timestamp": datetime.now().isoformat(),
            "export_format": "json",
            "projects_count": len(projects),
            "projects": projects,
        }

        return json.dumps(export_data, indent=2, ensure_ascii=False)

    def get_file_extension(self) -> str:
        return "json"


def spreadsheet_field(value: Any) -> Any:
    """Match the Apple CSV dialect. Quoting alone cannot neutralize formulas."""
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n"))
                                 or value.lstrip().startswith(tuple("=+-@＝＋－＠"))):
        return "\t" + value
    return value


class CSVExporter(BaseExporter):
    """Portable, reversible Task Zen CSV and TSV files."""

    BASIC = ("id", "text", "completed", "project", "priority", "status", "tags", "context",
             "assignees", "due_date", "created")
    EXTRA = ("description", "effort", "energy_level", "time_estimate", "time_spent", "progress", "pinned",
             "waiting_for", "url", "due_time", "reminder_minutes", "completed_date", "modified", "archived",
             "notes", "parent_id", "depends_on", "start_date", "scheduled_date", "defer_until", "location",
             "stakeholders", "recurrence")

    @staticmethod
    def _cell(name: str, value: Any) -> Any:
        if isinstance(value, list):
            words = [str(word) for word in value]
            if (name == "notes" and len(words) != 1) or any(
                    "," in word or ";" in word or word.startswith("[") or word != word.strip() for word in words):
                return json.dumps(words, ensure_ascii=False)
            value = ";".join(words)
        if isinstance(value, bool):
            return str(value).lower()
        return spreadsheet_field(value)

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        fields = self.BASIC + (self.EXTRA if kwargs.get("include_metadata", False) else ()) + ("taskzen_csv",)
        output = StringIO(newline="")
        writer = csv.writer(output, delimiter=kwargs.get("delimiter", ","), quoting=csv.QUOTE_NONNUMERIC)
        writer.writerow(fields)
        for todo in todos:
            if todo.completed and not kwargs.get("include_completed", True):
                continue
            row = todo.to_dict()
            row["due_date"] = todo.due_date.date().isoformat() if todo.due_date else ""
            row["due_time"], row["reminder_minutes"] = read_schedule(todo)
            row["taskzen_csv"] = 1
            writer.writerow([self._cell(name, row.get(name)) for name in fields])
        return output.getvalue()

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        if not projects:
            return ""
        keys = sorted({key for project in projects for key in project})
        output = StringIO(newline="")
        writer = csv.writer(output, delimiter=kwargs.get("delimiter", ","), quoting=csv.QUOTE_NONNUMERIC)
        writer.writerow([spreadsheet_field(key) for key in keys])
        for project in projects:
            writer.writerow([json.dumps(project[key], ensure_ascii=False) if isinstance(project.get(key), (dict, list))
                             else spreadsheet_field(project.get(key)) for key in keys])
        return output.getvalue()

    def get_file_extension(self) -> str:
        return "csv"


class MarkdownExporter(BaseExporter):
    """Export to Markdown format"""

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        """Export todos to Markdown"""
        include_completed = kwargs.get("include_completed", True)
        group_by_project = kwargs.get("group_by_project", True)
        include_metadata = kwargs.get("include_metadata", True)

        output = []
        output.append("# Todo Export")
        output.append(f"*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
        output.append("")

        # Filter todos
        filtered_todos = [t for t in todos if include_completed or not t.completed]

        if group_by_project:
            # Group by project
            projects: dict[str, list[Todo]] = {}
            for todo in filtered_todos:
                project = todo.project or "Uncategorized"
                if project not in projects:
                    projects[project] = []
                projects[project].append(todo)

            for project_name, project_todos in sorted(projects.items()):
                output.append(f"## {project_name}")
                output.append("")

                for todo in sorted(project_todos, key=lambda t: (t.completed, t.id)):
                    checkbox = "☑️" if todo.completed else "☐"
                    priority_emoji = self._get_priority_emoji(todo.priority)

                    line = f"- {checkbox} {priority_emoji} {todo.text}"

                    if todo.due_date:
                        line += f" (due: {todo.due_date.strftime('%Y-%m-%d')})"

                    if todo.tags:
                        line += f" #{' #'.join(todo.tags)}"

                    output.append(line)

                    if include_metadata and (todo.description or todo.assignees or todo.waiting_for):
                        if todo.description:
                            output.append(f"  > {todo.description}")
                        if todo.assignees:
                            output.append(f"  > Assigned to: {', '.join(todo.assignees)}")
                        if todo.waiting_for:
                            output.append(f"  > Waiting for: {', '.join(todo.waiting_for)}")

                output.append("")
        else:
            # Simple list
            output.append("## All Todos")
            output.append("")

            for todo in sorted(
                filtered_todos, key=lambda t: (t.completed, t.priority.value if t.priority else "medium", t.id)
            ):
                checkbox = "☑️" if todo.completed else "☐"
                priority_emoji = self._get_priority_emoji(todo.priority)

                line = f"- {checkbox} {priority_emoji} **{todo.text}**"

                if todo.project:
                    line += f" *({todo.project})*"

                if todo.due_date:
                    line += f" - Due: {todo.due_date.strftime('%Y-%m-%d')}"

                output.append(line)

        return "\n".join(output)

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects to Markdown"""
        output = []
        output.append("# Projects Export")
        output.append(f"*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
        output.append("")

        for project in projects:
            output.append(f"## {project.get('name', 'Unknown Project')}")

            if project.get("description"):
                output.append(f"{project['description']}")
                output.append("")

            # Stats
            if "stats" in project:
                stats = project["stats"]
                output.append("### Statistics")
                for key, value in stats.items():
                    output.append(f"- **{key.replace('_', ' ').title()}**: {value}")
                output.append("")

            # Team members
            if project.get("team_members"):
                output.append("### Team Members")
                for member in project["team_members"]:
                    output.append(f"- {member}")
                output.append("")

        return "\n".join(output)

    def _get_priority_emoji(self, priority: Optional[Priority]) -> str:
        """Get emoji for priority"""
        if not priority:
            return "📋"

        priority_emojis = {Priority.CRITICAL: "🔥", Priority.HIGH: "❗", Priority.MEDIUM: "📋", Priority.LOW: "📝"}

        return priority_emojis.get(priority, "📋")

    def get_file_extension(self) -> str:
        return "md"


class ICalExporter(BaseExporter):
    """Export to iCalendar format for calendar integration"""

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        """Export date-based tasks with proper escaping, folding and UTC stamps."""
        from icalendar import Alarm, Calendar, vText
        from icalendar import Todo as CalendarTodo

        calendar = Calendar()
        calendar.add("version", "2.0")
        calendar.add("prodid", "-//Todo CLI//Todo Export//EN")
        calendar.add("calscale", "GREGORIAN")
        priorities = {Priority.CRITICAL: 1, Priority.HIGH: 3, Priority.MEDIUM: 5, Priority.LOW: 7}
        statuses = {TodoStatus.IN_PROGRESS: "IN-PROCESS", TodoStatus.CANCELLED: "CANCELLED"}
        stamp = now_utc()
        for task in todos:
            if (not task.due_date and not kwargs.get("portable")) or (task.completed and not kwargs.get("include_completed", False)):
                continue
            entry = CalendarTodo()
            entry.add("uid", f"todo-{task.id}@todoapp")
            entry.add("dtstamp", stamp)
            entry.add("created", ensure_aware(task.created) or stamp)
            entry.add("last-modified", ensure_aware(task.modified) or stamp)
            entry.add("summary", task.text)
            entry.add("x-task-zen-project", vText(task.project), encode=False)
            if task.status == TodoStatus.BLOCKED:
                entry.add("x-task-zen-blocked", "TRUE")
            if task.archived:
                entry.add("x-task-zen-archived", "TRUE")
            if task.pinned:
                entry.add("x-task-zen-pinned", "TRUE")
            if task.due_date:
                clock, lead = read_schedule(task)
                day = task.due_date.date()
                entry.add("due", datetime.combine(day, time.fromisoformat(clock)) if clock else day)
                if clock and lead is not None:
                    alert = Alarm()
                    alert.add("action", "DISPLAY")
                    alert.add("description", task.text)
                    alert.add("trigger", timedelta(minutes=-lead), parameters={"RELATED": "END"})
                    entry.add_component(alert)
            entry.add("priority", priorities[task.priority])
            entry.add("status", "COMPLETED" if task.completed else statuses.get(task.status, "NEEDS-ACTION"))
            if task.completed and task.completed_date:
                entry.add("completed", ensure_aware(task.completed_date))
            if task.completed or task.progress:
                entry.add("percent-complete", 100 if task.completed else round(task.progress * 100))
            if task.tags:
                entry.add("categories", task.tags)
            if task.description:
                entry.add("description", task.description)
            for note in task.notes:
                entry.add("x-task-zen-note", vText(note), encode=False)
            calendar.add_component(entry)
        return calendar.to_ical().decode("utf-8")

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects as iCal events (project milestones, etc.)"""
        # For now, just return empty calendar as projects don't map well to iCal
        output = []
        output.append("BEGIN:VCALENDAR")
        output.append("VERSION:2.0")
        output.append("PRODID:-//Todo CLI//Project Export//EN")
        output.append("CALSCALE:GREGORIAN")
        output.append("METHOD:PUBLISH")
        output.append("END:VCALENDAR")
        return "\n".join(output)

    def get_file_extension(self) -> str:
        return "ics"


class YAMLExporter(BaseExporter):
    """Export to YAML format"""

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        import yaml

        data = _structured_export(todos, "yaml", **kwargs)
        return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects to YAML"""
        import yaml

        export_data = {
            "export_timestamp": datetime.now().isoformat(),
            "export_format": "yaml",
            "projects_count": len(projects),
            "projects": projects,
        }

        return yaml.dump(export_data, default_flow_style=False, allow_unicode=True)

    def get_file_extension(self) -> str:
        return "yaml"


class HTMLExporter(BaseExporter):
    """Export to HTML format"""

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        """Export todos to HTML"""
        include_completed = kwargs.get("include_completed", True)
        project_name = escape(str(kwargs.get("project_name") or "Todo Export"))

        # Filter todos if needed
        filtered_todos = todos if include_completed else [t for t in todos if not t.completed]

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{project_name} - Todo Export</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            max-width: 1200px;
            margin: 0 auto;
            padding: 2rem;
            color: #333;
        }}
        
        .header {{
            border-bottom: 2px solid #eee;
            margin-bottom: 2rem;
            padding-bottom: 1rem;
        }}
        
        .export-info {{
            color: #666;
            font-size: 0.9em;
            margin-bottom: 1rem;
        }}
        
        .summary {{
            background: #f8f9fa;
            padding: 1rem;
            border-radius: 8px;
            margin-bottom: 2rem;
        }}
        
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 1rem;
        }}
        
        .stat {{
            text-align: center;
        }}
        
        .stat-number {{
            font-size: 2em;
            font-weight: bold;
            color: #2563eb;
        }}
        
        .stat-label {{
            font-size: 0.9em;
            color: #666;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        
        .status-section {{
            margin-bottom: 3rem;
        }}
        
        .status-header {{
            display: flex;
            align-items: center;
            margin-bottom: 1rem;
            font-size: 1.5em;
            font-weight: bold;
        }}
        
        .task {{
            background: white;
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 1rem;
            margin-bottom: 0.5rem;
            transition: box-shadow 0.2s;
        }}
        
        .task:hover {{
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        
        .task.completed {{
            background: #f0fdf4;
            border-color: #bbf7d0;
        }}
        
        .task.pinned {{
            border-left: 4px solid #f59e0b;
        }}
        
        .task.overdue {{
            border-left: 4px solid #ef4444;
        }}
        
        .task-title {{
            font-weight: 600;
            margin-bottom: 0.5rem;
        }}
        
        .task-title.completed {{
            text-decoration: line-through;
            color: #6b7280;
        }}
        
        .task-meta {{
            display: flex;
            flex-wrap: wrap;
            gap: 1rem;
            font-size: 0.9em;
            color: #6b7280;
        }}
        
        .badge {{
            display: inline-block;
            padding: 0.2rem 0.5rem;
            border-radius: 4px;
            font-size: 0.8em;
            font-weight: 500;
        }}
        
        .priority-critical {{ background: #fee2e2; color: #dc2626; }}
        .priority-high {{ background: #fef3c7; color: #d97706; }}
        .priority-medium {{ background: #f3f4f6; color: #374151; }}
        .priority-low {{ background: #f0f9ff; color: #0369a1; }}
        
        .tag {{ background: #dbeafe; color: #1d4ed8; }}
        .context {{ background: #ecfdf5; color: #059669; }}
        .assignee {{ background: #fdf4ff; color: #a21caf; }}
        
        .notes {{
            margin-top: 0.5rem;
            padding: 0.5rem;
            background: #f9fafb;
            border-radius: 4px;
            font-style: italic;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{project_name}</h1>
        <div class="export-info">
            Exported on {datetime.now().strftime("%B %d, %Y at %H:%M")}
        </div>
    </div>
"""

        # Summary stats
        total = len(filtered_todos)
        completed = sum(1 for t in filtered_todos if t.completed)
        pending = total - completed
        pinned = sum(1 for t in filtered_todos if t.pinned)
        overdue = sum(1 for t in filtered_todos if t.is_overdue() and not t.completed)

        html += f"""
    <div class="summary">
        <h2>Summary</h2>
        <div class="summary-grid">
            <div class="stat">
                <div class="stat-number">{total}</div>
                <div class="stat-label">Total</div>
            </div>
            <div class="stat">
                <div class="stat-number">{completed}</div>
                <div class="stat-label">Completed</div>
            </div>
            <div class="stat">
                <div class="stat-number">{pending}</div>
                <div class="stat-label">Pending</div>
            </div>
            <div class="stat">
                <div class="stat-number">{pinned}</div>
                <div class="stat-label">Pinned</div>
            </div>
            <div class="stat">
                <div class="stat-number">{overdue}</div>
                <div class="stat-label">Overdue</div>
            </div>
        </div>
    </div>
"""

        # Group by status
        status_groups: dict[str, list[Todo]] = {}
        for todo in filtered_todos:
            status = todo.status.value
            if status not in status_groups:
                status_groups[status] = []
            status_groups[status].append(todo)

        status_icons = {"pending": "⏳", "in_progress": "🔄", "completed": "✅", "blocked": "🚫", "cancelled": "❌"}

        status_titles = {
            "pending": "Pending Tasks",
            "in_progress": "In Progress",
            "completed": "Completed Tasks",
            "blocked": "Blocked Tasks",
            "cancelled": "Cancelled Tasks",
        }

        for status in ["pending", "in_progress", "completed", "blocked", "cancelled"]:
            if status in status_groups:
                todos_in_status = status_groups[status]
                icon = status_icons.get(status, "📋")
                title = status_titles.get(status, status.title())

                html += f"""
    <div class="status-section">
        <div class="status-header">
            {icon} {title} ({len(todos_in_status)})
        </div>
"""

                for todo in todos_in_status:
                    task_classes = ["task"]
                    if todo.completed:
                        task_classes.append("completed")
                    if todo.pinned:
                        task_classes.append("pinned")
                    if todo.is_overdue() and not todo.completed:
                        task_classes.append("overdue")

                    title_classes = ["task-title"]
                    if todo.completed:
                        title_classes.append("completed")

                    html += f"""
        <div class="{" ".join(task_classes)}">
            <div class="{" ".join(title_classes)}">
                {escape(str(todo.text))}
                {"⭐" if todo.pinned else ""}
            </div>
            <div class="task-meta">
"""

                    # Priority
                    if todo.priority.value != "medium":
                        html += f'<span class="badge priority-{todo.priority.value}">~{todo.priority.value}</span>'

                    # Tags
                    if todo.tags:
                        for tag in todo.tags:
                            html += f'<span class="badge tag">@{escape(str(tag))}</span>'

                    # Context
                    if todo.context:
                        for ctx in todo.context:
                            html += f'<span class="badge context">@{escape(str(ctx))}</span>'

                    # Assignees
                    if todo.assignees:
                        for assignee in todo.assignees:
                            html += f'<span class="badge assignee">+{escape(str(assignee))}</span>'

                    # Due date
                    if todo.due_date:
                        due_str = todo.due_date.strftime("%Y-%m-%d")
                        if todo.is_overdue() and not todo.completed:
                            html += f'<span style="color: #dc2626; font-weight: bold;">Due: {due_str} ⚠️</span>'
                        else:
                            html += f"<span>Due: {due_str}</span>"

                    # Effort and energy
                    if todo.effort:
                        html += f"<span>Effort: *{escape(str(todo.effort))}</span>"
                    if todo.energy_level and todo.energy_level != "medium":
                        html += f"<span>Energy: {escape(str(todo.energy_level))}</span>"

                    # Time estimate
                    if todo.time_estimate:
                        hours = todo.time_estimate // 60
                        minutes = todo.time_estimate % 60
                        if hours > 0:
                            html += f"<span>Est: {hours}h {minutes}m</span>"
                        else:
                            html += f"<span>Est: {minutes}m</span>"

                    html += """
            </div>
"""

                    if todo.description or todo.notes:
                        note_text = "<br>".join(
                            escape(line) for text in [todo.description, *todo.notes] for line in text.splitlines()
                        )
                        html += f"""
            <div class="notes">{note_text}</div>
"""

                    html += """
        </div>
"""

                html += """
    </div>
"""

        html += """
</body>
</html>"""

        return html

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects to HTML"""
        # Simplified project export
        html = """<!DOCTYPE html>
<html>
<head><title>Projects Export</title></head>
<body>
<h1>Projects Export</h1>"""

        for project in projects:
            html += f"<h2>{escape(str(project.get('name', 'Unknown')))}</h2>"
            if project.get("description"):
                html += f"<p>{escape(str(project['description']))}</p>"

        html += "</body></html>"
        return html

    def get_file_extension(self) -> str:
        return "html"


class PDFExporter(BaseExporter):
    """Export to PDF format using lightweight text-based generation"""

    def export_todos(self, todos: List[Todo], **kwargs) -> str:
        """Export todos to PDF using simple generation (no heavy dependencies)"""
        from .simple_pdf import TextPDFExporter

        pdf_exporter = TextPDFExporter()
        return pdf_exporter.export_todos(todos, **kwargs)

    def export_projects(self, projects: List[Dict[str, Any]], **kwargs) -> str:
        """Export projects to PDF using simple generation"""
        from .simple_pdf import TextPDFExporter

        pdf_exporter = TextPDFExporter()
        return pdf_exporter.export_projects(projects, **kwargs)

    def get_file_extension(self) -> str:
        return "pdf"


class ExportManager:
    """Manages different export formats and operations"""

    def __init__(self):
        self.exporters = {
            ExportFormat.JSON: JSONExporter(),
            ExportFormat.CSV: CSVExporter(),
            ExportFormat.TSV: CSVExporter(),  # TSV is CSV with tab delimiter
            ExportFormat.MARKDOWN: MarkdownExporter(),
            ExportFormat.ICAL: ICalExporter(),
            ExportFormat.YAML: YAMLExporter(),
            ExportFormat.HTML: HTMLExporter(),
            ExportFormat.PDF: PDFExporter(),
        }

    def export_todos(
        self, todos: List[Todo], format: ExportFormat, output_path: Optional[str] = None,
        *, replace: bool = True, **kwargs,
    ) -> str:
        """Export todos in specified format"""
        if format not in self.exporters:
            raise ValueError(f"Export format {format.value} not supported")

        exporter = self.exporters[format]

        # Handle TSV special case
        if format == ExportFormat.TSV:
            kwargs["delimiter"] = "\t"

        content = exporter.export_todos(todos, **kwargs)

        if output_path:
            if format == ExportFormat.PDF:
                self._write_pdf_to_file(content, output_path, replace=replace)
            else:
                self._write_to_file(content, output_path, replace=replace)

        return content

    def export_projects(
        self, projects: List[Dict[str, Any]], format: ExportFormat, output_path: Optional[str] = None, **kwargs
    ) -> str:
        """Export projects in specified format"""
        if format not in self.exporters:
            raise ValueError(f"Export format {format.value} not supported")

        exporter = self.exporters[format]

        # Handle TSV special case
        if format == ExportFormat.TSV:
            kwargs["delimiter"] = "\t"

        content = exporter.export_projects(projects, **kwargs)

        if output_path:
            if format == ExportFormat.PDF:
                self._write_pdf_to_file(content, output_path)
            else:
                self._write_to_file(content, output_path)

        return content

    def get_supported_formats(self) -> List[str]:
        """Get list of supported format names"""
        return [fmt.value for fmt in self.exporters.keys()]

    def get_file_extension(self, format: ExportFormat) -> str:
        """Get recommended file extension for format"""
        if format not in self.exporters:
            return "txt"
        return self.exporters[format].get_file_extension()

    def _write_to_file(self, content: str, file_path: str, *, replace: bool = True):
        from ..storage import write_text_atomic

        write_text_atomic(Path(file_path), content, replace=replace)

    def _write_pdf_to_file(self, base64_content: str, file_path: str, *, replace: bool = True):
        import base64

        from ..storage import write_bytes_atomic

        write_bytes_atomic(Path(file_path), base64.b64decode(base64_content, validate=True), replace=replace)


def create_backup_export(todos: List[Todo], projects: List[Dict[str, Any]], backup_dir: str) -> Dict[str, str]:
    """Create comprehensive backup in multiple formats"""
    manager = ExportManager()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    backup_files = {}

    # Export todos in JSON (most complete format)
    todos_json_path = os.path.join(backup_dir, f"todos_backup_{timestamp}.json")
    manager.export_todos(todos, ExportFormat.JSON, todos_json_path, include_metadata=True)
    backup_files["todos_json"] = todos_json_path

    # Export todos in CSV (for spreadsheet compatibility)
    todos_csv_path = os.path.join(backup_dir, f"todos_backup_{timestamp}.csv")
    manager.export_todos(todos, ExportFormat.CSV, todos_csv_path, include_metadata=True)
    backup_files["todos_csv"] = todos_csv_path

    # Export projects
    projects_json_path = os.path.join(backup_dir, f"projects_backup_{timestamp}.json")
    manager.export_projects(projects, ExportFormat.JSON, projects_json_path)
    backup_files["projects_json"] = projects_json_path

    return backup_files
