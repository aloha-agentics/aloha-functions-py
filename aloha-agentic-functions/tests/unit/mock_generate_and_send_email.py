import base64
import importlib.util
import json
from unittest.mock import Mock, create_autospec

import azure.functions as func
import pytest
from aloha_api.generator import Generator
from azure.storage.queue import QueueClient

import generate_and_send_email as function
from tests.integration import functions_host, local_generate_and_send_email

GENERATED = """<!-- SUBJECT: Hello Test User -->
<!-- IMAGE_PROMPT: A sunny beach -->
<html><body>
<p>Hi Test User</p>
</body></html>"""

ENV = {
    "ALOHA_TEST_CLIENT_ID": "c1",
    "ALOHA_TEST_ENROLLMENT_ID": "e1",
    "ALOHA_TEST_TEMPLATE_ID": "t1",
    "ALOHA_TEST_FROM_ADDRESS": "sender@example.com",
    "ALOHA_TEST_TO_ADDRESS": "recipient@example.com",
}


def queue_message(body):
    return func.QueueMessage(id="test-id", body=json.dumps(body).encode("utf-8"))


def load_email_app_send_email():
    """Load the email Function App's send_email module, which consumes the messages this function queues."""
    path = functions_host.ROOT.parent / "aloha-email-functions" / "send_email" / "__init__.py"
    spec = importlib.util.spec_from_file_location("email_app_send_email", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def accept_addresses(monkeypatch):
    monkeypatch.setattr("aloha_email.email_address.validate_email", lambda value, **kwargs: None)


@pytest.fixture
def message(monkeypatch):
    monkeypatch.delenv("ALOHA_TEST_CC_ADDRESS", raising=False)
    monkeypatch.delenv("ALOHA_TEST_REPLY_TO_ADDRESS", raising=False)
    return local_generate_and_send_email.build_message(ENV)


@pytest.fixture
def services(monkeypatch, accept_addresses):
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "test-key")
    monkeypatch.setenv("AzureWebJobsStorage", "UseDevelopmentStorage=true")
    monkeypatch.setenv("ALOHA_SEND_EMAIL_QUEUE", "send-email-queue")
    generator = create_autospec(Generator)
    generator.from_api_key.return_value = create_autospec(Generator, instance=True)
    generator.from_api_key.return_value.generate_text.return_value = GENERATED
    queue = create_autospec(QueueClient)
    monkeypatch.setattr(function, "Generator", generator)
    monkeypatch.setattr(function, "QueueClient", queue)
    return Mock(generator=generator, queue=queue)


def queued_messages(queue):
    sent = queue.from_connection_string.return_value.send_message.call_args_list
    return [json.loads(base64.b64decode(call.args[0])) for call in sent]


def test_extract_email_parts():
    assert function.extract_email_parts(GENERATED) == ("Hello Test User", "A sunny beach", "<p>Hi Test User</p>")


def test_extract_email_parts_defaults_to_empty_strings():
    assert function.extract_email_parts("no markers") == ("", "", "")


def test_generated_email_is_queued_for_send_email(services, message):
    function.main(queue_message(message))

    services.generator.from_api_key.assert_called_once_with("test-key")
    services.generator.from_api_key.return_value.generate_text.assert_called_once_with(
        "c1", "t1", message["merge_fields"]
    )
    services.queue.from_connection_string.assert_called_once_with("UseDevelopmentStorage=true", "send-email-queue")
    [queued] = queued_messages(services.queue)
    assert queued["correlation_id"] == message["correlation_id"]
    assert queued["enrollment_id"] == "e1"
    assert queued["client_id"] == "c1"
    assert queued["email"]["subject"] == "Hello Test User"
    assert queued["email"]["body"] == "<p>Hi Test User</p>"
    assert queued["email"]["from_address"]["address"] == "sender@example.com"
    assert [address["address"] for address in queued["email"]["to_addresses"]] == ["recipient@example.com"]


def test_queued_message_is_accepted_by_the_email_app(services, message):
    send_email = load_email_app_send_email()

    function.main(queue_message(message))

    [queued] = queued_messages(services.queue)
    accepted = send_email.SendEmailMessage.model_validate(queued)
    accepted.email.ensure_sendable()
    assert accepted.correlation_id == message["correlation_id"]
    assert accepted.email.subject == "Hello Test User"


def test_missing_send_email_queue_fails_before_generating(services, message, monkeypatch):
    monkeypatch.delenv("ALOHA_SEND_EMAIL_QUEUE")

    with pytest.raises(RuntimeError, match="ALOHA_SEND_EMAIL_QUEUE"):
        function.main(queue_message(message))

    services.generator.from_api_key.assert_not_called()


def test_invalid_recipient_is_rejected_before_generating(services, message, monkeypatch):
    def validate_address(value, **kwargs):
        if value == "invalid":
            raise ValueError("invalid address")

    monkeypatch.setattr("aloha_email.email_address.validate_email", validate_address)
    message["to_addresses"] = [{"address": "invalid"}]

    with pytest.raises(ValueError, match="at least one To"):
        function.main(queue_message(message))

    services.generator.from_api_key.assert_not_called()
    services.queue.from_connection_string.assert_not_called()


def test_message_without_template_id_is_rejected(services, message):
    del message["template_id"]

    with pytest.raises(ValueError, match="template_id"):
        function.main(queue_message(message))

    services.generator.from_api_key.assert_not_called()


def test_build_message_includes_optional_addresses(monkeypatch):
    monkeypatch.setenv("ALOHA_TEST_CC_ADDRESS", "cc@example.com")
    monkeypatch.setenv("ALOHA_TEST_REPLY_TO_ADDRESS", "reply@example.com")

    built = local_generate_and_send_email.build_message(ENV)

    assert built["cc_addresses"] == [{"address": "cc@example.com"}]
    assert built["reply_to_address"]["address"] == "reply@example.com"


@pytest.mark.parametrize("missing", local_generate_and_send_email.REQUIRED)
def test_integration_skips_without_required_settings(monkeypatch, missing):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv(missing)
    with pytest.raises(pytest.skip.Exception, match=missing):
        local_generate_and_send_email.test_generate_and_send_email_integration()


def test_integration_runs_with_required_settings(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    run = Mock()
    monkeypatch.setattr(local_generate_and_send_email, "run_local_generate_and_send_email_test", run)
    local_generate_and_send_email.test_generate_and_send_email_integration()
    [sent] = run.call_args.args
    assert sent["to_addresses"][0]["address"] == "recipient@example.com"
    assert sent["template_id"] == "t1"
