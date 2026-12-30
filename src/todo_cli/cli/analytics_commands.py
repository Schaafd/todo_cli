"""CLI Analytics Commands for Todo CLI.

This module provides comprehensive command-line interface commands for analytics,
including interactive reports, data export, visualization, and dashboard management.

Features:
- Interactive analytics reports
- Data export in multiple formats
- Visualization and charting
- Dashboard management commands
- Plugin management for analytics
- Time tracking commands
- Project analytics
"""

import csv
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import click
import tabulate

from ..config import get_config
from ..services.analytics import (
    AnalyticsReport,
    AnalyticsTimeframe,
    ProductivityAnalyzer,
)
from ..services.dashboard import (
    DashboardManager,
    WidgetType,
)
from ..services.export import spreadsheet_field
from ..services.plugins import PluginManager, PluginStatus, PluginType
from ..services.project_analytics import (
    ProjectAnalyzer,
)
from ..services.time_tracking import (
    ProductivityHeatmap,
    TimeAnalyzer,
    TimeTracker,
)
from ..storage import Storage, write_text_atomic


# Helper function for storage
def get_storage():
    """Get initialized storage instance."""
    config = get_config()
    return Storage(config)


def get_all_todos():
    """Get all todos from all projects."""
    storage = get_storage()
    config = get_config()

    all_todos = []
    projects = storage.list_projects()
    if not projects:
        projects = [config.default_project]

    for proj_name in projects:
        _proj, todos = storage.load_project(proj_name)
        if todos:
            all_todos.extend(todos)

    return all_todos


# Console formatting helpers
def format_metric(value: float, unit: str = "", format_spec: str = ".2f") -> str:
    """Format a metric value with proper units"""
    formatted = f"{value:{format_spec}}"
    return f"{formatted}{unit}" if unit else formatted


def format_table(data: List[Dict], headers: Optional[List[str]] = None, tablefmt: str = "grid") -> str:
    """Format data as a table"""
    if not data:
        return "No data available"

    return tabulate.tabulate(data, headers="keys" if headers is None else headers, tablefmt=tablefmt)


def print_section(title: str, content: str = ""):
    """Print a formatted section"""
    click.echo(f"\n{'=' * 60}")
    click.echo(f"{title:^60}")
    click.echo(f"{'=' * 60}")
    if content:
        click.echo(content)
    click.echo()


def print_subsection(title: str):
    """Print a formatted subsection"""
    click.echo(f"\n{title}")
    click.echo("-" * len(title))


# Main analytics command group
@click.group(name="analytics")
def analytics_cli():
    """Analytics and reporting commands for Todo CLI"""
    pass


@analytics_cli.command(name="overview")
@click.option(
    "--timeframe",
    "-t",
    type=click.Choice(["daily", "weekly", "monthly", "yearly", "all"]),
    default="weekly",
    help="Timeframe for analysis",
)
@click.option("--format", "-f", type=click.Choice(["text", "json", "csv"]), default="text", help="Output format")
@click.option("--export", "-e", type=click.Path(), help="Export to file")
@click.option("--force", is_flag=True, help="Replace an existing report.")
def analytics_overview(timeframe: str, format: str, export: Optional[str], force: bool):
    """Generate comprehensive analytics overview"""

    try:
        # Get data
        todos = get_all_todos()

        if not todos and format == "text" and not export:
            click.echo("No todos found for analysis")
            return

        # Generate analytics
        analyzer = ProductivityAnalyzer()
        period = AnalyticsTimeframe.ALL_TIME if timeframe == "all" else AnalyticsTimeframe(timeframe)
        report = analyzer.analyze_productivity(todos, period)

        if format == "json":
            output = json.dumps(report.to_dict(), indent=2)
        elif format == "csv":
            buffer = io.StringIO(newline="")
            writer = csv.writer(buffer, quoting=csv.QUOTE_NONNUMERIC)
            writer.writerow(["metric", "value"])
            for key, value in report.productivity_score.to_dict().items():
                writer.writerow([spreadsheet_field(key), spreadsheet_field(value)])
            output = buffer.getvalue()
        else:  # text format
            output = _format_analytics_report(report)

        if export:
            write_text_atomic(_report_path(export, force), output, replace=force)
            click.echo(f"Analytics exported to {export}")
        else:
            click.echo(output, nl=format != "csv")

    except Exception as e:
        raise click.ClickException(f"Error generating analytics: {e}") from e


def _format_analytics_report(report: AnalyticsReport) -> str:
    """Format analytics report for console display"""
    output = []

    output.append("\n" + "=" * 60)
    output.append("📊 PRODUCTIVITY ANALYTICS OVERVIEW".center(60))
    output.append("=" * 60)

    # Summary metrics
    output.append("\n📈 KEY METRICS")
    output.append("-" * 50)

    key_metrics = [
        {"Metric": "Completion Rate", "Value": f"{report.productivity_score.completion_rate:.1f}%"},
        {"Metric": "Tasks Completed", "Value": f"{report.productivity_score.tasks_completed}"},
        {"Metric": "Productivity Score", "Value": f"{report.productivity_score.overall_score:.1f}/100"},
        {"Metric": "Focus Score", "Value": f"{report.productivity_score.focus_score:.1f}/100"},
    ]

    output.append(format_table(key_metrics, tablefmt="simple"))

    # Task patterns
    if report.patterns:
        output.append("\n🔍 TASK PATTERNS")
        output.append("-" * 50)

        pattern_data = []
        for pattern in report.patterns:
            pattern_data.append(
                {
                    "Pattern": pattern.pattern_type,
                    "Frequency": f"{pattern.frequency}%",
                    "Confidence": f"{pattern.confidence:.1f}",
                    "Description": pattern.description[:60] + "..."
                    if len(pattern.description) > 60
                    else pattern.description,
                }
            )

        output.append(format_table(pattern_data, tablefmt="simple"))

    # Insights
    if report.insights:
        output.append("\n💡 KEY INSIGHTS")
        output.append("-" * 50)

        for insight in report.insights:
            icon_map = {"strength": "💪", "weakness": "⚠️", "opportunity": "🎯", "trend": "📊"}
            icon = icon_map.get(insight.insight_type, "💡")
            output.append(f"{icon} {insight.title}: {insight.description}")
        output.append("")

    # Time-based analysis
    if isinstance(report.completion_by_hour, dict) and any(report.completion_by_hour.values()):
        output.append("\n⏰ PEAK PRODUCTIVITY HOURS")
        output.append("-" * 50)

        sorted_hours = sorted(report.completion_by_hour.items(), key=lambda x: x[1], reverse=True)[:5]
        for hour, count in sorted_hours:
            bar = "█" * min(int(count / max(report.completion_by_hour.values()) * 20), 20)
            output.append(f"{hour:02d}:00 {bar} ({count} tasks)")
        output.append("")

    # Recommendations
    if hasattr(report, "recommendations") and report.recommendations:
        output.append("\n🎯 RECOMMENDATIONS")
        output.append("-" * 50)

        for i, rec in enumerate(report.recommendations, 1):
            output.append(f"{i}. {rec}")
        output.append("")

    return "\n".join(output)


@analytics_cli.command(name="time")
@click.option(
    "--period",
    "-p",
    type=click.Choice(["today", "yesterday", "week", "month"]),
    default="week",
    help="Time period to analyze",
)
@click.option("--project", help="Filter by project")
@click.option("--tag", help="Filter by tag")
@click.option("--heatmap", is_flag=True, help="Show productivity heatmap")
def time_analytics(period: str, project: Optional[str], tag: Optional[str], heatmap: bool):
    """Review tracked hours for a calendar period, optionally filtered by project or tag."""
    timeframe = {
        "today": AnalyticsTimeframe.DAILY,
        "yesterday": AnalyticsTimeframe.DAILY,
        "week": AnalyticsTimeframe.WEEKLY,
        "month": AnalyticsTimeframe.MONTHLY,
    }[period]
    end = datetime.now()
    if period == "yesterday":
        end = end.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(microseconds=1)
    try:
        report = TimeAnalyzer(TimeTracker()).generate_time_report(timeframe, end, project=project, tag=tag)
    except (ValueError, KeyError, TypeError) as exc:
        raise click.ClickException(f"Cannot read time records: {exc}") from exc
    click.echo(f"Tracked time  /  {period}")
    click.echo(f"Total time tracked: {report.total_work_hours:.2f} hours")
    click.echo(f"Daily average: {report.average_daily_hours:.2f} hours")
    if report.most_productive_day:
        click.echo(f"Most hours: {report.most_productive_day}")
    allocation = report.time_allocation
    for heading, breakdown in (("Project", allocation.project_breakdown), ("Tag", allocation.tag_breakdown)):
        if breakdown:
            rows = [
                {heading: name, "Hours": f"{hours:.2f}"}
                for name, hours in sorted(breakdown.items(), key=lambda item: -item[1])
            ]
            click.echo(format_table(rows, tablefmt="simple"))
    if heatmap:
        _display_heatmap(report.productivity_heatmap)


def _display_heatmap(heatmap: ProductivityHeatmap):
    """Roll date/hour data up by weekday and fit a standard terminal."""
    totals = [[0.0] * 24 for _ in range(7)]
    for day, values in heatmap.data.items():
        weekday = datetime.fromisoformat(day).weekday()
        for hour, value in values.items():
            totals[weekday][int(hour)] += value
    peak = max(map(max, totals))
    if not peak:
        click.echo("No productivity data available")
        return
    click.echo("     " + "".join(f"{h:3d}" for h in range(24)))
    for day, row in zip(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), totals):
        click.echo(
            f"{day}  " + "".join(f"{' .:+#'[max(1, round(value / peak * 4))] if value else ' ':>3}" for value in row)
        )
    click.echo("Activity from low to high   .  :  +  #")


@analytics_cli.command(name="projects")
@click.option("--project", help="Specific project to analyze")
@click.option("--all", "-a", is_flag=True, help="Show all projects")
def project_analytics(project: Optional[str], all: bool):
    """Summarize project totals. Use --all for details on each project."""
    if project and all:
        raise click.UsageError("Choose --project or --all.")
    groups = defaultdict(list)
    for todo in get_all_todos():
        if not project or todo.project == project:
            groups[todo.project].append(todo)
    if not groups:
        if project:
            raise click.ClickException(f"No tasks found for project '{project}'.")
        click.echo("No projects found")
        return
    rows = []
    for name, todos in sorted(groups.items()):
        done = sum(t.completed for t in todos)
        rows.append(
            {
                "Project": name,
                "Total": len(todos),
                "Open": sum(t.is_open() for t in todos),
                "Done": done,
                "Late": sum(t.is_overdue() for t in todos),
                "Progress": f"{done / len(todos):.0%}",
            }
        )
    click.echo(format_table(rows, tablefmt="simple"))
    if project or all:
        analyzer = ProjectAnalyzer()
        for name, todos in sorted(groups.items()):
            dashboard = analyzer.generate_project_dashboard(name, todos)
            click.echo(f"\n{name}  /  open tasks and activity this month")
            click.echo(f"{dashboard.blocked_tasks} blocked   {dashboard.active_contributors} contributors")
            if dashboard.average_task_completion_time is not None:
                click.echo(f"Average time to complete: {dashboard.average_task_completion_time:.1f} hours")
            for insight in analyzer.get_project_insights(dashboard):
                click.echo(f"  {insight}")


@analytics_cli.command(name="dashboard")
@click.option("--name", help="Dashboard name")
@click.option("--create", is_flag=True, help="Create a new dashboard")
@click.option("--list", "list_dashboards", is_flag=True, help="List all dashboards")
@click.pass_context
def dashboard_command(ctx: click.Context, name: str | None, create: bool, list_dashboards: bool):
    """Show a custom dashboard or add a new one."""
    from .dashboard_commands import list_dashboards as show_list
    from .dashboard_commands import show_dashboard

    if list_dashboards:
        if create or name:
            raise click.UsageError("Use --list by itself.")
        return ctx.invoke(show_list)
    if not name:
        raise click.UsageError("Provide --name or --list.")
    manager = DashboardManager()
    names = {item["name"].casefold() for item in manager.list_dashboards()}
    if not create:
        if name.casefold() not in names:
            raise click.ClickException(f"Dashboard '{name}' not found.")
        return ctx.invoke(show_dashboard, name=name)
    if name.casefold() in names:
        raise click.ClickException(f"Dashboard '{name}' already exists.")
    widgets = []
    while True:
        title = click.prompt("Widget title (or 'done' to finish)")
        if title.casefold() == "done":
            break
        source = click.prompt("Data source", type=click.Choice(list(manager.data_sources)))
        kind = click.prompt("Widget type", type=click.Choice([t.value for t in WidgetType]), default="metric")
        widgets.append(manager.create_widget(WidgetType(kind), title, source))
    dashboard = manager.create_dashboard(name)
    for widget in widgets:
        dashboard.add_widget(widget)
    manager.save_dashboard(dashboard)
    click.echo(f"Created dashboard '{name}'")


@analytics_cli.command(name="export")
@click.argument("type", type=click.Choice(["analytics", "time", "projects", "all"]))
@click.option("--format", "-f", type=click.Choice(["json", "csv"]), default="json", help="Export format")
@click.option("--output", "-o", type=click.Path(), help="Output file")
@click.option(
    "--timeframe",
    "-t",
    type=click.Choice(["daily", "weekly", "monthly", "yearly"]),
    default="monthly",
    help="Timeframe for export",
)
@click.option("--force", is_flag=True, help="Replace an existing report.")
def export_analytics(type: str, format: str, output: Optional[str], timeframe: str, force: bool):
    """Export analytics data in various formats"""

    try:
        todos = get_all_todos()

        export_data = {}

        if type in ["analytics", "all"]:
            analyzer = ProductivityAnalyzer()
            report = analyzer.analyze_productivity(todos, AnalyticsTimeframe(timeframe))
            export_data["analytics"] = report.to_dict()

        if type in ["time", "all"]:
            time_report = TimeAnalyzer(TimeTracker()).generate_time_report(AnalyticsTimeframe(timeframe))
            export_data["time_tracking"] = time_report.to_dict()

        if type in ["projects", "all"]:
            project_analyzer = ProjectAnalyzer()
            projects = defaultdict(list)
            for task in todos:
                projects[task.project].append(task)
            project_data = {}
            for project, project_todos in sorted(projects.items()):
                dashboard = project_analyzer.generate_project_dashboard(
                    project, project_todos, AnalyticsTimeframe(timeframe)
                )
                project_data[project] = dashboard.to_dict()

            export_data["projects"] = project_data

        # Generate filename if not provided
        if not output:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output = f"todo_analytics_{type}_{timestamp}.{format}"

        target = _report_path(output, force)
        if format == "json":
            write_text_atomic(target, json.dumps(export_data, indent=2, default=str), replace=force)
        else:
            _export_to_csv(export_data, target, replace=force)

        click.echo(f"Analytics exported to: {output}")

    except Exception as e:
        raise click.ClickException(f"Error exporting analytics: {e}") from e


def _report_path(path, force):
    from pathlib import Path

    target = Path(path).expanduser().absolute()
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("Choose a regular file for the report.")
    if target.resolve().is_relative_to((Path(get_config().data_dir) / "projects").resolve()):
        raise ValueError("Choose a destination outside the live project directory.")
    if target.exists() and not force:
        raise ValueError(f"{target} already exists. Choose a new filename or pass --force.")
    return target


def _export_to_csv(data: Dict[str, Any], output_path: str, *, replace: bool = True):
    """Write one row per scalar with its section and nested metric path."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, quoting=csv.QUOTE_NONNUMERIC)
    writer.writerow(["section", "metric", "value"])

    def emit(section, path, value):
        if isinstance(value, dict):
            for key, child in value.items():
                emit(section, [*path, str(key)], child)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                emit(section, [*path, str(index)], child)
        else:
            writer.writerow([spreadsheet_field(section), spreadsheet_field(".".join(path)), spreadsheet_field(value)])

    for section, value in data.items():
        emit(section.upper(), [], value)
    write_text_atomic(Path(output_path), buffer.getvalue(), replace=replace)


# Plugin management commands
@analytics_cli.group(name="plugins")
def plugins_cli():
    """Plugin management for analytics"""
    pass


@plugins_cli.command(name="list")
@click.option("--type", "plugin_type", type=click.Choice([t.value for t in PluginType]), help="Filter by plugin type")
@click.option("--status", type=click.Choice([s.value for s in PluginStatus]), help="Filter by plugin status")
def list_plugins(plugin_type: Optional[str], status: Optional[str]):
    """List installed plugins"""

    try:
        manager = PluginManager()
        plugins = manager.list_plugins()

        # Apply filters
        if plugin_type:
            plugins = [p for p in plugins if p.plugin_type.value == plugin_type]

        if status:
            plugins = [p for p in plugins if p.status.value == status]

        if not plugins:
            click.echo("No plugins found matching criteria")
            return

        print_section("🧩 INSTALLED PLUGINS")

        plugin_data = []
        for plugin in plugins:
            status_emoji = {"enabled": "✅", "disabled": "⏸️", "error": "❌", "loading": "⏳"}.get(
                plugin.status.value, "❓"
            )

            plugin_data.append(
                {
                    "Name": plugin.name,
                    "ID": plugin.id,
                    "Version": plugin.version,
                    "Type": plugin.plugin_type.value,
                    "Status": f"{status_emoji} {plugin.status.value}",
                    "Author": plugin.author,
                }
            )

        click.echo(format_table(plugin_data, tablefmt="grid"))

    except Exception as e:
        raise click.ClickException(f"Error listing plugins: {e}") from e


@plugins_cli.command(name="install")
@click.argument("path", type=click.Path(exists=True))
def install_plugin(path: str):
    """Install a plugin from directory"""

    try:
        manager = PluginManager()

        if manager.install_plugin(path):
            click.echo("✅ Plugin installed successfully")
        else:
            raise ValueError("Plugin installation failed.")

    except Exception as e:
        raise click.ClickException(f"Error installing plugin: {e}") from e


@plugins_cli.command(name="enable")
@click.argument("plugin_id")
def enable_plugin(plugin_id: str):
    """Enable a plugin"""

    try:
        manager = PluginManager()

        if manager.enable_plugin(plugin_id):
            click.echo(f"✅ Plugin '{plugin_id}' enabled")
        else:
            raise ValueError(f"Could not enable plugin '{plugin_id}'.")

    except Exception as e:
        raise click.ClickException(f"Error enabling plugin: {e}") from e


@plugins_cli.command(name="disable")
@click.argument("plugin_id")
def disable_plugin(plugin_id: str):
    """Disable a plugin"""

    try:
        manager = PluginManager()

        if manager.disable_plugin(plugin_id):
            click.echo(f"⏸️  Plugin '{plugin_id}' disabled")
        else:
            raise ValueError(f"Could not disable plugin '{plugin_id}'.")

    except Exception as e:
        raise click.ClickException(f"Error disabling plugin: {e}") from e


# Add all command groups to main analytics CLI
def get_analytics_commands():
    """Get all analytics CLI commands"""
    return analytics_cli


if __name__ == "__main__":
    analytics_cli()
