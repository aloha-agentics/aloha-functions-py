import base64
import io
import json
import threading
from unittest.mock import Mock

import pytest
from azure.storage.queue import TextBase64EncodePolicy

import send_email
from send_email import SendEmailMessage
from tests.integration import local_send_email


@pytest.fixture
def accept_addresses(monkeypatch):
    monkeypatch.setattr("aloha_email.email_address.validate_email", lambda value, **kwargs: None)


def test_message_matches_trigger_and_is_base64_encoded(accept_addresses):
    message = local_send_email.build_message("sender@example.com", "recipient@example.com")
    validated = SendEmailMessage.model_validate(message)
    validated.email.ensure_sendable()

    assert validated.email.from_address.address == "sender@example.com"
    assert validated.email.to_addresses[0].address == "recipient@example.com"
    assert validated.correlation_id == validated.email.correlation_id
    encoded = TextBase64EncodePolicy().encode(content=json.dumps(message))
    assert json.loads(base64.b64decode(encoded)) == message


def test_invalid_recipient_is_rejected(monkeypatch):
    message = local_send_email.build_message("sender@example.com", "invalid")

    def validate_address(value, **kwargs):
        if value == "invalid":
            raise ValueError("invalid address")

    monkeypatch.setattr("aloha_email.email_address.validate_email", validate_address)
    validated = SendEmailMessage.model_validate(message)
    with pytest.raises(ValueError, match="at least one To"):
        validated.email.ensure_sendable()


def test_environment_key_takes_precedence(monkeypatch):
    monkeypatch.setenv("ALOHA_SENDGRID_API_KEY", "test-key")
    assert local_send_email.get_api_key() == "test-key"


@pytest.mark.parametrize(
    ("sender", "recipient"),
    [(None, None), ("sender@example.com", None), (None, "recipient@example.com"), ("", "recipient@example.com")],
)
def test_integration_skips_without_both_addresses(monkeypatch, sender, recipient):
    for name, value in (("ALOHA_TEST_EMAIL_FROM", sender), ("ALOHA_TEST_EMAIL_TO", recipient)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    with pytest.raises(pytest.skip.Exception, match="ALOHA_TEST_EMAIL_FROM and ALOHA_TEST_EMAIL_TO"):
        local_send_email.test_send_email_integration()


def test_integration_runs_with_both_addresses(monkeypatch):
    monkeypatch.setenv("ALOHA_TEST_EMAIL_FROM", "sender@example.com")
    monkeypatch.setenv("ALOHA_TEST_EMAIL_TO", "recipient@example.com")
    monkeypatch.delenv("ALOHA_TEST_SEND_EMAIL", raising=False)
    run = Mock()
    monkeypatch.setattr(local_send_email, "run_local_email_test", run)
    local_send_email.test_send_email_integration()
    run.assert_called_once_with("sender@example.com", "recipient@example.com")


def test_function_passes_message_to_email_sender(accept_addresses, monkeypatch):
    body = local_send_email.build_message("sender@example.com", "recipient@example.com")
    message = Mock(id="queue-message", get_body=Mock(return_value=json.dumps(body).encode()))
    send = Mock(return_value=True)
    monkeypatch.setattr(send_email, "send_email", send)
    send_email.main(message)
    assert send.call_args.args[0].to_addresses[0].address == "recipient@example.com"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("successfully sent email for enrollment local-test, message_id: test-id\n", True),
        ("failed to send email for enrollment local-test, message_id: test-id\n", False),
        ("Error processing queue message\n", False),
    ],
)
def test_integration_recognizes_function_result(line, expected):
    result = []
    ready = threading.Event()
    local_send_email.read_host_output(io.StringIO(line), "test-id", result, ready)
    assert ready.is_set()
    assert result == [expected]


def test_integration_ignores_other_correlations():
    result = []
    ready = threading.Event()
    line = "successfully sent email for enrollment local-test, message_id: other-id\n"
    local_send_email.read_host_output(io.StringIO(line), "test-id", result, ready)
    assert not ready.is_set()
    assert result == []
