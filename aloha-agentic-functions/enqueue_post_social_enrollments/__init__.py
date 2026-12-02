import base64
import datetime
import json
import logging
import os
from typing import List

import azure.functions as func
from azure.storage.queue import QueueClient
from aloha_api.agentic_enrollment import AgenticEnrollment


def main(timer_request: func.TimerRequest) -> None:
    function = '(aloha) enqueue_post_social_enrollments'
    try:
        utc_timestamp = datetime.datetime.now(datetime.timezone.utc).replace(
            tzinfo=datetime.timezone.utc).isoformat()
        logging.info(f'{function}: timer trigger at {utc_timestamp}')

        from aloha_api.enrollments import Enrollments
        from aloha_api.agentic_enrollment import AgenticEnrollment
        from aloha_api.enrollment_enums import AgenticAction, ImageSource

        logging.debug(f'{function}: aloha_api packages loaded')
        api_key = os.environ.get("ALOHA_INTERNAL_API_KEY")
        if not api_key:
            logging.error(f'{function}: missing API key')
            return

        queue_connection_string = os.environ.get("AzureWebJobsStorage")
        if not queue_connection_string:
            logging.error(f'{function}: Missing connection string')
            return

        generated_image_queue_name = os.environ.get("ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE")
        if not generated_image_queue_name:
            logging.error(f'{function}: missing ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE setting')
            return

        gallery_image_queue_name = os.environ.get("ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE")
        if not gallery_image_queue_name:
            logging.error(f'{function}: missing ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE setting')
            return

        enrollments = Enrollments(api_key)

        if not enrollments:
            logging.error(f'{function}: No enrollments available, unable to queue messages')
            return

        social_enrollments_generate_images = enrollments.get_active_enrollments(AgenticAction.PostSocialMedia,
                                                                       ImageSource.Generate)
        logging.debug(f'{function}: enrollments with generate image: {len(social_enrollments_generate_images)}')
        send_messages(queue_connection_string, generated_image_queue_name, social_enrollments_generate_images)

        social_enrollments_gallery_images = enrollments.get_active_enrollments(AgenticAction.PostSocialMedia,
                                                                        ImageSource.Gallery)
        logging.debug(f'{function}: enrollments with gallery image: {len(social_enrollments_gallery_images)}')
        send_messages(queue_connection_string, gallery_image_queue_name, social_enrollments_gallery_images)


    except Exception as e:
        logging.error(e)
        logging.error(f'{function} an error occurred', exc_info=True)


def send_messages(queue_connection_string: str, queue_name: str, enrollments: List[AgenticEnrollment]):
    function = '(ai) send_messages'
    try:
        queue_client = QueueClient.from_connection_string(queue_connection_string, queue_name)

        for enrollment in enrollments:
            send_message(queue_client, enrollment)

    except Exception as e:
        logging.error(e)
        logging.error(f'{function} an error occurred for {queue_name}', exc_info=True)


def send_message(queue_client: QueueClient, enrollment: AgenticEnrollment):
    function = '(ai) send_message'
    client_id = None
    queue_name = ''
    try:
        queue_name = queue_client.queue_name
        client_id = enrollment.get_client_id()

        if client_id is None:
            logging.warning("Enrollment missing client_idj - unable to process")
            return

        enrollment_id = enrollment.get_enrollment_id()
        if enrollment_id is None:
            logging.warning(f'Enrollment for client_id {client_id} missing enrollment_id - unable to process')
            return

        message = json.dumps(
            {
                "client_id": client_id,
                "enrollment_id": enrollment_id
            }
        )

        encoded_message = base64.b64encode(message.encode("utf-8")).decode("utf-8")
        queue_client.send_message(encoded_message)
        logging.info(f'{function}: Sent message to {queue_client.queue_name} for client_id: {client_id}')

    except Exception as e:
        logging.error(e)
        logging.error(f'{function} an error occurred sending message to {queue_name} for {client_id}', exc_info=True)