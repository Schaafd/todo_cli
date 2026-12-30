"""Export CLI command."""

import os
import sys
from datetime import datetime
from pathlib import Path

import click
from rich.console import Console

from ..config import get_config
from ..core.errors import TodoCliError
from ..storage import Storage
from ..theme import get_themed_console
from ..validation import validate_project_name
from .error_handling import exit_with_error


def get_console() -> Console:
    """Get a themed console that reflects current configuration."""
    return get_themed_console()


def get_storage() -> Storage:
    """Get initialized storage instance."""
    return Storage(get_config())


@click.command()
@click.argument(
    "format_type", type=click.Choice(["json", "csv", "markdown", "md", "txt", "html", "pdf", "ical", "ics", "yaml", "tsv"])
)
@click.option("--output", "-o", help="Output file path (auto-generated if not specified)")
@click.option("--project", "-p", help="Export specific project only")
@click.option("--include-completed/--no-completed", default=True, help="Include completed tasks (default).")
@click.option("--include-metadata/--no-metadata", default=True, help="Extended fields for data formats.")
@click.option("--force", is_flag=True, help="Replace an existing export file.")
@click.option("--group-by-project", is_flag=True, help="Group tasks by project (Markdown only)")
@click.option("--open-after", is_flag=True, help="Open the exported file after creation")
def export(
    format_type: str,
    output: str | None,
    project: str | None,
    include_completed: bool,
    force: bool,
    include_metadata: bool,
    group_by_project: bool,
    open_after: bool,
) -> None:
    """Export tasks to various formats."""
    try:
        from ..services import ExportFormat, ExportManager

        storage = get_storage()
        config = get_config()
        export_manager = ExportManager()

        format_map = {
            "json": ExportFormat.JSON,
            "csv": ExportFormat.CSV,
            "tsv": ExportFormat.TSV,
            "markdown": ExportFormat.MARKDOWN,
            "md": ExportFormat.MARKDOWN,
            "txt": ExportFormat.MARKDOWN,
            "ics": ExportFormat.ICAL,
            "html": ExportFormat.HTML,
            "pdf": ExportFormat.PDF,
            "ical": ExportFormat.ICAL,
            "yaml": ExportFormat.YAML,
        }

        export_format = format_map[format_type]

        if project is not None:
            project = validate_project_name(project)
            project_info, rows = storage.load_project(project)
            title = getattr(project_info, "display_name", None) or project
        else:
            rows = storage.get_all_todos()
            title = "Todo Export"
        selected = [
            t
            for t in rows
            if (include_completed or not t.completed) and (format_type != "ical" or t.due_date)
        ]
        if not selected:
            click.echo(
                "No dated tasks found to export." if export_format == ExportFormat.ICAL else "No tasks found to export."
            )
            return

        if not output:
            project_name = project or "all_projects"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            extension = format_type if format_type in {"txt", "ics"} else export_manager.get_file_extension(export_format)
            output = f"todo_export_{project_name}_{timestamp}.{extension}"

        destination = Path(output).expanduser().absolute()
        if destination.is_symlink() or (destination.exists() and not destination.is_file()):
            raise TodoCliError(f"Choose a regular file for {destination}.")
        if destination.exists() and not force:
            raise TodoCliError(f"{destination} already exists.", suggestion="Use another filename or --force.")
        if destination.resolve().is_relative_to((Path(config.data_dir) / "projects").resolve()):
            raise TodoCliError("Export outside the live projects directory.")
        from .. import access
        from ..application.transfer import checklist, portable
        from ..storage import write_text_atomic

        # A launcher can run the extension's default handler. Keep automatic
        # opening limited to a matching file type and an explicit request.
        if open_after:
            allowed = {format_type, export_manager.get_file_extension(export_format)}
            if format_type == "txt":
                allowed = {"txt"}
            if destination.suffix.lower().removeprefix(".") not in allowed:
                raise TodoCliError("Choose a matching file extension to open this report automatically.")
        if access.uses_private_profile(config):
            selected = [portable(t) for t in selected]
        if format_type == "txt" or (format_type in {"md", "markdown"} and access.uses_private_profile(config) and include_metadata):
            write_text_atomic(destination, checklist(selected, plain=format_type == "txt"), replace=force)
        else:
            export_manager.export_todos(
                selected,
                export_format,
                output_path=str(destination),
                replace=force,
                include_completed=include_completed,
                include_metadata=include_metadata,
                project_name=title,
                group_by_project=group_by_project,
                portable=format_type == "ics",
            )
        completed = sum(t.completed for t in selected)
        late = sum(t.is_overdue() for t in selected)
        click.echo(f"Exported {format_type.upper()} to {destination} ({destination.stat().st_size:,} bytes)")
        click.echo(f"{len(selected)} total, {completed} completed, {late} overdue")

        if open_after:
            import subprocess

            if sys.platform == "win32":
                os.startfile(str(destination))  # type: ignore[attr-defined]
            else:
                launcher = "open" if sys.platform == "darwin" else "xdg-open"
                subprocess.run([launcher, str(destination)], check=True)

    except TodoCliError as e:
        exit_with_error(e, console=get_console(), prefix="export failed")
    except Exception as e:
        exit_with_error(TodoCliError(str(e)), console=get_console(), prefix="export failed")
