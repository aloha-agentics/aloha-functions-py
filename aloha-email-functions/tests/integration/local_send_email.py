"""Integration test for send_email using Azurite and SendGrid."""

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
import urllib.error
import urllib.request
from uuid import uuid4

from azure.storage.queue import QueueClient, TextBase64EncodePolicy
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from send_email import SendEmailMessage


STORAGE = "UseDevelopmentStorage=true"
QUEUE_PORT = 10001
HOST_PORT = 7071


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


def get_api_key():
    api_key = os.environ.get("ALOHA_SENDGRID_API_KEY")
    settings_path = ROOT / "local.settings.json"
    if not api_key and settings_path.exists():
        with settings_path.open(encoding="utf-8") as settings_file:
            settings = json.load(settings_file)
        if settings.get("IsEncrypted"):
            raise ValueError("local.settings.json is encrypted; provide ALOHA_SENDGRID_API_KEY in the environment.")
        api_key = settings.get("Values", {}).get("ALOHA_SENDGRID_API_KEY")
    if not api_key:
        raise ValueError("Set ALOHA_SENDGRID_API_KEY in your environment or local.settings.json.")
    return api_key


def build_message(sender, recipient):
    correlation_id = str(uuid4())
    return {
        "correlation_id": correlation_id,
        "enrollment_id": "local-test",
        "email": {
            "from_address": {"address": sender},
            "to_addresses": [{"address": recipient}],
            "subject": "Local send_email test",
            "body": "<p>This is a local send_email test.</p>",
            "correlation_id": correlation_id,
            "enrollment_id": "local-test",
        },
    }


def read_host_output(stream, correlation_id, result, result_ready):
    for line in stream:
        print(line, end="", flush=True)
        if correlation_id in line and "successfully sent email for enrollment" in line:
            result.append(True)
            result_ready.set()
        elif (
            correlation_id in line and "failed to send email for enrollment" in line
            or "Error processing queue message" in line
        ):
            result.append(False)
            result_ready.set()


def run_local_email_test(sender, recipient):
    api_key = get_api_key()
    message = build_message(sender, recipient)
    validated_message = SendEmailMessage.model_validate(message)
    validated_message.email.ensure_sendable()
    func = shutil.which("func")
    if not func:
        raise RuntimeError("Azure Functions Core Tools (func) is not on PATH.")
    if port_open(HOST_PORT):
        raise RuntimeError(f"Port {HOST_PORT} is already in use; stop the other Functions host first.")

    azurite = None
    host = None
    reader = None
    queue_name = f"local-send-email-{uuid4().hex}"
    queue = QueueClient.from_connection_string(
        STORAGE, queue_name, api_version="2023-11-03", message_encode_policy=TextBase64EncodePolicy()
    )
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
            azurite = subprocess.Popen(
                [azurite_executable, "--location", str(data_dir)], cwd=ROOT, start_new_session=True
            )
            wait_for(lambda: port_open(QUEUE_PORT), azurite, "Azurite")

        # A fresh queue avoids consuming any messages left in an existing test or production queue.
        queue.create_queue()
        print(f"Created isolated local queue {queue_name}.", flush=True)

        env = os.environ.copy()
        env.update({
            "AzureWebJobsStorage": STORAGE,
            "ALOHA_SEND_EMAIL_QUEUE": queue_name,
            "ALOHA_SENDGRID_API_KEY": api_key,
            "FUNCTIONS_WORKER_RUNTIME": "python",
        })
        if sys.prefix != sys.base_prefix:
            env["VIRTUAL_ENV"] = sys.prefix
            env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        print("Starting the Functions host for send_email only.", flush=True)
        host = subprocess.Popen(
            [func, "start", "--functions", "send_email", "--port", str(HOST_PORT)],
            cwd=ROOT, env=env, start_new_session=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, bufsize=1,
        )
        result = []
        result_ready = threading.Event()

        reader = threading.Thread(
            target=read_host_output,
            args=(host.stdout, message["correlation_id"], result, result_ready),
            daemon=True,
        )
        reader.start()
        wait_for(host_ready, host, "Functions host")
        if host.poll() is not None:
            raise RuntimeError("Functions host exited before the message could be queued.")
        queue.send_message(json.dumps(message))
        print(f"Queued a real email to {recipient}. Waiting for the function result.", flush=True)
        wait_for(result_ready.is_set, host, "send_email result", timeout=120)
        if not result[0]:
            raise RuntimeError("The function failed to send the email; see the host output above.")
    finally:
        stop_process(host)
        if reader is not None:
            reader.join()
            host.stdout.close()
        stop_process(azurite)
        queue.close()


def test_send_email_integration():
    sender = os.environ.get("ALOHA_TEST_EMAIL_FROM")
    recipient = os.environ.get("ALOHA_TEST_EMAIL_TO")
    if not sender or not recipient:
        pytest.skip("Set ALOHA_TEST_EMAIL_FROM and ALOHA_TEST_EMAIL_TO to run the integration test.")
    run_local_email_test(sender, recipient)
