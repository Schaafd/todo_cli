"""Notification CLI command group."""

import click
from rich.console import Console
from rich.markup import escape

from ..config import get_config
from ..storage import Storage
from ..theme import get_themed_console


def get_console() -> Console:
    """Get a themed console that reflects current configuration."""
    return get_themed_console()


def get_storage() -> Storage:
    """Get initialized storage instance."""
    return Storage(get_config())


@click.group()
def notify() -> None:
    """Manage notifications and notification settings."""


@notify.command()
@click.option("--test", is_flag=True, help="Test notification delivery")
def status(test: bool) -> None:
    """Show notification system status and availability."""
    from ..services import NotificationManager

    notification_manager = NotificationManager()

    get_console().print("[header]🔔 Notification System Status[/header]\n")

    prefs = notification_manager.preferences
    enabled_icon = "✅" if prefs.enabled else "❌"
    get_console().print(f"{enabled_icon} [bold]Notifications:[/bold] {'Enabled' if prefs.enabled else 'Disabled'}")

    availability = notification_manager.is_available()

    desktop_icon = "✅" if availability["desktop"] else "❌"
    desktop_enabled = "✅" if prefs.desktop_enabled else "❌"
    get_console().print(
        f"{desktop_icon} [bold]Desktop:[/bold] {'Available' if availability['desktop'] else 'Not Available'} | "
        f"{desktop_enabled} {'Enabled' if prefs.desktop_enabled else 'Disabled'}"
    )

    email_icon = "✅" if availability["email"] else "❌"
    email_enabled = "✅" if prefs.email_enabled else "❌"
    get_console().print(
        f"{email_icon} [bold]Email:[/bold] {'Available' if availability['email'] else 'Not Available'} | "
        f"{email_enabled} {'Enabled' if prefs.email_enabled else 'Disabled'}"
    )

    get_console().print("\n[subheader]Notification Types:[/subheader]")
    type_status = [
        ("Due Soon", prefs.notify_due_soon, f"{prefs.due_soon_hours}h before"),
        ("Overdue", prefs.notify_overdue, f"Every {prefs.overdue_reminder_hours}h"),
        ("Recurring Tasks", prefs.notify_recurring, "When generated"),
        ("Daily Summary", prefs.notify_daily_summary, "Once per day"),
        ("Weekly Summary", prefs.notify_weekly_summary, "Once per week"),
    ]

    for name, enabled, timing in type_status:
        icon = "✅" if enabled else "❌"
        get_console().print(f"  {icon} {name}: {timing if enabled else 'Disabled'}")

    if prefs.quiet_enabled:
        get_console().print(f"\n[muted]😴 Quiet hours: {prefs.quiet_start:02d}:00 - {prefs.quiet_end:02d}:00[/muted]")

    if test:
        get_console().print("\n[primary]📨 Testing notifications...[/primary]")
        _report_delivery(notification_manager.test_notifications())


@notify.command()
@click.option("--enabled/--disabled", default=None, help="Enable or disable notifications")
@click.option("--desktop/--no-desktop", default=None, help="Enable or disable desktop notifications")
@click.option("--email/--no-email", default=None, help="Enable or disable email notifications")
@click.option("--due-soon-hours", type=click.IntRange(min=1), help="Hours before due date to notify")
@click.option("--overdue-hours", type=click.IntRange(min=1), help="Hours between overdue reminders")
@click.option("--quiet-start", type=click.IntRange(0, 23), help="Quiet hours start (24-hour format)")
@click.option("--quiet-end", type=click.IntRange(0, 23), help="Quiet hours end (24-hour format)")
@click.option("--quiet/--no-quiet", default=None, help="Enable or disable quiet hours")
@click.option("--email-address", help="Email address for notifications")
@click.option("--smtp-server", help="SMTP server hostname")
@click.option("--smtp-port", type=click.IntRange(1, 65535), help="SMTP port. Use 587 for STARTTLS or 465 for implicit TLS.")
@click.option("--smtp-username", help="SMTP username")
@click.option(
    "--smtp-password",
    prompt="SMTP password",
    prompt_required=False,
    hide_input=True,
    help="Prompt for a password to save in the system keyring.",
)
def config(
    enabled: bool | None,
    desktop: bool | None,
    email: bool | None,
    due_soon_hours: int | None,
    overdue_hours: int | None,
    quiet_start: int | None,
    quiet_end: int | None,
    quiet: bool | None,
    email_address: str | None,
    smtp_server: str | None,
    smtp_port: int | None,
    smtp_username: str | None,
    smtp_password: str | None,
) -> None:
    """Configure notification preferences."""
    from ..services import NotificationManager

    notification_manager = NotificationManager()
    prefs = notification_manager.preferences
    changes_made = False

    if enabled is not None:
        prefs.enabled = enabled
        changes_made = True

    if desktop is not None:
        prefs.desktop_enabled = desktop
        changes_made = True

    if email is not None:
        prefs.email_enabled = email
        changes_made = True

    if due_soon_hours is not None:
        prefs.due_soon_hours = due_soon_hours
        changes_made = True

    if overdue_hours is not None:
        prefs.overdue_reminder_hours = overdue_hours
        changes_made = True

    if quiet_start is not None:
        prefs.quiet_start = quiet_start
        changes_made = True

    if quiet_end is not None:
        prefs.quiet_end = quiet_end
        changes_made = True

    if quiet is not None:
        prefs.quiet_enabled = quiet
        changes_made = True

    if email_address:
        prefs.email_address = email_address
        changes_made = True

    if smtp_server:
        if prefs.smtp_server != smtp_server:
            prefs.smtp_keyring = False
            prefs.smtp_password = None
        prefs.smtp_server = smtp_server
        changes_made = True

    if smtp_port is not None:
        prefs.smtp_port = smtp_port
        changes_made = True

    if smtp_username:
        if prefs.smtp_username != smtp_username:
            prefs.smtp_keyring = False
            prefs.smtp_password = None
        prefs.smtp_username = smtp_username
        changes_made = True

    if smtp_password:
        prefs.smtp_password = smtp_password
        changes_made = True

    if changes_made:
        notification_manager.save_preferences()
        get_console().print("[success]✅ Notification preferences updated[/success]")
    else:
        get_console().print("[yellow]No changes specified. Use --help to see available options.[/yellow]")


@notify.command()
@click.option("--limit", "-l", type=click.IntRange(min=1), default=20, help="Number of notifications to show")
@click.option(
    "--type",
    "notification_type",
    type=click.Choice(["due_soon", "overdue", "recurring_generated", "daily_summary"]),
    help="Filter by notification type",
)
def history(limit: int, notification_type: str | None) -> None:
    """Show notification history."""
    from ..services import NotificationManager, NotificationType

    notification_manager = NotificationManager()

    filter_type = NotificationType(notification_type) if notification_type else None
    notifications = notification_manager.get_notification_history(
        limit=limit,
        notification_type=filter_type,
    )

    if not notifications:
        get_console().print("[yellow]No notifications found in history.[/yellow]")
        return

    get_console().print(f"[header]📜 Notification History ({len(notifications)} recent)[/header]\n")

    for notification in notifications:
        time_str = notification.created_at.strftime("%m-%d %H:%M")
        type_icons = {
            NotificationType.DUE_SOON: "⏰",
            NotificationType.OVERDUE: "🔥",
            NotificationType.RECURRING_GENERATED: "🔄",
            NotificationType.DAILY_SUMMARY: "📈",
            NotificationType.WEEKLY_SUMMARY: "📈",
            NotificationType.MILESTONE: "🎆",
        }
        icon = type_icons.get(notification.type, "🔔")
        status_text = "✅" if notification.sent_at else "⏸️"

        get_console().print(f"{icon} {status_text} [{time_str}] [bold]{escape(notification.title)}[/bold]")
        get_console().print(f"    [muted]{escape(notification.message)}[/muted]")

        if notification.todo_id:
            get_console().print(f"    [muted]Task ID: {notification.todo_id}[/muted]")

        get_console().print()


@notify.command()
@click.option("--title", "-t", default="Test Notification", help="Test notification title")
@click.option("--message", "-m", default="This is a test from Todo CLI", help="Test notification message")
def test(title: str, message: str) -> None:
    """Send a test notification."""
    from ..services import NotificationManager

    notification_manager = NotificationManager()

    if not notification_manager.preferences.enabled:
        raise click.ClickException("Notifications are disabled. Use todo notify config --enabled.")
    results = notification_manager.test_notifications(title, message)
    _report_delivery(results)


def _report_delivery(results: dict[str, bool]) -> None:
    if not results:
        raise click.ClickException("Enable at least one delivery method first.")
    for method, sent in results.items():
        click.echo(f"{method.title()}: {'Sent' if sent else 'Not sent'}")
    if not all(results.values()):
        raise click.ClickException("Delivery failed or was suppressed. Check todo notify status and quiet hours.")


@notify.command()
@click.option("--dry-run", is_flag=True, help="Preview eligible reminders without sending anything.")
def check(dry_run: bool) -> None:
    """Check for due and overdue tasks and send notifications."""
    from ..services import NotificationManager

    notification_manager = NotificationManager()
    if not notification_manager.preferences.enabled:
        click.echo("Notifications are disabled. Enable with todo notify config --enabled.")
        return
    all_todos = get_storage().get_all_todos()
    if dry_run:
        scheduler = notification_manager.scheduler
        pending = [
            *scheduler.create_due_soon_notifications(all_todos),
            *scheduler.create_overdue_notifications(all_todos),
        ]
        eligible = [notice for notice in pending if scheduler.should_send_notification(notice)]
        click.echo(f"{len(eligible)} eligible reminders. Dry run. Nothing sent.")
        for notice in eligible:
            click.echo(f"{notice.todo_id}  {notice.message}")
        return

    get_console().print("[primary]🔍 Checking for due and overdue tasks...[/primary]")

    notifications_sent = notification_manager.check_and_send_notifications(all_todos)

    if notifications_sent > 0:
        get_console().print(f"[success]✅ Sent {notifications_sent} notification(s)[/success]")
    else:
        get_console().print("[muted]😴 No notifications needed at this time[/muted]")
