"""Integration test for enqueue_post_blog_enrollments using Azurite and the Aloha API.

Reads the active blog enrollments from the live API. Messages go to an isolated local queue, so nothing is posted.
"""

from aloha_api.enrollment_enums import AgenticAction

from tests.integration.functions_host import (
    NEVER_SCHEDULE, active_enrollments, check_output, local_functions_host, receive_messages, require_setting,
    unique_queue_name,
)

# Enrollments returns no enrollments when the API fails, so the function's log is checked too.
FAILURES = ("an error occurred", "failed to get")


def message_key(message):
    return str(message["client_id"]), str(message["enrollment_id"])


def expected_messages():
    messages = [
        {"client_id": enrollment.get_client_id(), "enrollment_id": enrollment.get_enrollment_id()}
        for enrollment in active_enrollments(AgenticAction.PostBlogEntry)
    ]
    return sorted(messages, key=message_key)


def run_local_enqueue_post_blog_enrollments_test():
    queue_name = unique_queue_name("post_blog")
    settings = {"ALOHA_POST_BLOG_SCHEDULE": NEVER_SCHEDULE, "ALOHA_POST_BLOG_QUEUE": queue_name}
    with local_functions_host("enqueue_post_blog_enrollments", settings, [queue_name]) as host:
        host.trigger()
        host.wait_for_execution()
        queued = sorted(receive_messages(queue_name), key=message_key)
    check_output(host.output, "enqueue_post_blog_enrollments: timer trigger at", FAILURES)
    assert queued == expected_messages()
    print(f"Queued {len(queued)} blog enrollment(s).", flush=True)


def test_enqueue_post_blog_enrollments_integration():
    require_setting("ALOHA_INTERNAL_API_KEY")
    run_local_enqueue_post_blog_enrollments_test()
