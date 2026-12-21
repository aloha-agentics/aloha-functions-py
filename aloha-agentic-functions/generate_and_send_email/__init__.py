import base64
import logging
import azure.functions as func
import os
from aloha_email.email import Email, EmailEnvelope
from azure.storage.queue import QueueClient
from aloha_api.generator import Generator
from .models import GenerateAndSendEmailMessage, SendEmailQueueMessage
from .queue_messages import build_send_email_message

def extract_email_parts(text: str):
    import re
    # Extract SUBJECT
    subject_match = re.search(r"<!--\s*SUBJECT:\s*(.*?)\s*-->", text, re.DOTALL)
    subject = subject_match.group(1).strip() if subject_match else ""

    # Extract IMAGE_PROMPT
    image_match = re.search(r"<!--\s*IMAGE_PROMPT:\s*(.*?)\s*-->", text, re.DOTALL)
    image_prompt = image_match.group(1).strip() if image_match else ""

    # Extract BODY (everything inside <body>...</body>)
    body_match = re.search(r"<body>(.*?)</body>", text, re.DOTALL | re.IGNORECASE)
    body = body_match.group(1).strip() if body_match else ""

    return subject, image_prompt, body

def main(msg: func.QueueMessage) -> None:
    function = "(aloha) generate_and_send_email"

    try:
        # Fail before generating content so the message is retried once configuration is fixed.
        send_email_queue_name = os.environ.get("ALOHA_SEND_EMAIL_QUEUE")
        if not send_email_queue_name:
            raise RuntimeError("missing ALOHA_SEND_EMAIL_QUEUE setting")

        message_body = msg.get_body().decode("utf-8")
        logging.info(f"{function}: Received message")

        # Parse input
        msg_model = GenerateAndSendEmailMessage.model_validate_json(message_body)

        # Build + validate envelope
        envelope = EmailEnvelope.model_validate(
            msg_model.model_dump()
        )
        envelope.ensure_sendable()

        # Build email
        email = Email()
        email.apply_envelope(envelope)

        # Generate content
        generator = Generator.from_api_key(os.environ.get("ALOHA_INTERNAL_API_KEY"))
        result = generator.generate_text(
            msg_model.client_id,
            msg_model.template_id,
            msg_model.merge_fields,
        )

        subject, _, body = extract_email_parts(result)
        email.subject = subject
        email.body = body

        # Enqueue
        serialized = build_send_email_message(msg_model, email)
        encoded_message = base64.b64encode(serialized.encode("utf-8")).decode("utf-8")
        queue_client = QueueClient.from_connection_string(
            os.environ["AzureWebJobsStorage"],
            send_email_queue_name,
        )

        queue_client.send_message(encoded_message)
        return

    except ValueError as e:
        # Business-rule failure → stop cleanly
        logging.error(f"{function}: Dropping message. {e}")
        raise

    except Exception:
        # Structural/system failure → retry
        logging.exception(f"{function}: Unexpected error")
        raise









