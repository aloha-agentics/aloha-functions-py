import base64
import json
from unittest.mock import Mock, create_autospec

import pytest
from aloha_api.agentic_enrollment import AgenticEnrollment
from aloha_api.enrollment_enums import AgenticAction, ImageSource
from aloha_api.enrollments import Enrollments
from azure.storage.queue import QueueClient

import enqueue_post_social_enrollments as function
from tests.integration import functions_host, local_enqueue_post_social_enrollments

SETTINGS = {
    "ALOHA_INTERNAL_API_KEY": "test-key",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE": "generated-queue",
    "ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE": "gallery-queue",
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
def queues(monkeypatch):
    queues = {}
    for name in ("generated-queue", "gallery-queue"):
        queues[name] = create_autospec(QueueClient, instance=True)
        queues[name].queue_name = name
    queue_class = create_autospec(QueueClient)
    queue_class.from_connection_string.side_effect = lambda connection_string, queue_name: queues[queue_name]
    monkeypatch.setattr(function, "QueueClient", queue_class)
    return queue_class, queues


def test_queues_each_enrollment_to_its_image_source_queue(settings, enrollments, queues):
    queue_class, queue_clients = queues
    active = {
        ImageSource.Generate: [enrollment("c1", "e1")],
        ImageSource.Gallery: [enrollment("c2", "e2"), enrollment("c3", "e3")],
    }
    enrollments.return_value.get_active_enrollments.side_effect = lambda action, source: active[source]

    function.main(Mock())

    enrollments.assert_called_once_with("test-key")
    assert [call.args for call in enrollments.return_value.get_active_enrollments.call_args_list] == [
        (AgenticAction.PostSocialMedia, ImageSource.Generate),
        (AgenticAction.PostSocialMedia, ImageSource.Gallery),
    ]
    assert {call.args[0] for call in queue_class.from_connection_string.call_args_list} == {
        "UseDevelopmentStorage=true"
    }
    assert sent_messages(queue_clients["generated-queue"]) == [{"client_id": "c1", "enrollment_id": "e1"}]
    assert sent_messages(queue_clients["gallery-queue"]) == [
        {"client_id": "c2", "enrollment_id": "e2"},
        {"client_id": "c3", "enrollment_id": "e3"},
    ]


@pytest.mark.parametrize(
    ("setting", "error"),
    [
        ("ALOHA_INTERNAL_API_KEY", "missing API key"),
        ("AzureWebJobsStorage", "Missing connection string"),
        ("ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE", "missing ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE setting"),
        ("ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE", "missing ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE setting"),
    ],
)
def test_missing_setting_is_logged_and_nothing_is_queued(
    settings, enrollments, queues, monkeypatch, caplog, setting, error
):
    monkeypatch.delenv(setting)

    function.main(Mock())

    assert error in caplog.text
    enrollments.assert_not_called()
    queues[0].from_connection_string.assert_not_called()


@pytest.mark.parametrize(("client_id", "enrollment_id"), [(None, "e1"), ("c1", None)])
def test_enrollment_without_ids_is_not_queued(client_id, enrollment_id):
    queue = create_autospec(QueueClient, instance=True)
    queue.queue_name = "test-queue"

    function.send_message(queue, enrollment(client_id, enrollment_id))

    queue.send_message.assert_not_called()


def test_integration_skips_without_api_key(monkeypatch, tmp_path):
    monkeypatch.delenv("ALOHA_INTERNAL_API_KEY", raising=False)
    monkeypatch.setattr(functions_host, "ROOT", tmp_path)
    with pytest.raises(pytest.skip.Exception, match="ALOHA_INTERNAL_API_KEY"):
        local_enqueue_post_social_enrollments.test_enqueue_post_social_enrollments_integration()


def test_integration_runs_with_api_key(monkeypatch):
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "test-key")
    run = Mock()
    monkeypatch.setattr(local_enqueue_post_social_enrollments, "run_local_enqueue_post_social_enrollments_test", run)
    local_enqueue_post_social_enrollments.test_enqueue_post_social_enrollments_integration()
    run.assert_called_once_with()
