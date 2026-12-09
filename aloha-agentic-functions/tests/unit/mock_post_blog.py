import json
import logging
from unittest.mock import Mock, create_autospec

import azure.functions as func
import pytest
from aloha_api.agentic_enrollment import AgenticEnrollment
from aloha_api.blog_poster import BlogPoster
from aloha_api.enrollments import Enrollments
from aloha_api.social import Social
from aloha_blog.blog_post import BlogPostResult

import post_blog
from tests.integration import local_post_blog

URL = "https://blog.example.com/post"
TITLE = "Test post"


def queue_message(body):
    return func.QueueMessage(id="test-id", body=json.dumps(body).encode("utf-8"))


@pytest.fixture
def api(monkeypatch):
    """Replace the aloha_api classes with mocks that enforce the real method signatures."""
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "test-key")
    blog_poster = create_autospec(BlogPoster)
    blog_poster.return_value.execute_for_enrollment.return_value = BlogPostResult(
        url=URL, title=TITLE, status="published"
    )
    enrollments = create_autospec(Enrollments)
    enrollment = create_autospec(AgenticEnrollment, instance=True)
    enrollment.get_facebook_page.return_value = "facebook-page"
    enrollment.get_linkedin_page.return_value = "linkedin-page"
    enrollments.return_value.get_enrollment_by_id.return_value = enrollment
    social = create_autospec(Social)
    social.from_api_key.return_value = create_autospec(Social, instance=True)
    monkeypatch.setattr("aloha_api.blog_poster.BlogPoster", blog_poster)
    monkeypatch.setattr("aloha_api.enrollments.Enrollments", enrollments)
    monkeypatch.setattr("aloha_api.social.Social", social)
    return Mock(blog_poster=blog_poster, enrollments=enrollments, enrollment=enrollment, social=social)


@pytest.mark.parametrize(
    ("facebook_page", "linkedin_page"),
    [("facebook-page", "linkedin-page"), ("facebook-page", None), (None, "linkedin-page")],
)
def test_published_post_is_linked_on_the_enrollment_pages(api, caplog, facebook_page, linkedin_page):
    api.enrollment.get_facebook_page.return_value = facebook_page
    api.enrollment.get_linkedin_page.return_value = linkedin_page

    post_blog.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    api.blog_poster.assert_called_once_with("test-key")
    api.blog_poster.return_value.execute_for_enrollment.assert_called_once_with(enrollment_id="e1")
    api.enrollments.return_value.get_enrollment_by_id.assert_called_once_with("e1")
    social = api.social.from_api_key.return_value
    if facebook_page:
        social.post_link_to_facebook.assert_called_once_with(
            client_id="c1", link_url=URL, text=TITLE, page=facebook_page
        )
    else:
        social.post_link_to_facebook.assert_not_called()
    if linkedin_page:
        social.post_link_to_linkedin.assert_called_once_with(client_id="c1", link_url=URL, text=TITLE)
    else:
        social.post_link_to_linkedin.assert_not_called()
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]


def test_unpublished_post_is_not_linked(api):
    api.blog_poster.return_value.execute_for_enrollment.return_value = BlogPostResult(
        url=URL, title=TITLE, status="draft"
    )

    post_blog.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    api.enrollments.assert_not_called()
    api.social.from_api_key.assert_not_called()


def test_post_is_not_linked_without_pages(api):
    api.enrollment.get_facebook_page.return_value = None
    api.enrollment.get_linkedin_page.return_value = None

    post_blog.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    api.social.from_api_key.assert_not_called()


def test_failed_blog_post_is_logged_and_not_linked(api, caplog):
    api.blog_poster.return_value.execute_for_enrollment.return_value = None

    post_blog.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    assert "issue encountered executing enrollment e1" in caplog.text
    api.social.from_api_key.assert_not_called()


@pytest.mark.parametrize("body", [{"enrollment_id": "e1"}, {"client_id": "c1"}])
def test_message_without_ids_is_ignored(api, body):
    post_blog.main(queue_message(body))

    api.blog_poster.assert_not_called()


@pytest.mark.parametrize(
    ("client_id", "enrollment_id"),
    [(None, None), ("c1", None), (None, "e1"), ("", "e1")],
)
def test_integration_skips_without_both_ids(monkeypatch, client_id, enrollment_id):
    for name, value in (("ALOHA_TEST_BLOG_CLIENT_ID", client_id), ("ALOHA_TEST_BLOG_ENROLLMENT_ID", enrollment_id)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    with pytest.raises(pytest.skip.Exception, match="ALOHA_TEST_BLOG_CLIENT_ID, ALOHA_TEST_BLOG_ENROLLMENT_ID"):
        local_post_blog.test_post_blog_integration()


def test_integration_runs_with_both_ids(monkeypatch):
    monkeypatch.setenv("ALOHA_TEST_BLOG_CLIENT_ID", "c1")
    monkeypatch.setenv("ALOHA_TEST_BLOG_ENROLLMENT_ID", "e1")
    run = Mock()
    monkeypatch.setattr(local_post_blog, "run_local_post_blog_test", run)
    local_post_blog.test_post_blog_integration()
    run.assert_called_once_with("c1", "e1")
