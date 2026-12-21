import json
import logging
import os

import azure.functions as func


def main(msg: func.QueueMessage) -> None:
    function = "(aloha) post_social_with_gallery_image"
    logging.info(f"{function}: starting. Message ID: %s", msg.id)
    client_id = ''

    try:
        from aloha_api.enrollments import Enrollments
        from aloha_api.social_poster_with_gallery_image import SocialPosterWithGalleryImage

        message_body = msg.get_body().decode('utf-8')
        logging.info(f"{function}: Received message: {message_body}")

        data = json.loads(message_body)
        enrollment_id = data.get("enrollment_id")
        if not enrollment_id:
            logging.warning(f"{function}: no enrollment_id for {enrollment_id} in message")
            return

        api_key = os.environ.get("ALOHA_INTERNAL_API_KEY")
        if not api_key:
            logging.warning(f"{function}: missing environment variable for api_key")
            return

        enrollments = Enrollments(api_key)
        if not enrollments:
            logging.warning(f"{function}: unable to load enrollments")
            return

        enrollment = enrollments.get_enrollment_by_id(enrollment_id)
        if not enrollment:
            logging.warning(f"{function}: no enrollment found for id {enrollment_id}")
            return

        client_id = enrollment.get_client_id()
        logging.info(f"{function}: Received enrollment message for client_id: {client_id}")

        social_enrollment = enrollment.to_social_enrollment()

        social_poster = SocialPosterWithGalleryImage(api_key)
        if social_poster.execute_for_client(social_enrollment):
            logging.info(f"{function}: successful execution for client_id: {client_id}")
        else:
            logging.warning(f'{function}: issue encountered executing for client: {client_id}')
    except Exception as e:
        logging.error(f"{function}: Error processing queue message for client {client_id}: {e}", exc_info=True)
