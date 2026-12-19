# DOO-SEC-003 Secure development and change

| | |
|---|---|
| Version | 0.1 draft (2026-12-19) |
| Owner | **[DECIDE]** engineering lead |
| Approved by / date | (not yet approved) |
| Next review | 12 months after approval |
| ISO 27001:2022 | 5.8, 8.4, 8.8, 8.9, 8.25 to 8.34 |

## 1. Rules

1. **No change reaches production without a pull request** that passes the automated checks in section 3 and is reviewed.
2. **Reviewer.** A second person reviews. **If only one engineer works on the code**, the compensating controls are: all automated
   checks must pass, the author completes the checklist in section 4 in the pull request, and the director approves production
   releases and keeps that approval. **[DECIDE which case applies.]**
3. **Tested.** New behaviour has tests. A bug fix has a test that failed before the fix.
4. **Secure by default.** Server-side checks decide access; the browser only displays (`backend/app/entitlements.py`). Anything
   that cannot be verified fails closed (`backend/app/auth.py`). Customer data is only read or written through the workspace-scoped
   session, never with an administrator connection.
5. **Environments are separate.** dev, stg and prod. Production data is never copied into dev, stg or tests. Tests use made-up data
   (`backend/tests/helpers.py`).
6. **Infrastructure is code.** Azure resources change through `infrastructure/azure/`, built in CI, not by clicking in the portal.
   Portal changes made in an emergency are written back into the code the same day.
7. **The image that was tested is the image that ships.** One tagged image is promoted dev, then stg, then prod, and production needs
   an explicit tag (`infrastructure/scripts/deploy_api.sh`).
8. **Secrets stay out of the repository** (DOO-SEC-002 section 4).

## 2. AI-assisted code

Part of this code base is written with an AI coding assistant. That is allowed on these terms:

- A named person is accountable for every change, exactly as if they had typed it, and must read it before merging.
- Tests and the checks in section 3 apply in full. A passing test written by the assistant is not a review.
- **Never give the assistant customer data, production credentials or secrets.** Use made-up data.
- Keep the pull request description honest about what was generated. An auditor will ask (ISO 27001 8.30).

## 3. Automated checks required before merge

**Found on 2026-12-19: the CI that existed before this date never ran on GitHub.** It sat in `doodoc-web/.github/`, which GitHub does
not read, and the repository's `.gitignore` excluded `.github/` anyway. It was replaced by workflows at the repository root
(`.github/workflows/`), and `.gitignore` now excludes only `.github/modernize/`. **The new workflows are written and their syntax
checked, but they have not yet run on GitHub: push them, watch the first run, and fix what it finds before relying on them.**

| Check | Where | Status |
|---|---|---|
| Backend tests | `ci.yml` job `backend` | Written, not yet run on GitHub |
| Infrastructure files build for dev, stg, prod (and the alerts file) | job `iac` | Written, not yet run on GitHub |
| Frontend type check, tests and build | job `frontend` | Written, not yet run on GitHub |
| Backend tests against real PostgreSQL (row-level security, migrations, delete-account order) | job `backend-postgres` | Written, not yet run on GitHub. These tests have never run on a real database in this environment either |
| Dependency vulnerabilities: `pip-audit`, `npm audit` (blocks on high or critical in what ships; test tooling is reported only) | job `supply-chain` | Written, not yet run on GitHub. Local run on 2026-12-19: backend none found; frontend none in shipped packages, 3 in the test tool `vitest` (2 critical, 1 moderate), fix is a major upgrade (5.x) still to do |
| Secret scanning of the full history | job `secrets` (gitleaks) | Written, not yet run on GitHub. Also switch on GitHub secret scanning and push protection in the repository settings |
| Static analysis | `codeql.yml` (Python, JavaScript/TypeScript, weekly and on pull requests) | Written, not yet run on GitHub |
| Update proposals | `dependabot.yml` (pip, npm, docker, actions, weekly) | Written, not yet active |
| Container image scan | | **Gap** |

Branch protection on `main`: require a pull request, require the checks to pass, block force-push. **[Unverified; set and
screenshot.]**

## 4. Pull request checklist

- [ ] Tests added or updated, and they pass.
- [ ] No secret, key, personal data or real customer detail in code, tests, logs or screenshots.
- [ ] Anything new that reads or writes customer data is covered by workspace isolation and has a test showing another customer cannot reach it.
- [ ] Anything new that changes money, plans or access checks on the server, not only in the page.
- [ ] Anything new that stores personal data updates `privacy.md`, DOO-SEC-004 and the legal version.
- [ ] Inputs are limited in size and validated; outputs are escaped; no new outside calls without an allow-list.
- [ ] Failure paths checked: what happens when the database, Stripe or the identity provider is down?
- [ ] Rollback is known.

## 5. Vulnerabilities and patching

| Severity | Fix or mitigate within **[DECIDE: proposed]** |
|---|---|
| Critical, or being exploited | 7 days (immediately if exploited) |
| High | 30 days |
| Medium | 90 days |
| Low | next planned release |

Dependencies are pinned (`backend/requirements.txt`) so a surprise upgrade cannot ship, which also means **we must update them on
purpose**: review automated update proposals at least monthly. Subscribe to advisories for Python, Node, Azure and Stripe.

## 6. Releases

1. Merge to `main` after review. 2. Deploy to dev, check. 3. Promote the same tag to stg, check. 4. Promote to prod with the explicit
tag, check `/v1/health`, watch alerts for 30 minutes. 5. Record who, what, when in the pull request. Roll back by redeploying the
previous tag. **Database migrations** must work with both the old and the new code for one release.

## 7. Independent testing

A penetration test by an outside firm before launch and then yearly, and after any major change to sign-in, payments or data storage.
Findings are tracked to closure.

## 8. Records

Pull requests with reviews and check results; branch-protection export; release log; vulnerability scan results with fix dates;
penetration test report and retest; list of AI-assisted changes if requested.
