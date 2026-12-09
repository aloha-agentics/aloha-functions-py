"""Integration test for enqueue_post_social_enrollments using Azurite and the Aloha API.

Reads the active social enrollments from the live API. Messages go to isolated local queues, so nothing is posted.
"""

from aloha_api.enrollment_enums import AgenticAction, ImageSource

from tests.integration.functions_host import (
    NEVER_SCHEDULE, active_enrollments, check_output, local_functions_host, receive_messages, require_setting,
    unique_queue_name,
)

# Enrollments returns no enrollments when the API fails, so the function's log is checked too.
FAILURES = ("an error occurred", "failed to get")


def message_key(message):
    return str(message["client_id"]), str(message["enrollment_id"])


def expected_messages(image_source_name):
    messages = [
        {"client_id": enrollment.get_client_id(), "enrollment_id": enrollment.get_enrollment_id()}
        for enrollment in active_enrollments(AgenticAction.PostSocialMedia, ImageSource[image_source_name])
        if enrollment.get_enrollment_id() is not None
    ]
    return sorted(messages, key=message_key)


def run_local_enqueue_post_social_enrollments_test():
    generated_queue = unique_queue_name("social_generated")
    gallery_queue = unique_queue_name("social_gallery")
    settings = {
        "ALOHA_POST_SOCIAL_SCHEDULE": NEVER_SCHEDULE,
        "ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE": generated_queue,
        "ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE": gallery_queue,
    }
    with local_functions_host("enqueue_post_social_enrollments", settings, [generated_queue, gallery_queue]) as host:
        host.trigger()
        host.wait_for_execution()
        generated = sorted(receive_messages(generated_queue), key=message_key)
        gallery = sorted(receive_messages(gallery_queue), key=message_key)
    check_output(host.output, "enqueue_post_social_enrollments: timer trigger at", FAILURES)
    assert generated == expected_messages("Generate")
    assert gallery == expected_messages("Gallery")
    print(f"Queued {len(generated)} generated image and {len(gallery)} gallery image enrollment(s).", flush=True)


def test_enqueue_post_social_enrollments_integration():
    require_setting("ALOHA_INTERNAL_API_KEY")
    run_local_enqueue_post_social_enrollments_test()
