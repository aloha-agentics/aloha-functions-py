import json
import logging
import azure.functions as func
from aloha_email.email_utilities import Email, send_email


def main(msg: func.QueueMessage) -> None:
    function = "send_email_from_email_template"
    # logging.info(f"{function}: starting. Message ID: %s", msg.id)
    # try:
    #     # Decode and parse the message body
    #     encoded_body = msg.get_body()
    #     message_body = encoded_body.decode('utf-8')
    #     logging.info(f"{function}: Received message: {message_body}")
    #
    #     data = json.loads(message_body)
    #
    #     # Extract fields from the queue message
    #     message_id = data.get("message_id")
    #     client_id = data.get("client_id")
    #     msg_to = data.get("msg_to")
    #     msg_from = data.get("msg_from")
    #
    #     #send to template
    #     MERGE_FIRST_NAME = "19.first_name"
    #     MERGE_BUSINESS_TYPE = "19.customData.Business_type"
    #     MERGE_TAGS = "19.tags"
    #
    #     merge_firstName = data.get(MERGE_FIRST_NAME)
    #     merge_businessType = data.get(MERGE_BUSINESS_TYPE)
    #     merge_tags = data.get(MERGE_TAGS)
    #
    #
    #     #"19.first_name": "Test User",
    #     #"19.customData.Business_type": "real_estate",
    #    # "19.tags": "agent recruiting"
    #
    #
    #
    #
    #     if not message_id:
    #         logging.warning(f"{function}: no message_id found in message")
    #         return
    #     if not client_id:
    #         logging.warning(f"{function}: no client_id found for message_id: {message_id}")
    #         return
    #     if not msg_subject:
    #         logging.warning(f"{function}: no msg_subject found for message_id: {message_id}")
    #         return
    #     if not msg_body:
    #         logging.warning(f"{function}: no msg_body found for message_id: {message_id}")
    #         return
    #     if not msg_to:
    #         logging.warning(f"{function}: no msg_to found for message_id: {message_id}")
    #         return
    #     if not msg_from:
    #         logging.warning(f"{function}: no msg_from found for message_id: {message_id}")
    #         return
    #
    #     logging.info(f"{function}: Processing email for message_id: {message_id}")
    #
    #     # Create and fill Email object
    #     email = Email()
    #     email.subject = msg_subject
    #     email.body = msg_body
    #     email.from_address = msg_from
    #     email.to_addresses = msg_to
    #
    #     # Send the email
    #     result = send_email(email)
    #
    #     if result:
    #         logging.info(f"{function}: successfully sent email for client {client_id}, message_id: {message_id}")
    #     else:
    #         logging.warning(f"{function}: failed to send email for client {client_id}, message_id: {message_id}")

    #except Exception as e:
        #logging.error(f"{function}: Error processing queue message: {e}", exc_info=True)

