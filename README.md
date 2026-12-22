# aloha-functions-py

Python Azure Functions (v1 programming model, `function.json` bindings) for the Aloha platform.

| Directory | Function App | Functions |
|---|---|---|
| `aloha-agentic-functions/` | agentic | `enqueue_post_blog_enrollments`, `post_blog`, `enqueue_post_social_enrollments`, `post_social_with_generated_image`, `post_social_with_gallery_image`, `generate_and_send_email`, `system_info` |
| `aloha-email-functions/` | email | `send_email`, `send_email_from_email_template` |

> **Note:** these functions depend on the private `aloha_api`, `aloha_email` and `aloha_blog`
> packages, which are installed from a private Azure Artifacts feed and are not included in this repository.

## Configuration

Nothing environment-specific is hard-coded. Configure the following before running or deploying.

### Function App settings

These are application settings on each Azure Function App (or in `local.settings.json` for local runs).
Queue names and schedules are referenced from `function.json` via `%SETTING_NAME%` binding expressions,
so a Function App will fail to index a function if a setting is missing. There are no defaults.

The deploy workflows set every `ALOHA_*` setting below from GitHub Actions variables and secrets of the same name
(see [GitHub Actions](#github-actions)), so don't edit them in the Azure portal: the next deploy overwrites them.
`AzureWebJobsStorage` and any settings for the private `aloha_*` packages are not managed by the workflows.

**Agentic Function App** (`aloha-agentic-functions`)

| Setting | Description | Example |
|---|---|---|
| `AzureWebJobsStorage` | Storage account connection string (queues) | `UseDevelopmentStorage=true` |
| `ALOHA_INTERNAL_API_KEY` | API key for the Aloha internal API | *(secret)* |
| `ALOHA_POST_BLOG_SCHEDULE` | NCRONTAB schedule for `enqueue_post_blog_enrollments` | `0 16 * * *` |
| `ALOHA_POST_SOCIAL_SCHEDULE` | NCRONTAB schedule for `enqueue_post_social_enrollments` | `0 14 * * *` |
| `ALOHA_POST_BLOG_QUEUE` | Queue consumed by `post_blog` | `aloha-post-blog-queue` |
| `ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE` | Queue consumed by `post_social_with_generated_image` | `aloha-post-social-with-generated-image-queue` |
| `ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE` | Queue consumed by `post_social_with_gallery_image` | `aloha-post-social-with-gallery-image-queue` |
| `ALOHA_GENERATE_AND_SEND_EMAIL_QUEUE` | Queue consumed by `generate_and_send_email` | `aloha-generate-and-send-email-queue` |
| `ALOHA_SEND_EMAIL_QUEUE` | Queue `generate_and_send_email` writes to (must match the email app) | `aloha-send-email-queue` |

**Email Function App** (`aloha-email-functions`)

| Setting | Description | Example |
|---|---|---|
| `AzureWebJobsStorage` | Storage account connection string (queues) | `UseDevelopmentStorage=true` |
| `ALOHA_SEND_EMAIL_QUEUE` | Queue consumed by `send_email` (must match the agentic app) | `aloha-send-email-queue` |
| `ALOHA_SEND_EMAIL_FROM_EMAIL_TEMPLATE_QUEUE` | Queue consumed by `send_email_from_email_template` | `aloha-send-email-from-email-template-queue` |

Any settings required by the private `aloha_*` packages (for example, email provider credentials) must also be configured.

### GitHub Actions

The workflows in `.github/workflows/` build and deploy each Function App on pushes to `main`.
Before deploying, each workflow writes its Function App's `ALOHA_*` app settings, and fails if any value is missing.

**Repository variables** (Settings → Secrets and variables → Actions → Variables)

| Variable | Description |
|---|---|
| `ALOHA_RESOURCE_GROUP` | Resource group containing both Function Apps |
| `ALOHA_AGENTIC_FUNCTION_APP_NAME` | Name of the agentic Function App |
| `ALOHA_EMAIL_FUNCTION_APP_NAME` | Name of the email Function App |
| `PYTHON_EXTRA_INDEX_URL` | Azure Artifacts PyPI feed, without scheme, e.g. `pkgs.dev.azure.com/<org>/<project>/_packaging/<feed>/pypi/simple/`. The workflows download only the `aloha_*` packages from it; everything else comes from PyPI |
| `ALOHA_POST_BLOG_SCHEDULE`, `ALOHA_POST_SOCIAL_SCHEDULE`, `ALOHA_POST_BLOG_QUEUE`, `ALOHA_POST_SOCIAL_GENERATED_IMAGE_QUEUE`, `ALOHA_POST_SOCIAL_GALLERY_IMAGE_QUEUE`, `ALOHA_GENERATE_AND_SEND_EMAIL_QUEUE` | Agentic Function App settings (see above) |
| `ALOHA_SEND_EMAIL_FROM_EMAIL_TEMPLATE_QUEUE` | Email Function App setting (see above) |
| `ALOHA_SEND_EMAIL_QUEUE` | Set on **both** Function Apps, so one variable keeps them in sync |

**Repository secrets**

| Secret | Description |
|---|---|
| `AZURE_DEPLOYMENT_CREDENTIAL` | Service principal JSON for `azure/login` |
| `AZURE_DEVOPS_USERNAME` | Username for the Azure Artifacts feed (any non-empty value works with a PAT) |
| `AZURE_DEVOPS_PAT` | Azure DevOps PAT with *Packaging (Read)* scope |
| `ALOHA_INTERNAL_API_KEY` | Agentic Function App setting (see above) |

The `AZURE_DEPLOYMENT_CREDENTIAL` service principal needs permission to update app settings on both Function Apps (for example, *Website Contributor*).

## Local development and debugging

You can run and debug both Function Apps on your own machine without deploying to Azure.
Locally, the Functions host uses [Azurite](https://learn.microsoft.com/azure/storage/common/storage-use-azurite)
in place of Azure Storage, because `AzureWebJobsStorage` is set to `UseDevelopmentStorage=true`.

### Prerequisites

| Tool | Why it's needed |
|---|---|
| Python 3.13 | Matches the Azure runtime and the deploy workflows |
| [Azure Functions Core Tools](https://learn.microsoft.com/azure/azure-functions/functions-run-local) v4 | Provides `func start`, the local Functions host |
| Node.js and npm | Used to run Azurite |
| [Azurite](https://learn.microsoft.com/azure/storage/common/storage-use-azurite) | Local emulator for the storage queues |
| Access to the private Azure Artifacts feed | For the `aloha_*` packages in `requirements.txt` |

The `azure-functions` Python package is in each app's `requirements.txt`, so `pip` installs it with the other dependencies.

#### macOS

To check which kind of Mac you have, choose **Apple menu → About This Mac**. It shows **Chip: Apple M…** on
Apple silicon and **Processor: … Intel …** on Intel. The setup is different because Homebrew only supports new installs
on Apple silicon. On an Intel Mac, the Homebrew installer stops with
"Homebrew on macOS is only supported on Apple Silicon processors!"

Everything after the installs, including Azurite, the Functions host and debugging, is the same on both.

##### Apple silicon

1. Install [Homebrew](https://brew.sh) if you don't have it (check with `brew --version`):
   ```sh
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
   Then add Homebrew to your `PATH`, as shown in the installer's "Next steps":
   ```sh
   echo 'eval "$(/opt/homebrew/bin/brew shellenv zsh)"' >> ~/.zprofile
   eval "$(/opt/homebrew/bin/brew shellenv zsh)"
   ```
   If your shell is bash (`echo $SHELL` shows `/bin/bash`), use `~/.bash_profile` and `shellenv bash` instead.
2. Install Python, Node.js and Core Tools:
   ```sh
   brew install python@3.13 node
   brew tap azure/functions
   brew install azure-functions-core-tools@4
   ```
   If Core Tools is already installed, run `brew upgrade azure-functions-core-tools@4` to get the latest version.
3. Check the installs:
   ```sh
   python3.13 --version
   func --version   # should be 4.x
   npm --version
   ```

##### Intel

Homebrew no longer builds packages for Intel Macs and plans to stop running on them in or after September 2027,
so use the official installers instead:

1. Install Python 3.13 from [python.org](https://www.python.org/downloads/macos/), using the latest 3.13
   **macOS 64-bit universal2 installer**. When it finishes, run **Install Certificates.command** in
   `/Applications/Python 3.13` so Python can verify HTTPS certificates.
2. Install the Node.js LTS **macOS Installer (.pkg)** from [nodejs.org](https://nodejs.org/en/download).
3. This installer makes npm's global folder (`/usr/local/lib/node_modules`) owned by root, so `npm install -g` fails with
   `EACCES`. Don't use `sudo`. Instead, point npm's global folder at your home directory (one-time):
   ```sh
   mkdir -p ~/.npm-global
   npm config set prefix ~/.npm-global
   echo 'export PATH="$HOME/.npm-global/bin:$PATH"' >> ~/.zprofile   # use ~/.bash_profile if your shell is bash
   source ~/.zprofile
   ```
4. Install Core Tools with npm, which downloads the Intel (`osx-x64`) build. Run the same command again later to upgrade.
   ```sh
   npm install -g azure-functions-core-tools@4
   ```
5. Check the installs:
   ```sh
   python3.13 --version
   func --version   # should be 4.x
   npm --version
   ```

If Homebrew is already installed on your Intel Mac (in `/usr/local`), the Apple silicon `brew` commands still work for now.
Core Tools from the `azure/functions` tap downloads Microsoft's Intel build, so it isn't affected.
Other formulae, such as `python@3.13` and `node`, may build from source, which is slow and requires
`xcode-select --install`. Install Core Tools with either Homebrew or npm, not both; `which func` shows which one runs.

#### Windows 11

Run these in PowerShell:

1. Install Python, Node.js and Core Tools with `winget`:
   ```powershell
   winget install Python.Python.3.13
   winget install OpenJS.NodeJS.LTS
   winget install Microsoft.Azure.FunctionsCoreTools
   ```
2. Close and reopen PowerShell so the new `PATH` takes effect, then check the installs:
   ```powershell
   py -3.13 --version
   func --version   # should be 4.x
   npm --version
   ```
3. Allow PowerShell to run the virtual environment's activation script (one-time):
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```

### Run Azurite

Start Azurite in its own terminal and leave it running while you work. `npx` downloads Azurite into npm's
cache the first time and reuses it after that, so no global install is needed.

```sh
# macOS
npx azurite --location ~/.azurite
```

```powershell
# Windows
npx azurite --location "$env:USERPROFILE\.azurite"
```

Azurite listens on ports 10000–10002 (Blob, Queue and Table).

To install Azurite permanently instead, run `npm install -g azurite` and then start it with `azurite --location ...`.
On macOS, if this fails with `EACCES` on `/usr/local/lib/node_modules`, don't use `sudo`.
Either use `npx` as shown above, or point npm's global folder at your home directory as described in step 3 of the
[Intel](#intel) setup. This applies whenever Node.js came from the nodejs.org installer, on either kind of Mac.

### Set up a Function App

Do this once in each Function App directory (`aloha-email-functions/` or `aloha-agentic-functions/`).
`aloha-email-functions` has fewer dependencies and settings, so it's the easier one to start with.

1. Create and activate a virtual environment. `.venv` is git-ignored and excluded from deployment.
   ```sh
   # macOS
   cd aloha-email-functions
   python3.13 -m venv .venv
   source .venv/bin/activate
   ```
   ```powershell
   # Windows
   cd aloha-email-functions
   py -3.13 -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   In PyCharm, set this `.venv` as the project interpreter (**Settings → Project → Python Interpreter**)
   so the PyCharm terminal activates it automatically.
2. Install dependencies (requires access to the private feed). First install the private `aloha_*` packages listed in
   `requirements.txt` from the feed only (run the line for this Function App), then install everything else from PyPI:
   ```sh
   pip install --no-deps --index-url "https://<user>:<PAT>@<PYTHON_EXTRA_INDEX_URL>" aloha_api aloha_email aloha_blog  # aloha-agentic-functions
   pip install --no-deps --index-url "https://<user>:<PAT>@<PYTHON_EXTRA_INDEX_URL>" aloha_email                        # aloha-email-functions
   pip install -r requirements.txt
   ```
   Don't add the feed with `--extra-index-url` or as an `extra-index-url` in `pip.conf`, or upgrade with `pip install -U`: pip can
   take a same-named package from public PyPI instead of the private one (`aloha-api` on PyPI is an unrelated project).
3. Copy the example settings and fill in real values, including any settings the private `aloha_*` packages need.
   `local.settings.json` is git-ignored; never commit it.
   ```sh
   cp local.settings.example.json local.settings.json        # macOS
   ```
   ```powershell
   Copy-Item local.settings.example.json local.settings.json  # Windows
   ```

### Run the Functions host

With Azurite running, start the host from the Function App directory with the virtual environment active:

```sh
func start
```

The host loads `local.settings.json` and lists each function with its trigger type.
Run it from the activated `.venv` so the Python worker uses Python 3.13 and your installed packages.

### Trigger a function

You don't need to wait for a timer or put a message on a queue. The host's admin endpoint runs any function on demand.
For queue-triggered functions, the `input` string becomes the message body. Locally, admin endpoints don't need a key.

```sh
# macOS
curl -X POST http://localhost:7071/admin/functions/send_email \
  -H "Content-Type: application/json" \
  -d '{"input": "{\"correlation_id\":\"test-1\",\"enrollment_id\":\"e-1\",\"email\":{}}"}'
```

```powershell
# Windows
$message = '{"correlation_id":"test-1","enrollment_id":"e-1","email":{}}'
Invoke-RestMethod -Method Post -Uri http://localhost:7071/admin/functions/send_email `
  -ContentType "application/json" -Body (@{ input = $message } | ConvertTo-Json)
```

Replace `"email":{}` with the fields of an `aloha_email` `Email`. Functions run against real services,
so `send_email` sends a real email.

Timer-triggered functions take an empty input: `-d '{"input": ""}'` (macOS) or `-Body '{"input": ""}'` (Windows).
`system_info` is an HTTP function; open `http://localhost:7071/api/sysinfo`.

To add a message to a queue instead, use [Azure Storage Explorer](https://azure.microsoft.com/products/storage/storage-explorer)
connected to the local emulator. The message must be base64-encoded, because `host.json` sets `"messageEncoding": "base64"`.

### Debug in PyCharm

1. Set a breakpoint in the function, for example in `send_email/__init__.py`.
2. With `func start` running, choose **Run → Attach to Process…** and pick the Python process whose command line
   contains `worker.py`. That process runs your function code, not `func`.
   On macOS, allow PyCharm to debug other processes if prompted.
3. Trigger the function as shown above. PyCharm stops at the breakpoint.

The worker process restarts when the host restarts, so attach again after each `func start`.

If the `worker.py` process doesn't appear or breakpoints aren't hit, use PyCharm's debug server instead
(requires PyCharm Professional):

1. Create a **Python Debug Server** run configuration on `localhost`, port `5678`, and start it in debug mode.
2. In the virtual environment, install the matching debugger package. Use the build number shown in **PyCharm → About**
   (**Help → About** on Windows):
   ```sh
   pip install pydevd-pycharm~=<PyCharm build number>
   ```
3. Add these lines at the top of the function's `main()` temporarily, and don't commit them:
   ```python
   import pydevd_pycharm
   pydevd_pycharm.settrace("localhost", port=5678, suspend=False)
   ```
4. Restart `func start` and trigger the function.

### Debug without the Functions host

To debug only your code, without the host, Azurite or bindings, debug a unit test that calls the function's `main()`
with PyCharm's **Debug** command. See [Tests](#tests) and the `tests/unit/mock_*.py` files in each Function App.
Set the test's working directory to the Function App directory so imports resolve.

## Tests

Both Function Apps use pytest, with the same layout:

| Path | Contents |
|---|---|
| `tests/unit/mock_<function>.py` | Unit tests that replace external services with mocks |
| `tests/integration/local_<function>.py` | Integration tests that run the function in a local Functions host with Azurite and live services |

pytest only discovers files named `test_*.py` by default, so run these files by path. For example, from a Function App
directory with its `.venv` set up:

```sh
.venv/bin/python -m pytest tests/unit/*.py
```

Each Function App's workflow runs its unit tests on pull requests and before deploying. It never runs the integration
tests, and pull requests don't deploy.

Integration tests are skipped unless their `ALOHA_TEST_*` variables are set, and some make real posts or send real
email. See [`aloha-agentic-functions/README.md`](aloha-agentic-functions/README.md) and
[`aloha-email-functions/README.md`](aloha-email-functions/README.md) for setup, the variables each test needs and
what it does.

## License

[MIT](LICENSE)
