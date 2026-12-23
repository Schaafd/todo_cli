"""All notification deliveries, credentials and destinations are local fakes."""

import json
from unittest.mock import MagicMock

import keyring
import pytest
from click.testing import CliRunner

from todo_cli.cli.tasks import main
from todo_cli.services import notifications


@pytest.fixture
def mail(monkeypatch, isolated_cli_config):
    path, data, _ = isolated_cli_config
    monkeypatch.delenv("TODO_SMTP_PASSWORD", raising=False)
    smtp = MagicMock()
    smtp.return_value.__enter__.return_value.send_message.return_value = {}
    monkeypatch.setattr(notifications.smtplib, "SMTP", smtp)
    monkeypatch.setattr(
        notifications.DesktopNotificationDelivery, "send", lambda *args: pytest.fail("Unexpected desktop delivery")
    )
    vault = {}
    monkeypatch.setattr(keyring, "get_password", lambda service, user: vault.get((service, user)))
    monkeypatch.setattr(
        keyring, "set_password", lambda service, user, secret: vault.__setitem__((service, user), secret)
    )

    def run(*args, **kwargs):
        return CliRunner().invoke(main, ["--config", str(path), "notify", *args], **kwargs)

    configured = run(
        "config",
        "--email",
        "--no-desktop",
        "--no-quiet",
        "--email-address",
        "user@example.test",
        "--smtp-server",
        "mail.example.test",
        "--smtp-username",
        "user",
        "--smtp-password",
        "dummy-value",
    )
    assert configured.exit_code == 0, configured.output
    return run, data, smtp


def test_secret_not_serialized_and_email_test_actually_attempts_delivery(mail):
    run, data, smtp = mail
    prefs = (data / "notification_preferences.json").read_text()
    assert "dummy-value" not in prefs
    assert notifications.NotificationManager().is_available()["email"] is True
    result = run("test", "--title", "Plain <name>")
    assert result.exit_code == 0, result.output
    connection = smtp.return_value.__enter__.return_value
    connection.login.assert_called_once_with("user", "dummy-value")
    assert connection.send_message.call_count == 1
    message = connection.send_message.call_args.args[0]
    assert "&lt;name&gt;" in message.get_body(preferencelist=("html",)).get_content()


def test_failed_delivery_is_not_reported_as_sent(mail):
    run, _, smtp = mail
    smtp.side_effect = OSError("simulated failure")
    result = run("test")
    assert result.exit_code != 0 and "Sent test" not in result.output


def test_password_store_failure_leaves_settings_intact(mail, monkeypatch):
    run, data, _ = mail
    path = data / "notification_preferences.json"
    before = path.read_bytes()
    monkeypatch.setattr(keyring, "set_password", lambda *args: None)
    result = run("config", "--smtp-password", "unsaved-value")
    assert result.exit_code != 0
    assert "unsaved-value" not in result.output and path.read_bytes() == before


def test_preview_and_settings_never_send(mail):
    run, _, smtp = mail
    assert run("config", "--quiet-end", "25").exit_code != 0
    assert run("config", "--overdue-hours", "-1").exit_code != 0
    assert run("check", "--dry-run").exit_code == 0
    assert not smtp.called


def sample_notification():
    return notifications.Notification(
        "preview", notifications.NotificationType.DUE_SOON, notifications.NotificationPriority.NORMAL,
        "--private subject", 'Notes with “quotes”, a newline\nand a leaf 🍃',
    )


def test_desktop_keeps_private_data_out_of_macos_process_list(monkeypatch, capsys):
    alert = sample_notification()
    run = MagicMock(return_value=notifications.subprocess.CompletedProcess([], 0))
    monkeypatch.setattr(notifications.subprocess, "run", run)
    desktop = notifications.DesktopNotificationDelivery()
    desktop.platform = "darwin"
    assert desktop.send(alert)
    args = run.call_args.args[0]
    options = run.call_args.kwargs
    assert args[0] == "/usr/bin/osascript"
    assert alert.title not in str(args) and alert.message not in str(args)
    assert json.loads(options["input"]) == {"title": alert.title, "message": alert.message, "sound": True}
    assert options["timeout"] == 10
    desktop.sound = False
    assert desktop.send(alert)
    assert json.loads(run.call_args.kwargs["input"])["sound"] is False
    run.return_value = notifications.subprocess.CompletedProcess([], 1, stderr=alert.title)
    assert not desktop.send(alert)
    run.side_effect = OSError(alert.title)
    assert not desktop.send(alert)
    assert alert.title not in "".join(capsys.readouterr())


def test_linux_notification_options_end_before_title(monkeypatch):
    run = MagicMock()
    monkeypatch.setattr(notifications.subprocess, "run", run)
    desktop = notifications.DesktopNotificationDelivery()
    desktop.platform = "linux"
    alert = sample_notification()
    assert desktop.send(alert)
    assert run.call_args.args[0][-3:] == ["--", alert.title, alert.message]
    assert run.call_args.kwargs["timeout"] == 10


def test_old_preferences_never_allow_plaintext_login(mail):
    run, data, smtp = mail

    file = data / "notification_preferences.json"
    value = json.loads(file.read_bytes())
    value["smtp_use_tls"] = False
    file.write_text(json.dumps(value))
    server = smtp.return_value.__enter__.return_value
    server.starttls.side_effect = notifications.smtplib.SMTPNotSupportedError("No encryption available")
    result = run("test")
    assert not server.login.called
    assert not server.send_message.called
    assert result.exit_code != 0
    assert server.starttls.call_args.kwargs["context"].check_hostname


def test_implicit_tls_port_uses_secure_transport_from_connect(mail, monkeypatch):
    run, _, smtp = mail
    secure = MagicMock()
    server = secure.return_value.__enter__.return_value
    server.send_message.return_value = {}
    monkeypatch.setattr(notifications.smtplib, "SMTP_SSL", secure)
    assert run("config", "--smtp-port", "465").exit_code == 0
    assert run("test").exit_code == 0
    assert not smtp.called and not server.starttls.called
    assert secure.call_args.kwargs["context"].check_hostname
    assert server.login.call_count == server.send_message.call_count == 1
