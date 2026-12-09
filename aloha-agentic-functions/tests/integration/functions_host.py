"""Shared helpers for running one agentic function in a local Functions host with Azurite."""

import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from uuid import uuid4

from azure.storage.queue import QueueClient
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


STORAGE = "UseDevelopmentStorage=true"
QUEUE_PORT = 10001
HOST_PORT = 7071
# Timer functions are triggered on demand; this keeps the real schedule from firing during a test.
NEVER_SCHEDULE = "0 0 0 1 1 *"


def port_open(port):
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def stop_process(process):
    if process is None or process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def wait_for(predicate, process, description, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"{description} exited with code {process.returncode}; see the output above.")
        if predicate():
            return
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {description}; see the output above.")


def host_ready():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{HOST_PORT}/admin/host/status", timeout=1) as response:
            return json.load(response).get("state") == "Running"
    except (OSError, ValueError):
        return False


def get_setting(name):
    value = os.environ.get(name)
    settings_path = ROOT / "local.settings.json"
    if not value and settings_path.exists():
        with settings_path.open(encoding="utf-8") as settings_file:
            settings = json.load(settings_file)
        if settings.get("IsEncrypted"):
            raise ValueError(f"local.settings.json is encrypted; provide {name} in the environment.")
        value = settings.get("Values", {}).get(name)
    if not value:
        raise ValueError(f"Set {name} in your environment or local.settings.json.")
    return value


def require_env(*names):
    values = {name: os.environ.get(name) for name in names}
    if not all(values.values()):
        pytest.skip(f"Set {', '.join(names)} to run the integration test.")
    return values


def require_setting(name):
    try:
        return get_setting(name)
    except ValueError as error:
        pytest.skip(f"{error} It is required to run the integration test.")


def active_enrollments(*args):
    """Get active enrollments from the live API, raising instead of returning none when the API call fails."""
    from aloha_api.enrollments import Enrollments

    class CheckedEnrollments(Enrollments):
        succeeded = False

        def _get_json(self, url):
            result = super()._get_json(url)
            self.succeeded = result is not None
            return result

    enrollments = CheckedEnrollments(get_setting("ALOHA_INTERNAL_API_KEY"))
    result = enrollments.get_active_enrollments(*args)
    if not enrollments.succeeded:
        raise RuntimeError("Could not get the active enrollments from the Aloha API; see the output above.")
    return result


def check_output(output, success, failures=()):
    """The functions log and swallow most errors, so the host reports success; check their log instead."""
    for failure in failures:
        if failure in output:
            raise RuntimeError(f"The function logged {failure!r}; see the host output above.")
    if success not in output:
        raise RuntimeError(f"The function did not log {success!r}; see the host output above.")


def unique_queue_name(function_name):
    # Queue names are limited to 63 lowercase letters, digits and hyphens.
    return f"local-{function_name.replace('_', '-')}-{uuid4().hex[:12]}"


def queue_client(queue_name):
    return QueueClient.from_connection_string(STORAGE, queue_name, api_version="2023-11-03")


def encode_message(message):
    return base64.b64encode(json.dumps(message).encode("utf-8")).decode("utf-8")


def send_message(queue_name, message):
    with queue_client(queue_name) as queue:
        queue.send_message(encode_message(message))


def receive_messages(queue_name):
    """Return every message on the queue, decoded from base64 JSON."""
    with queue_client(queue_name) as queue:
        return [json.loads(base64.b64decode(message.content)) for message in queue.receive_messages()]


def read_host_output(stream, function_name, lines, executed):
    """Collect host output and record whether the first run of the function succeeded."""
    for line in stream:
        print(line, end="", flush=True)
        lines.append(line)
        if not executed.is_set() and f"Executed 'Functions.{function_name}'" in line:
            executed.succeeded = "(Succeeded" in line
            executed.set()


class LocalHost:
    def __init__(self, process, function_name):
        self.process = process
        self.function_name = function_name
        self.lines = []
        self.executed = threading.Event()
        self.executed.succeeded = None

    @property
    def output(self):
        return "".join(self.lines)

    def trigger(self, body=""):
        """Run a non-HTTP function now through the host's admin endpoint."""
        request = urllib.request.Request(
            f"http://127.0.0.1:{HOST_PORT}/admin/functions/{self.function_name}",
            data=json.dumps({"input": body}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            if response.status != 202:
                raise RuntimeError(f"Triggering {self.function_name} returned HTTP {response.status}.")

    def wait_for_execution(self, timeout=300):
        wait_for(self.executed.is_set, self.process, f"{self.function_name} to run", timeout=timeout)
        if not self.executed.succeeded:
            raise RuntimeError(f"{self.function_name} failed; see the host output above.")


@contextmanager
def local_functions_host(function_name, settings, queues=()):
    """Start Azurite if needed, create the queues, and run a Functions host for one function."""
    api_key = get_setting("ALOHA_INTERNAL_API_KEY")
    func = shutil.which("func")
    if not func:
        raise RuntimeError("Azure Functions Core Tools (func) is not on PATH.")
    if port_open(HOST_PORT):
        raise RuntimeError(f"Port {HOST_PORT} is already in use; stop the other Functions host first.")

    azurite = None
    process = None
    reader = None
    try:
        if port_open(QUEUE_PORT):
            print("Using the existing service on Azurite's default queue port.", flush=True)
        else:
            azurite_executable = shutil.which("azurite") or str(Path.home() / ".local/bin/azurite")
            if not Path(azurite_executable).is_file():
                raise RuntimeError("Azurite is not on PATH. Install it or add its executable to PATH.")
            data_dir = ROOT / ".azurite"
            data_dir.mkdir(exist_ok=True)
            print(f"Starting Azurite with data in {data_dir}.", flush=True)
            # The functions' own QueueClient uses the SDK's latest API version, which Azurite may not support yet.
            azurite = subprocess.Popen(
                [azurite_executable, "--location", str(data_dir), "--skipApiVersionCheck"],
                cwd=ROOT, start_new_session=True,
            )
            wait_for(lambda: port_open(QUEUE_PORT), azurite, "Azurite")

        # Fresh queues avoid consuming any messages left in an existing test or production queue.
        for queue_name in queues:
            with queue_client(queue_name) as queue:
                queue.create_queue()
            print(f"Created isolated local queue {queue_name}.", flush=True)

        env = os.environ.copy()
        env.update({
            "AzureWebJobsStorage": STORAGE,
            "FUNCTIONS_WORKER_RUNTIME": "python",
            "ALOHA_INTERNAL_API_KEY": api_key,
            **settings,
        })
        if sys.prefix != sys.base_prefix:
            env["VIRTUAL_ENV"] = sys.prefix
            env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        print(f"Starting the Functions host for {function_name} only.", flush=True)
        process = subprocess.Popen(
            [func, "start", "--functions", function_name, "--port", str(HOST_PORT)],
            cwd=ROOT, env=env, start_new_session=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, bufsize=1,
        )
        host = LocalHost(process, function_name)
        reader = threading.Thread(
            target=read_host_output, args=(process.stdout, function_name, host.lines, host.executed), daemon=True
        )
        reader.start()
        wait_for(host_ready, process, "Functions host")
        yield host
    finally:
        stop_process(process)
        if reader is not None:
            reader.join()
            process.stdout.close()
        stop_process(azurite)
