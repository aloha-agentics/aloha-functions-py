import sys,os
import json
import unittest
sys.path.append(os.path.dirname(os.path.abspath(__file__))) #this is so that python recognizes path for send_email_from_template
# Add aloha-email-functions to path to import send_email
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'aloha-email-functions'))
import uuid
from unittest import skipIf
import azure.functions as func
from generate_and_send_email import main as generate_and_send_email
from generate_and_send_email.models import GenerateAndSendEmailMessage
from generate_and_send_email.queue_messages import build_send_email_message

from send_email import main as send_email

class MyTestCase(unittest.TestCase):

    def _build_test_message(self):
        merge_fields = {
            "first_name": "Test User",
            "business_type": "Real Estate",
            "tags": "agent recruiting"
        }

        reply_to_address = os.environ.get("ALOHA_TEST_REPLY_TO_ADDRESS")

        data = {
            "correlation_id": "-1141",
            "template_id": os.environ.get("ALOHA_TEST_TEMPLATE_ID"),
            "enrollment_id": os.environ.get("ALOHA_TEST_ENROLLMENT_ID"),
            "client_id": os.environ.get("ALOHA_TEST_CLIENT_ID"),
            "to_addresses": [
                {
                    "address": os.environ.get("ALOHA_TEST_TO_ADDRESS"),
                    "name": "Test Recipient"
                },
                {
                    "address": os.environ.get("ALOHA_TEST_CC_ADDRESS")
                }
            ],
            "from_address": {
                "address": os.environ.get("ALOHA_TEST_FROM_ADDRESS"),
                "name": "Aloha Support"
            },
            "reply_to_address": {
                "address": reply_to_address,
                "name": "Test Reply-To"
            } if reply_to_address else None,
            "cc_addresses": [],
            "bcc_addresses": [],
            "merge_fields": merge_fields
        }

        message = json.dumps(data)

        return message



    @skipIf(condition=True, reason="")
    def test_generate_and_send_email(self):

        message = self._build_test_message()
        qm = func.QueueMessage(id="", body=message.encode("utf-8"))

        # Phase A: function runs
        generate_and_send_email(qm)




    #this test is not working yet for some reason
    @skipIf(condition=False, reason="")
    def test_send_email(self):
        message = self._build_test_message()

        # Phase B: explicit downstream test
        msg_model = GenerateAndSendEmailMessage.model_validate_json(message)

        from aloha_email.email import EmailEnvelope, Email
        envelope = EmailEnvelope.model_validate(msg_model.model_dump())
        envelope.ensure_sendable()

        email = Email()
        email.apply_envelope(envelope)
        email.subject = "Test announcement"
        email.body = "Hi Test User, this is a test email."

        serialized = build_send_email_message(msg_model, email)

        qm = func.QueueMessage(id="", body=message.encode("utf-8"))
        downstream_qm = func.QueueMessage(
            id="",
            body=serialized
        )

        send_email(downstream_qm)


if __name__ == '__main__':
    unittest.main()
