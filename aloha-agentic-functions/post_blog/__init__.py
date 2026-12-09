import json
import logging
import os

import azure.functions as func


def main(msg: func.QueueMessage) -> None:
    function = "(aloha) post_blog"
    logging.info(f"{function}: starting. Message ID: %s", msg.id)
    client_id = ''
    enrollment_id = ''

    try:
        from aloha_api.enrollments import Enrollments
        from aloha_api.social import Social
        from aloha_blog.blog_post import BlogPostResult
        from aloha_api.blog_poster import BlogPoster

        result = None
        social = None

        def post_link_to_linkedin():
            inner_function = "post_blog.post_link_to_linkedin"
            if not result:
                raise TypeError(f'{inner_function}: result is None')
            if not social:
                raise TypeError(f'{inner_function}: social is None')

            li_post = social.post_link_to_linkedin(
                client_id=client_id,
                link_url=result.url,
                text=result.title
            )
            if li_post:
                logging.info(f'{inner_function}: posted {result.url} to linkedin for {client_id}')
            else:
                logging.warning(f'{inner_function}: failed to post {result.url} to linkedin for {client_id}')

        def post_link_to_facebook():
            inner_function = "post_blog.post_link_to_facebook"
            if not result:
                raise TypeError(f'{inner_function}: result is None')
            if not social:
                raise TypeError(f'{inner_function}: social is None')

            fb_post = social.post_link_to_facebook(
                client_id=client_id,
                link_url=result.url,
                text=result.title,
                page=facebook_page
            )
            if fb_post:
                logging.info(f'{inner_function}: posted {result.url} to facebook for {client_id}')
            else:
                logging.warning(f'{inner_function}: failed to post {result.url} to facebook for {client_id}')

        def is_published() -> bool:
            if not result:
                return False

            if not result.status:
                return False

            if not result.status.lower() == 'published':
                return False

            return True

        message_body = msg.get_body().decode('utf-8')
        logging.info(f"{function}: Received message: {message_body}")

        data = json.loads(message_body)
        client_id = data.get("client_id")
        enrollment_id = data.get("enrollment_id")

        if not client_id:
            logging.warning(f"{function}: no client_id found in message")
            return
        if not enrollment_id:
            logging.warning(f"{function}: no enrollment_id for {client_id} in message")
            return

        logging.info(f"{function}: Received message for client_id: {client_id}")

        api_key = os.environ.get("ALOHA_INTERNAL_API_KEY")
        blog_poster = BlogPoster(api_key)
        result = blog_poster.execute_for_enrollment(enrollment_id=enrollment_id)
        if not result:
            logging.warning(f'{function}: issue encountered executing enrollment {enrollment_id}, client: {client_id}')
            return

        logging.info(
            f"{function}: successful post to {result.url} for enrollment {enrollment_id}, client_id: {client_id}")

        if not is_published():
            return

        enrollments = Enrollments(api_key)
        enrollment = enrollments.get_enrollment_by_id(enrollment_id)
        facebook_page = enrollment.get_facebook_page()
        linkedin_page = enrollment.get_linkedin_page()

        if (not facebook_page) and (not linkedin_page):
            return

        social = Social.from_api_key(api_key)
        if facebook_page:
            post_link_to_facebook()

        if linkedin_page:
            post_link_to_linkedin()

    except Exception as e:
        logging.error(
            f"{function}: Error processing queue message for enrollment {enrollment_id},  client {client_id}: {e}",
            exc_info=True)
