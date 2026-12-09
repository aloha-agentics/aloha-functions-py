"""Integration test for generate_and_send_email using Azurite and the Aloha API.

Generates the email with the live API. The resulting send_email message goes to an isolated local queue,
so no email is sent.
"""

import os
from uuid import uuid4

from tests.integration.functions_host import (
    local_functions_host, receive_messages, require_env, send_message, unique_queue_name,
)

REQUIRED = (
    "ALOHA_TEST_CLIENT_ID",
    "ALOHA_TEST_ENROLLMENT_ID",
    "ALOHA_TEST_TEMPLATE_ID",
    "ALOHA_TEST_FROM_ADDRESS",
    "ALOHA_TEST_TO_ADDRESS",
)


def build_message(env):
    cc_address = os.environ.get("ALOHA_TEST_CC_ADDRESS")
    reply_to_address = os.environ.get("ALOHA_TEST_REPLY_TO_ADDRESS")
    return {
        "correlation_id": str(uuid4()),
        "template_id": env["ALOHA_TEST_TEMPLATE_ID"],
        "enrollment_id": env["ALOHA_TEST_ENROLLMENT_ID"],
        "client_id": env["ALOHA_TEST_CLIENT_ID"],
        "from_address": {"address": env["ALOHA_TEST_FROM_ADDRESS"], "name": "Aloha Support"},
        "reply_to_address": {"address": reply_to_address, "name": "Test Reply-To"} if reply_to_address else None,
        "to_addresses": [{"address": env["ALOHA_TEST_TO_ADDRESS"], "name": "Test Recipient"}],
        "cc_addresses": [{"address": cc_address}] if cc_address else [],
        "bcc_addresses": [],
        "merge_fields": {"first_name": "Test User", "business_type": "Real Estate", "tags": "agent recruiting"},
    }


def run_local_generate_and_send_email_test(message):
    from generate_and_send_email.models import SendEmailQueueMessage

    input_queue = unique_queue_name("generate_and_send_email")
    output_queue = unique_queue_name("send_email")
    settings = {"ALOHA_GENERATE_AND_SEND_EMAIL_QUEUE": input_queue, "ALOHA_SEND_EMAIL_QUEUE": output_queue}
    with local_functions_host("generate_and_send_email", settings, [input_queue, output_queue]) as host:
        send_message(input_queue, message)
        host.wait_for_execution()
        queued = receive_messages(output_queue)

    assert len(queued) == 1
    result = SendEmailQueueMessage.model_validate(queued[0])
    assert result.correlation_id == message["correlation_id"]
    assert result.enrollment_id == message["enrollment_id"]
    assert result.email.to_addresses[0].address == message["to_addresses"][0]["address"]
    assert result.email.subject, "The generated email has no subject."
    assert result.email.body, "The generated email has no body."
    print(f"Queued a send_email message with subject {result.email.subject!r}.", flush=True)


def test_generate_and_send_email_integration():
    run_local_generate_and_send_email_test(build_message(require_env(*REQUIRED)))
