"""All notification deliveries, credentials and destinations are local fakes."""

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
