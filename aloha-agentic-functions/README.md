# Local development and testing

Run the project commands from the `aloha-agentic-functions` directory. Install Python 3.13, Node.js,
Azurite and Azure Functions Core Tools v4 as described in the
[root README](../README.md#local-development-and-debugging).

## Set up

1. Create a virtual environment and install the project and test dependencies:

   ```bash
   python3.13 -m venv .venv
   .venv/bin/python -m pip install -r requirements-dev.txt
   ```

   `requirements-dev.txt` includes the Function App's `requirements.txt` and pytest. Install the private
   `aloha_*` packages from the Azure Artifacts feed first, as described in the
   [root README](../README.md#set-up-a-function-app); don't add the feed as an extra package index.

2. If `local.settings.json` does not already exist, create it from the example:

   ```bash
   cp local.settings.example.json local.settings.json
   ```

   Set `ALOHA_INTERNAL_API_KEY` in your environment or in the `Values` section of `local.settings.json`.
   Keep the key private; do not commit it. The integration tests need it; the unit tests do not.

## Run unit tests

```bash
.venv/bin/python -m pytest tests/unit/*.py
```

There is a `tests/unit/mock_<function>.py` file for each function. The unit tests replace the Aloha API,
the generator and the storage queues with mocks that enforce the real method signatures, so they do not
call any services or require Azurite or an API key.

## Run the local integration tests

There is a `tests/integration/local_<function>.py` file for each function. Each test starts the Functions
host for that function only, with Azurite for storage and the live Aloha API, and runs the function once:
queue-triggered functions get one base64-encoded message on a uniquely named local queue, and
timer-triggered functions are run on demand through the host's admin endpoint. Run a test by its path, for
example:

```bash
ALOHA_TEST_BLOG_CLIENT_ID=<client id> \
ALOHA_TEST_BLOG_ENROLLMENT_ID=<enrollment id> \
  .venv/bin/python -m pytest -s tests/integration/local_post_blog.py
```

Each test is skipped unless its variables are set and non-empty:

| Test | Variables | Side effects |
|---|---|---|
| `local_enqueue_post_blog_enrollments.py` | `ALOHA_INTERNAL_API_KEY` (environment or `local.settings.json`) | None: messages go to an isolated local queue |
| `local_enqueue_post_social_enrollments.py` | `ALOHA_INTERNAL_API_KEY` (environment or `local.settings.json`) | None: messages go to isolated local queues |
| `local_post_blog.py` | `ALOHA_TEST_BLOG_CLIENT_ID`, `ALOHA_TEST_BLOG_ENROLLMENT_ID` | **Publishes a real blog post**, and posts its link to the enrollment's Facebook and LinkedIn pages |
| `local_post_social_with_generated_image.py` | `ALOHA_TEST_GENERATED_IMAGE_CLIENT_ID`, `ALOHA_TEST_GENERATED_IMAGE_ENROLLMENT_ID` | **Makes a real social media post** |
| `local_post_social_with_gallery_image.py` | `ALOHA_TEST_GALLERY_IMAGE_CLIENT_ID`, `ALOHA_TEST_GALLERY_IMAGE_ENROLLMENT_ID` | **Makes a real social media post** |
| `local_generate_and_send_email.py` | `ALOHA_TEST_CLIENT_ID`, `ALOHA_TEST_ENROLLMENT_ID`, `ALOHA_TEST_TEMPLATE_ID`, `ALOHA_TEST_FROM_ADDRESS`, `ALOHA_TEST_TO_ADDRESS`; optionally `ALOHA_TEST_CC_ADDRESS` and `ALOHA_TEST_REPLY_TO_ADDRESS` | Generates text with the live API; no email is sent |

The integration tests also need `ALOHA_INTERNAL_API_KEY`. The tests set the other app settings themselves.

How each test decides whether it passed:

- The enqueue tests check that the queues contain one message for each active enrollment the API returns.
- `local_generate_and_send_email.py` checks that the function put one valid `send_email` message, with a
  subject and body, on an isolated queue instead of the email Function App's queue. To send that email, use
  the integration test in `aloha-email-functions`.
- The post tests check the function's log, because the functions log errors instead of failing. A test fails
  if the function logs an error or doesn't log its success message.

A test fails on a timeout, stops the host, and stops any Azurite process it started. It reuses an emulator
on the default local queue port, or starts Azurite with data in `.azurite`. If you run Azurite yourself,
start it with `--skipApiVersionCheck`: the functions write to queues with the latest Azure Storage SDK, which
may use an API version Azurite does not support yet. Each run leaves its isolated queues in the emulator for
inspection in Storage Explorer; remove old test queues there when no longer needed.

The integration tests use POSIX process groups, so run them on macOS or Linux.
