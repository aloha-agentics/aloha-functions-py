"""Integration test for post_blog using Azurite and the Aloha API.

This publishes a real blog post for the test enrollment and, if it is published, posts its link to the
enrollment's Facebook and LinkedIn pages.
"""

from tests.integration.functions_host import (
    check_output, local_functions_host, require_env, send_message, unique_queue_name,
)

FAILURES = ("issue encountered", "failed to post", "Error processing queue message")


def run_local_post_blog_test(client_id, enrollment_id):
    queue_name = unique_queue_name("post_blog")
    with local_functions_host("post_blog", {"ALOHA_POST_BLOG_QUEUE": queue_name}, [queue_name]) as host:
        send_message(queue_name, {"client_id": client_id, "enrollment_id": enrollment_id})
        host.wait_for_execution()
    check_output(host.output, f"for enrollment {enrollment_id}, client_id: {client_id}", FAILURES)


def test_post_blog_integration():
    env = require_env("ALOHA_TEST_BLOG_CLIENT_ID", "ALOHA_TEST_BLOG_ENROLLMENT_ID")
    run_local_post_blog_test(env["ALOHA_TEST_BLOG_CLIENT_ID"], env["ALOHA_TEST_BLOG_ENROLLMENT_ID"])
