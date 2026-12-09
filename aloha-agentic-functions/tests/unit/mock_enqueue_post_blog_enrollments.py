import base64
import json
from unittest.mock import Mock, create_autospec

import pytest
from aloha_api.agentic_enrollment import AgenticEnrollment
from aloha_api.enrollment_enums import AgenticAction
from aloha_api.enrollments import Enrollments
from azure.storage.queue import QueueClient

import enqueue_post_blog_enrollments as function
from tests.integration import functions_host, local_enqueue_post_blog_enrollments

SETTINGS = {
    "ALOHA_INTERNAL_API_KEY": "test-key",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "ALOHA_POST_BLOG_QUEUE": "test-queue",
}


def enrollment(client_id, enrollment_id):
    result = create_autospec(AgenticEnrollment, instance=True)
    result.get_client_id.return_value = client_id
    result.get_enrollment_id.return_value = enrollment_id
    return result


def sent_messages(queue):
    return [json.loads(base64.b64decode(call.args[0])) for call in queue.send_message.call_args_list]


@pytest.fixture
def settings(monkeypatch):
    for name, value in SETTINGS.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def enrollments(monkeypatch):
    enrollments_class = create_autospec(Enrollments)
    monkeypatch.setattr("aloha_api.enrollments.Enrollments", enrollments_class)
    return enrollments_class


@pytest.fixture
def queue_client(monkeypatch):
    queue = create_autospec(QueueClient, instance=True)
    queue.queue_name = "test-queue"
    queue_class = create_autospec(QueueClient)
    queue_class.from_connection_string.return_value = queue
    monkeypatch.setattr(function, "QueueClient", queue_class)
    return queue_class


def test_queues_a_message_for_each_active_blog_enrollment(settings, enrollments, queue_client):
    enrollments.return_value.get_active_enrollments.return_value = [enrollment("c1", "e1"), enrollment("c2", "e2")]

    function.main(Mock())

    enrollments.assert_called_once_with("test-key")
    enrollments.return_value.get_active_enrollments.assert_called_once_with(AgenticAction.PostBlogEntry)
    queue_client.from_connection_string.assert_called_once_with("UseDevelopmentStorage=true", "test-queue")
    assert sent_messages(queue_client.from_connection_string.return_value) == [
        {"client_id": "c1", "enrollment_id": "e1"},
        {"client_id": "c2", "enrollment_id": "e2"},
    ]


@pytest.mark.parametrize(
    ("setting", "error"),
    [
        ("ALOHA_INTERNAL_API_KEY", "missing API key"),
        ("AzureWebJobsStorage", "Missing connection string"),
        ("ALOHA_POST_BLOG_QUEUE", "missing ALOHA_POST_BLOG_QUEUE setting"),
    ],
)
def test_missing_setting_is_logged_and_nothing_is_queued(
    settings, enrollments, queue_client, monkeypatch, caplog, setting, error
):
    monkeypatch.delenv(setting)

    function.main(Mock())

    assert error in caplog.text
    enrollments.assert_not_called()
    queue_client.from_connection_string.assert_not_called()


def test_enrollment_without_client_id_is_not_queued():
    queue = create_autospec(QueueClient, instance=True)
    queue.queue_name = "test-queue"

    function.send_message(queue, enrollment(None, "e1"))

    queue.send_message.assert_not_called()


def test_integration_skips_without_api_key(monkeypatch, tmp_path):
    monkeypatch.delenv("ALOHA_INTERNAL_API_KEY", raising=False)
    monkeypatch.setattr(functions_host, "ROOT", tmp_path)
    with pytest.raises(pytest.skip.Exception, match="ALOHA_INTERNAL_API_KEY"):
        local_enqueue_post_blog_enrollments.test_enqueue_post_blog_enrollments_integration()


def test_integration_runs_with_api_key(monkeypatch):
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "test-key")
    run = Mock()
    monkeypatch.setattr(local_enqueue_post_blog_enrollments, "run_local_enqueue_post_blog_enrollments_test", run)
    local_enqueue_post_blog_enrollments.test_enqueue_post_blog_enrollments_integration()
    run.assert_called_once_with()
