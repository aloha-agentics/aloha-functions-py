import logging
import azure.functions as func

from aloha_email.email import Email
from aloha_email.email_utilities import send_email
from pydantic import BaseModel


class SendEmailMessage(BaseModel):
    correlation_id: str
    enrollment_id: str
    email: Email

def main(msg: func.QueueMessage) -> None:
    function = "(aloha) send_email"

    message_body = ''
    logging.info(f"{function}: starting. correlation_id: %s", msg.id)

    try:
        message_body = msg.get_body().decode("utf-8")
        logging.info(f"{function}: Received message")

        msg_model = SendEmailMessage.model_validate_json(message_body)


        result = send_email(msg_model.email)

        if result:
            logging.info(
                f"{function}: successfully sent email for enrollment "
                f"{msg_model.enrollment_id}, message_id: {msg_model.correlation_id}"
            )
        else:
            logging.warning(
                f"{function}: failed to send email for enrollment "
                f"{msg_model.enrollment_id}, message_id: {msg_model.correlation_id}"
            )

    except Exception:
        logging.exception(f"{function}: Error processing queue message \n message_body: {message_body}")
        raise








