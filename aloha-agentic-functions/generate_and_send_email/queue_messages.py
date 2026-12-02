from aloha_email.email import Email
from .models import SendEmailQueueMessage, GenerateAndSendEmailMessage

def build_send_email_message(
    msg_model: GenerateAndSendEmailMessage,
    email: Email
) -> str:
    return SendEmailQueueMessage(
        client_id=msg_model.client_id,
        enrollment_id=msg_model.enrollment_id,
        correlation_id=msg_model.correlation_id,
        email=email,
    ).model_dump_json()
