"""Integration test for post_social_with_gallery_image using Azurite and the Aloha API.

This makes a real social media post with a gallery image for the test enrollment.
"""

from tests.integration.functions_host import (
    check_output, local_functions_host, require_env, send_message, unique_queue_name,
)

FAILURES = ("issue encountered", "no enrollment found", "Error processing queue message")


def run_local_post_social_with_gallery_image_test(client_id, enrollment_id):
    queue_name = unique_queue_name("social_gallery")
    settings = {"ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE": queue_name}
    with local_functions_host("post_social_with_gallery_image", settings, [queue_name]) as host:
        send_message(queue_name, {"client_id": client_id, "enrollment_id": enrollment_id})
        host.wait_for_execution()
    check_output(host.output, f"successful execution for client_id: {client_id}", FAILURES)


def test_post_social_with_gallery_image_integration():
    env = require_env("ALOHA_TEST_GALLERY_IMAGE_CLIENT_ID", "ALOHA_TEST_GALLERY_IMAGE_ENROLLMENT_ID")
    run_local_post_social_with_gallery_image_test(
        env["ALOHA_TEST_GALLERY_IMAGE_CLIENT_ID"], env["ALOHA_TEST_GALLERY_IMAGE_ENROLLMENT_ID"]
    )
