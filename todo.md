# Manual steps before open-sourcing

Delete this file once everything is done.

## 1. GitHub repository configuration
Under Settings → Secrets and variables → Actions → **Variables**, create:

| Variable | Value |
|---|---|
| `AZURE_RESOURCE_GROUP` | `aloha-resource-group` |
| `AZURE_AGENTIC_FUNCTION_APP_NAME` | `aloha-agentic-functions` |
| `AZURE_EMAIL_FUNCTION_APP_NAME` | `aloha-email-functions` |
| `AZURE_ARTIFACTS_FEED_URL` | `pkgs.dev.azure.com/aloha-agentics/artifacts/_packaging/python-packages/pypi/simple/` |

Under **Secrets**, create `AZURE_ARTIFACTS_USERNAME` = `aloha-agentics`. If you already created it as a variable, delete the variable.

The existing secrets `AZURE_CREDENTIALS` and `AZURE_ARTIFACTS_READ_PAT` stay as they are.

## 2. Function App settings (before the next deploy)
Create the `ALOHA_*` variables and the secret listed in README.md → Configuration. The example values there are the current production values.
For `ALOHA_INTERNAL_API_KEY`, use the current value from the agentic Function App's settings.

## 3. Local development
- Rename your test env vars to the new names in README.md → Tests. For example, `CLIENT_ID` becomes `ALOHA_TEST_CLIENT_ID`, `TEST_TO` becomes `ALOHA_TEST_TO_ADDRESS`, `CC` becomes `ALOHA_TEST_CC_ADDRESS`, `ALOHA_TEST_EMAILFROM` becomes `ALOHA_TEST_FROM_ADDRESS`, and `ALOHA_EMAIL_TEST_TEMPLATE_ID` becomes `ALOHA_TEST_TEMPLATE_ID`.
- Run the functions locally, or run a deploy, to confirm the changes work. They haven't been run yet.

## 4. Before making the repository public
- [ ] **Rotate the storage account keys** for both Function Apps. Earlier deploy runs probably logged `AzureWebJobsStorage`.
- [ ] Publish from a **fresh repository**, or delete all existing workflow runs and logs, so old logs don't become public.
- [ ] Remove the git history, as planned.
- [ ] Enable secret scanning and push protection on the public repo.
- [ ] Optional: switch `azure/login` from `AZURE_CREDENTIALS` JSON to OIDC (federated credentials).
- [ ] Delete this `todo.md`.
