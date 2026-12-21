# Local development and testing

The local integration test uses Azurite for storage but sends a **real email** through
SendGrid. The following setup is for macOS; run the project commands from the
`aloha-email-functions` directory.

## Install prerequisites

1. Install [Homebrew](https://brew.sh/) if needed, then install Node.js (which
   includes npm) and Python 3.13:

   ```bash
   brew install node python@3.13
   node --version
   npm --version
   python3.13 --version
   ```

2. Install Azurite with npm:

   ```bash
   npm install -g azurite
   azurite --version
   ```

   If the global install reports `EACCES`, configure npm to use a directory
   owned by your user instead of running npm with `sudo`. For zsh:

   ```bash
   mkdir -p ~/.local
   npm config set prefix ~/.local
   echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
   source ~/.zshrc
   npm install -g azurite
   azurite --version
   ```

   This changes the location of future global npm installs. Only add the
   `PATH` line if it is not already in `~/.zshrc`.

3. Install [Azure Functions Core Tools v4](https://learn.microsoft.com/en-us/azure/azure-functions/functions-run-local#install-the-azure-functions-core-tools):

   ```bash
   brew tap azure/functions
   brew install azure-functions-core-tools@4
   func --version
   ```

4. Create a virtual environment and install the project and test dependencies:

   ```bash
   python3.13 -m venv .venv
   .venv/bin/python -m pip install -r requirements-dev.txt
   ```

   `requirements-dev.txt` includes the function's `requirements.txt`, pytest,
   and the Azure Storage Queue SDK used by the local tests. Azure Functions
   (`azure-functions`) remains in the deployment requirements because the
   function code imports it. Install the private `aloha_email` package from the
   Azure Artifacts feed first, as described in the
   [root README](../README.md#set-up-a-function-app); don't add the feed as an
   extra package index.

5. If `local.settings.json` does not already exist, create it from the example:

   ```bash
   cp local.settings.example.json local.settings.json
   ```

   Set `ALOHA_SENDGRID_API_KEY` in your environment or in the `Values` section
   of `local.settings.json`. Keep the key private; do not commit it. The sender
   must be verified in your SendGrid account.

## Run the local email integration test

```bash
ALOHA_TEST_EMAIL_FROM=verified-sender@example.com \
ALOHA_TEST_EMAIL_TO=you@example.com \
  .venv/bin/python -m pytest -s tests/integration/local_send_email.py
```

Replace the example addresses with your verified sender and test recipient.
The test is skipped if either address is missing or empty. When both are set,
running the integration test sends a real email.

The test reuses an emulator on the default local queue port, or starts Azurite
with data in `.azurite`. It starts the Functions host for `send_email` only,
creates a uniquely named local queue, and places one base64-encoded message on
it. It passes when the function reports SendGrid accepted the message, which
does not guarantee delivery. It fails on an error or timeout and stops the host
and any Azurite process it started. An already-running Azurite is left running.

Each run leaves its isolated queue in the emulator for inspection in Storage
Explorer; remove old test queues there when no longer needed. If Azurite was
already running, its own configured data directory is used instead of `.azurite`.

## Run unit tests

```bash
.venv/bin/python -m pytest tests/unit/mock_send_email.py
```

These unit tests do not send email or require Azurite or a SendGrid key.
