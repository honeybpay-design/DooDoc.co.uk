# Installation guide

## Requirements
- Python 3.12+, Git, Azure CLI (with Bicep)
- Windows: use Git Bash for the `.sh` scripts (or WSL); macOS/Linux work as-is

## 1) hmrc-sandbox-client (HMRC sandbox client)

    cd hmrc-sandbox-client
    ./scripts/run_tests.sh            # mocked tests, no credentials needed

Live sandbox call:

    cp .env.example .env              # fill in HMRC_CLIENT_ID / HMRC_CLIENT_SECRET
    ./scripts/smoke_test.sh

Credentials come from the HMRC Developer Hub: Applications > create a sandbox application, then subscribe it
to the "Hello World" API (Example category). Never commit `.env`; quote any value that contains spaces.

## 2) doodoc-web (backend + tax engine + Bicep)

    cd doodoc-web/backend
    python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements-dev.txt                # requirements.txt is the pinned runtime set
    export ENVIRONMENT=local                           # required: any other value (or unset) fails closed
    pytest -q                                          # tax engine + API tests
    uvicorn app.main:app --reload                      # http://127.0.0.1:8000/docs (docs are off outside local)

Try it: `POST /v1/tax/calculate` with `{"revenue":40000,"expenses":10000}` returns a total of 4531.80.
Tax rates in the code are illustrative; they must be approved by a tax expert before real use.

## 3) Azure

Target: subscription `Subscription-bee-office` (84e45a75-b64b-47d7-9357-b9e97842f1a1), region `uksouth`,
resource groups `rg-doodoc-dev-uks`, `rg-doodoc-stg-uks`, `rg-doodoc-prod-uks`.
The default `az` subscription may be a different one, so always pass `--subscription`.

Infrastructure lives in `doodoc-web/infrastructure/azure/` (`main.bicep`, `modules/`, `environments/*.bicepparam`):
network, Key Vault, Service Bus, Storage, ACR, PostgreSQL 16, Container Apps (API, worker, job),
Document Intelligence, Foundry (AI Services + project), AI Search, Log Analytics, Application Insights,
Front Door + WAF.

Apply an environment (the PostgreSQL admin password is supplied through an environment variable, stored in
Key Vault as `postgres-admin-password`, and is reset on every apply):

    export PG_ADMIN_PASSWORD="$(openssl rand -hex 16)Aa1_"
    export API_IMAGE=<image currently deployed>        # avoids reverting the image to the Bicep default
    az deployment group what-if --subscription <SUB> -g rg-doodoc-dev-uks --parameters environments/dev.bicepparam
    az deployment group create  --subscription <SUB> -g rg-doodoc-dev-uks --parameters environments/dev.bicepparam

Always review the what-if first. Notes:
- Key Vault and Storage have public access disabled (private endpoints). To write a secret from a workstation,
  open the firewall temporarily (see `infrastructure/scripts/push_hmrc_secrets.sh`).
- The prod Key Vault is named `kv-doodoc-prod-uks` because `kv-doodoc-prod` is held by an old soft-deleted vault.
- Worker and job use placeholder images until their code exists.
- Not provisioned yet: Entra External ID, Defender, Foundry model deployments. Budgets (`budget-doodoc-<env>`) exist in all three resource groups.

## 4) HMRC credentials in Azure

    ./doodoc-web/infrastructure/scripts/push_hmrc_secrets.sh dev stg

Reads `hmrc-sandbox-client/.env`, temporarily opens the vault to this machine, writes `hmrc-client-id` and
`hmrc-client-secret`, then closes the vault and removes the temporary role. It refuses `prod`: production
credentials require separate HMRC approval (up to 10 working days). To rotate a secret, create a new one in the
Developer Hub, update `.env`, and rerun the script.

## 5) Deploying the API (Azure only, no CI server)

    doodoc-web/infrastructure/scripts/deploy_api.sh dev              # build in ACR (dev) and deploy to dev
    doodoc-web/infrastructure/scripts/deploy_api.sh stg  <tag>       # promote the same image to stg
    doodoc-web/infrastructure/scripts/deploy_api.sh prod <tag>       # explicit tag required

Each run waits for `/v1/health` to return 200.

## 6) Automatic CI on Azure (ACR Task)

`doodoc-web/pipelines/acr-task.yaml`: a commit to `main` runs tests, builds, pushes and deploys to dev
automatically. stg and prod stay manual promotions.

One-time setup: put a GitHub fine-grained token in `.env.ci` at the repo root (git-ignored) as `GITHUB_PAT=...`
and run `doodoc-web/infrastructure/scripts/setup_acr_task.sh`.
Token requirements: resource owner `honeybpay-design`, this repository only, Contents = Read, Metadata = Read,
Webhooks = Read and write. The task identity `id-doodoc-ci-dev` has Contributor on `rg-doodoc-dev-uks` only.

An Azure DevOps variant exists in `doodoc-web/pipelines/azure-pipelines.yml` (needs an organization, a project,
the `sc-doodoc-azure` service connection and approval checks on the stg/prod environments). It is not in use.

## Operations notes
- Telemetry starts only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set and `ENVIRONMENT` is not `local`. Alerts: `doodoc-web/infrastructure/azure/alerts.bicep` (deployed separately).
- Origin lock (API only serves traffic that came through Front Door): `doodoc-web/infrastructure/scripts/enable_origin_lock.sh <env>`; env vars `ORIGIN_SECRET`, `ORIGIN_LOCK=off|report|enforce`. A Bicep apply drops what the lock and billing scripts set outside Bicep, so re-run them afterwards.

## Cautions
- Git stores code only; runtime, workers and CI/CD run on Azure.
- Check existing GitHub and Azure resources before pushing or deploying to avoid duplicates.
- Check SKU, quota, price and globally unique names before provisioning.
