import io
import json
import re
import threading
from unittest.mock import Mock

import pytest
from aloha_api.base_http import BaseHttp
from aloha_api.end_points import EndPoints
from aloha_api.enrollment_enums import AgenticAction

from tests.integration import functions_host


def read(lines):
    collected = []
    executed = threading.Event()
    executed.succeeded = None
    functions_host.read_host_output(io.StringIO("".join(lines)), "post_blog", collected, executed)
    return collected, executed


@pytest.mark.parametrize(
    ("line", "succeeded"),
    [
        ("Executed 'Functions.post_blog' (Succeeded, Id=1, Duration=10ms)\n", True),
        ("Executed 'Functions.post_blog' (Failed, Id=1, Duration=10ms)\n", False),
    ],
)
def test_host_output_records_the_first_execution(line, succeeded):
    later = "Executed 'Functions.post_blog' (Succeeded, Id=2, Duration=10ms)\n"
    collected, executed = read(["(aloha) post_blog: starting\n", line, later])

    assert executed.is_set()
    assert executed.succeeded is succeeded
    assert collected == ["(aloha) post_blog: starting\n", line, later]


def test_host_output_ignores_other_functions():
    _, executed = read(["Executed 'Functions.post_blog_other' (Succeeded, Id=1)\n"])

    assert not executed.is_set()


def test_check_output_passes_on_success():
    functions_host.check_output("(aloha) done for client c1\n", "done for client c1", ("issue encountered",))


@pytest.mark.parametrize(
    ("output", "match"),
    [
        ("done for client c1\nissue encountered\n", "issue encountered"),
        ("starting\n", "did not log 'done for client c1'"),
    ],
)
def test_check_output_fails(output, match):
    with pytest.raises(RuntimeError, match=match):
        functions_host.check_output(output, "done for client c1", ("issue encountered",))


def test_environment_setting_takes_precedence(monkeypatch, tmp_path):
    (tmp_path / "local.settings.json").write_text(json.dumps({"Values": {"ALOHA_INTERNAL_API_KEY": "file-key"}}))
    monkeypatch.setattr(functions_host, "ROOT", tmp_path)
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "env-key")

    assert functions_host.get_setting("ALOHA_INTERNAL_API_KEY") == "env-key"


def test_setting_falls_back_to_local_settings(monkeypatch, tmp_path):
    (tmp_path / "local.settings.json").write_text(json.dumps({"Values": {"ALOHA_INTERNAL_API_KEY": "file-key"}}))
    monkeypatch.setattr(functions_host, "ROOT", tmp_path)
    monkeypatch.delenv("ALOHA_INTERNAL_API_KEY", raising=False)

    assert functions_host.get_setting("ALOHA_INTERNAL_API_KEY") == "file-key"


def test_queue_names_are_valid_and_unique():
    names = {functions_host.unique_queue_name("post_social_with_generated_image") for _ in range(10)}

    assert len(names) == 10
    assert all(re.fullmatch(r"[a-z0-9](-?[a-z0-9])*", name) and len(name) <= 63 for name in names)


@pytest.fixture
def api_response(monkeypatch):
    monkeypatch.setenv("ALOHA_INTERNAL_API_KEY", "test-key")
    end_points = EndPoints(content="https://content", generate="https://generate", social="https://social")
    monkeypatch.setattr(EndPoints, "from_api_key", classmethod(lambda cls, api_key: end_points))
    response = Mock(return_value=[])
    monkeypatch.setattr(BaseHttp, "static_get_json", response)
    return response


def test_active_enrollments_returns_the_api_enrollments(api_response):
    api_response.return_value = [{"clientId": "c1"}, {"clientId": "c2"}]

    enrollments = functions_host.active_enrollments(AgenticAction.PostBlogEntry)

    assert [enrollment.get_client_id() for enrollment in enrollments] == ["c1", "c2"]


def test_active_enrollments_accepts_an_empty_list(api_response):
    assert functions_host.active_enrollments(AgenticAction.PostBlogEntry) == []


def test_active_enrollments_raises_when_the_api_call_fails(api_response):
    api_response.return_value = None

    with pytest.raises(RuntimeError, match="Could not get the active enrollments"):
        functions_host.active_enrollments(AgenticAction.PostBlogEntry)
