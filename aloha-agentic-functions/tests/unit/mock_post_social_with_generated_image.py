import json
import logging
from unittest.mock import Mock, create_autospec

import azure.functions as func
import pytest
from aloha_api.agentic_enrollment import AgenticEnrollment
from aloha_api.enrollments import Enrollments
from aloha_api.social_poster_with_generated_image import SocialPosterWithGeneratedImage

import post_social_with_generated_image as function
from tests.integration import local_post_social_with_generated_image


def queue_message(body):
    return func.QueueMessage(id="test-id", body=json.dumps(body).encode("utf-8"))


@pytest.fixture
def api(monkeypatch):
    """Replace the aloha_api classes with mocks that enforce the real method signatures."""
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "test-key")
    enrollments = create_autospec(Enrollments)
    enrollment = create_autospec(AgenticEnrollment, instance=True)
    enrollment.get_image_template_id.return_value = "image-template"
    enrollments.return_value.get_enrollment_by_id.return_value = enrollment
    poster = create_autospec(SocialPosterWithGeneratedImage)
    poster.return_value.execute_for_client.return_value = True
    monkeypatch.setattr("aloha_api.enrollments.Enrollments", enrollments)
    monkeypatch.setattr("aloha_api.social_poster_with_generated_image.SocialPosterWithGeneratedImage", poster)
    return Mock(enrollments=enrollments, enrollment=enrollment, poster=poster)


def test_posts_for_the_enrollment(api, caplog):
    caplog.set_level("INFO")

    function.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    api.enrollments.assert_called_once_with("test-key")
    api.enrollments.return_value.get_enrollment_by_id.assert_called_once_with("e1")
    api.poster.assert_called_once_with("test-key")
    api.poster.return_value.execute_for_client.assert_called_once_with(api.enrollment.to_social_enrollment.return_value)
    assert "successfully executed for client c1" in caplog.text


def test_failed_post_is_logged(api, caplog):
    api.poster.return_value.execute_for_client.return_value = False

    function.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    assert "issue encountered while executing for client: c1" in caplog.text


@pytest.mark.parametrize("body", [{"client_id": "c1"}, {"enrollment_id": "e1"}])
def test_message_without_ids_is_not_posted(api, body):
    function.main(queue_message(body))

    api.poster.assert_not_called()


def test_missing_api_key_is_logged(api, monkeypatch, caplog):
    monkeypatch.delenv("ALOHA_INTERNAL_API_KEY")

    function.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    assert "missing environment variable for api_key" in caplog.text
    api.enrollments.assert_not_called()


def test_unknown_enrollment_is_not_posted(api, caplog):
    api.enrollments.return_value.get_enrollment_by_id.return_value = None

    function.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    assert "no enrollment found for id e1" in caplog.text
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]
    api.poster.assert_not_called()


def test_enrollment_without_image_template_is_not_posted(api, caplog):
    api.enrollment.get_image_template_id.return_value = None

    function.main(queue_message({"client_id": "c1", "enrollment_id": "e1"}))

    assert "no image_template_id for c1" in caplog.text
    api.poster.assert_not_called()


@pytest.mark.parametrize(
    ("client_id", "enrollment_id"),
    [(None, None), ("c1", None), (None, "e1"), ("", "e1")],
)
def test_integration_skips_without_both_ids(monkeypatch, client_id, enrollment_id):
    for name, value in (
        ("ALOHA_TEST_GENERATED_IMAGE_CLIENT_ID", client_id),
        ("ALOHA_TEST_GENERATED_IMAGE_ENROLLMENT_ID", enrollment_id),
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    with pytest.raises(
        pytest.skip.Exception, match="ALOHA_TEST_GENERATED_IMAGE_CLIENT_ID, ALOHA_TEST_GENERATED_IMAGE_ENROLLMENT_ID"
    ):
        local_post_social_with_generated_image.test_post_social_with_generated_image_integration()


def test_integration_runs_with_both_ids(monkeypatch):
    monkeypatch.setenv("ALOHA_TEST_GENERATED_IMAGE_CLIENT_ID", "c1")
    monkeypatch.setenv("ALOHA_TEST_GENERATED_IMAGE_ENROLLMENT_ID", "e1")
    run = Mock()
    monkeypatch.setattr(
        local_post_social_with_generated_image, "run_local_post_social_with_generated_image_test", run
    )
    local_post_social_with_generated_image.test_post_social_with_generated_image_integration()
    run.assert_called_once_with("c1", "e1")
