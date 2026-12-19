# Audit readiness pack: DooDoc (Honey-B2024 Ltd)

Working draft by engineering, 2026-12-19. **This is not a certification, not a statement of compliance and not legal advice.**
Every status below is what the repository and infrastructure files show today. Anything that lives outside them (Azure portal
settings, Microsoft Entra configuration, company policies, staff) is marked **Unverified** or **Process** and must be confirmed by a
person before an auditor sees it. Annex A numbering and titles are from ISO/IEC 27001:2022, written from memory: check them against
your licensed copy of the standard before use.

Status key: **Evidenced** (the file named proves it) | **Partial** (exists, with a stated hole) | **Gap** (not there) |
**Process** (a company policy or routine, not code: needs an owner and written evidence) | **Inherited** (provided by Microsoft Azure, evidenced by their reports) | **N/A** (with the reason).

---

## 1. Which certificates apply to this product

| Scheme | Applies? | Why |
|---|---|---|
| **CE marking** | **No** | CE marks physical products and regulated equipment (toys, machinery, radio equipment, medical devices and similar) sold in the EU. A web service for sole traders has no CE route. A seller that says "CE certified" about this product would be making a false claim. The UK equivalent, **UKCA**, is also for goods. **Ask whoever requested CE what they actually need.** It is very often a security questionnaire or Cyber Essentials. |
| **ISO/IEC 27001:2022** (information security management system) | **Yes, this is the one** | The standard way to show a SaaS holds customer data safely. Certified by a UKAS-accredited certification body. |
| **Cyber Essentials / Cyber Essentials Plus** (UK, NCSC scheme) | **Recommended first** | Fast (weeks), inexpensive, often required by UK buyers. Plus adds an independent technical test. Not related to CE marking despite the similar letters. |
| ISO/IEC 27701 (privacy extension) | Later | Builds on 27001. Useful because the product holds personal financial data. |
| ISO 9001 (quality) | Only if a customer demands it | Not a security standard. |
| ISO 22301 (business continuity) | Later | Continuity is covered inside 27001 controls 5.29 and 5.30 at first. |
| SOC 2 | Only if US or enterprise buyers ask | Different framework, overlapping evidence. |
| PCI DSS | Minimal | Card payments go through Stripe's hosted Checkout page and the app never receives card numbers (`backend/app/billing/gateway.py`). Confirm the lightest self-assessment (SAQ A) with Stripe and your acquirer. |
| UK GDPR / Data Protection Act 2018 | **Yes, the law** | ICO registration number is in `frontend/src/company.ts`. Privacy text: `frontend/src/legal/privacy.md`. |
| HMRC software recognition | Only if you will submit to HMRC | The web app makes no HMRC API calls today (checked in `backend/app`). If that is planned, HMRC has its own approval and security checks. Confirm with HMRC. |

## 2. Realistic path to Q1 2027

Today is 19 December 2026, about 14 weeks before the end of Q1. Honest view:

- **Cyber Essentials (and Plus):** achievable inside Q1 if devices, accounts and Azure admin access are cleaned up first. Weeks.
- **ISO 27001 certification:** the certification body audits in two stages. Stage 2 expects the management system to have **already operated**: written scope, risk assessment, Statement of Applicability, policies, an internal audit and a management review, all with dated records. A first-time small company normally needs several months. **Stage 1 in Q1 2027 is realistic; the certificate more likely lands in Q2.** Book a UKAS-accredited body now, because auditors have waiting lists.
- Technical gaps in section 6 are the smaller part of the work. Most of ISO 27001 is written policy, records and people practice.

| When | Do |
|---|---|
| Weeks 1-2 | Name the information security owner. Fix scope (section 3). Choose a certification body and ask them what they need. Close the P1 gaps in section 6. |
| Weeks 3-6 | Risk assessment and Statement of Applicability (section 4 is the draft). Core policies. Supplier list and data processing agreements. Enable MFA everywhere. |
| Weeks 7-10 | Run the controls and keep dated records: access reviews, backup restore drill, incident exercise, training. Cyber Essentials Plus. |
| Weeks 11-14 | Internal audit, management review, independent penetration test, fix findings. Stage 1. |

## 3. What an auditor needs to be told about the system

**Scope (proposed):** design, development, hosting and support of the DooDoc web service for UK sole traders, run by Honey-B2024 Ltd, including the Azure environments dev, stg and prod.

**Architecture** (source: `infrastructure/azure/`, `backend/app/`):
- Browser -> Azure Front Door with WAF and rate limiting (`modules/edge.bicep`) -> API in Azure Container Apps (`modules/apps.bicep`), reachable only through Front Door via an origin lock (`backend/app/origin.py`).
- API -> Azure Database for PostgreSQL, public access disabled, private endpoint (`modules/data.bicep`).
- Documents container in private Blob Storage, shared keys disabled, TLS 1.2 minimum (`modules/core.bicep`). **Nothing is uploaded there yet.**
- Secrets in Azure Key Vault with RBAC, public access disabled and purge protection in prod; the app reads them through a managed identity (`modules/core.bicep`, `apps.bicep`).
- Region: UK South (`main.bicep`).
- Sign-in: Microsoft Entra External ID, authorization code with PKCE, state and nonce, ID token verified against the provider's keys (`backend/app/accounts/oidc.py`). Sessions are server-side; only a SHA-256 of the token is stored (`accounts/sessions.py`).
- Payments: Stripe Checkout and Customer Portal; Stripe webhooks verified by signature and de-duplicated (`backend/app/billing/`).

**Data classes**

| Class | Examples | Where |
|---|---|---|
| Public | Lessons, Tax-To-Grow, legal texts | Code |
| Personal | Email address, account id | PostgreSQL (`users`) |
| Confidential financial | Income and spending entries, saved invoices (customer names, addresses, any bank details typed in) | PostgreSQL (`transactions`, `invoices`) under row-level security |
| Payment and consent records | Stripe customer and subscription ids, consent time and terms version | PostgreSQL, kept 6 years |
| Secrets | Stripe keys, session secret, OIDC client secret | Key Vault |
| Operational | Logs, traces | Azure Monitor / Log Analytics (30 days dev and stg, 90 days prod) |

**Suppliers and sub-processors** (each needs a data processing agreement on file: **Process**): Microsoft (Azure hosting, Front Door, Entra External ID, Azure Monitor), Stripe (payments), the SMTP email provider (**not named in the repository, confirm which**), GitHub (source code and CI). Outbound-only, no customer data: GOV.UK Atom feeds (`backend/app/updates/feeds.py`, allow-listed to GOV.UK). Azure AI resources are provisioned (`modules/ai.bicep`) but **no application code uses them**; say so if asked, and revisit before the document-reading feature is built.

## 4. ISO/IEC 27001:2022 Annex A, draft Statement of Applicability

The Statement of Applicability is the document an auditor reads first. This is its working draft. "Evidence" names a file or the missing thing.

### A.5 Organizational controls (37)

| # | Control | Status | Evidence or what is needed |
|---|---|---|---|
| 5.1 | Policies for information security | Partial | Drafts written in `docs/standards/` (DOO-SEC-001 to 008). **Not in force until the director approves and dates them.** Still to write: cryptography and key management, and a data retention schedule as its own document (today inside DOO-SEC-004). |
| 5.2 | Roles and responsibilities | Process | Name the owner. `docs/legal/INTERNAL_PROCEDURES.md` section 1 has an unfilled "who does what". |
| 5.3 | Segregation of duties | Process | Needed even for a small team: who can deploy to prod vs who approves. |
| 5.4 | Management responsibilities | Process | Director sign-off on the policy and resources. |
| 5.5 | Contact with authorities | Partial | ICO registered (`company.ts`). Add a contact list: ICO, Action Fraud, NCSC, police. |
| 5.6 | Special interest groups | Process | Light: NCSC and Microsoft security advisories subscription. |
| 5.7 | Threat intelligence | Gap | Subscribe to advisories for Python, Node, Azure and Stripe; record that you read them. |
| 5.8 | Security in project management | Partial | `docs/LAUNCH_CHECKLIST.md` tracks security items per feature. Add a short security review step to each project. |
| 5.9 | Inventory of assets | Partial | Section 3 is the start. Add laptops, accounts, domains, certificates. |
| 5.10 | Acceptable use | Partial | Draft: DOO-SEC-008. Not yet approved. |
| 5.11 | Return of assets | Process | Needed when anyone leaves. |
| 5.12 | Classification of information | Partial | Section 3 data classes. Adopt formally. |
| 5.13 | Labelling | Process | Low effort: label documents by class. |
| 5.14 | Information transfer | Evidenced | TLS 1.2+ at the edge and storage (`edge.bicep`, `core.bicep`), HSTS (`backend/app/main.py`). Email policy still to write. |
| 5.15 | Access control | Partial | Customers: tenant isolation (below). Staff: Azure RBAC (`enableRbacAuthorization`). Write an access control policy. |
| 5.16 | Identity management | Partial | Customers: Entra External ID. Staff: Azure/GitHub accounts, **Unverified**. |
| 5.17 | Authentication information | Partial | Customer passwords are held by Entra, never by us. Staff MFA **Unverified**. Customer MFA **Unverified**. |
| 5.18 | Access rights | Gap | No access review on record. Do a quarterly review of Azure, Key Vault, GitHub, Stripe and Entra admins and keep the record. |
| 5.19 | Supplier relationships | Gap | No supplier register or risk assessment. Section 3 lists them. |
| 5.20 | Security in supplier agreements | Gap | Collect and file the Microsoft, Stripe, GitHub and email provider data processing terms. |
| 5.21 | ICT supply chain | Partial | Python packages are fully pinned (`backend/requirements.txt`). No scanning (see 8.8). |
| 5.22 | Monitoring and review of supplier services | Gap | Yearly review of supplier certificates (Microsoft and Stripe publish theirs). |
| 5.23 | Cloud services | Partial | UK South region, private networking. Write the cloud policy and exit plan. |
| 5.24 | Incident management planning | Partial | `docs/legal/INTERNAL_PROCEDURES.md` section 5 (personal data breach) is a draft. Needs roles, severity levels, contact list. |
| 5.25 | Assessment of events | Gap | Needs the incident process above. |
| 5.26 | Response to incidents | Partial | As 5.24. Tabletop exercise not done. |
| 5.27 | Learning from incidents | Process | Post-incident review template. |
| 5.28 | Collection of evidence | Partial | Audit events table (`models.py`), logs. No forensic procedure. |
| 5.29 | Security during disruption | Gap | No continuity plan. |
| 5.30 | ICT readiness for continuity | Partial | Autoscaling (`min/maxReplicas`), zone-redundant storage in stg and prod, PostgreSQL backups 7 days (dev, stg) and 14 days (prod), no geo-redundancy. **No restore drill, no recovery targets (RPO, RTO).** |
| 5.31 | Legal and regulatory requirements | Partial | UK GDPR, consumer law (DMCC) texts exist, solicitor review outstanding (`LEGAL_REVIEWED` is false). Add a register of obligations. |
| 5.32 | Intellectual property | Process | Licences of dependencies; the source is in a private repository. |
| 5.33 | Protection of records | Partial | Billing and consent records kept 6 years (`privacy.md`). |
| 5.34 | Privacy and PII | Partial | Privacy text, download, erase and delete-account built (`accounts/data.py`). Gaps: no record of processing activities, no DPIA, no Entra identity deletion. |
| 5.35 | Independent review | Gap | No penetration test or internal audit. |
| 5.36 | Compliance with policies | Process | Needs the policies first. |
| 5.37 | Documented operating procedures | Partial | `infrastructure/scripts/*.sh`, launch checklist. Write runbooks: deploy, rollback, restore, rotate secrets. |

### A.6 People controls (8)

| # | Control | Status | Evidence or what is needed |
|---|---|---|---|
| 6.1 | Screening | Process | Applies to anyone with production access. |
| 6.2 | Terms of employment | Process | Add confidentiality and security duties. |
| 6.3 | Awareness and training | Gap | Required by DOO-SEC-008 section 6, none recorded yet. |
| 6.4 | Disciplinary process | Process | Part of employment terms. |
| 6.5 | After termination | Process | Offboarding checklist: remove Azure, GitHub, Stripe access the same day. |
| 6.6 | Confidentiality agreements | Process | Staff and contractors. |
| 6.7 | Remote working | Process | Policy for laptops and home networks. |
| 6.8 | Event reporting | Gap | A way for staff and customers to report. See the `security.txt` item in section 6. |

### A.7 Physical controls (14)

For a cloud-hosted service the datacentre controls (7.1 to 7.5, 7.8, 7.11 to 7.13) are **Inherited** from Microsoft: obtain their audit reports from the Service Trust Portal and file them. What remains is yours:

| # | Control | Status | Evidence or what is needed |
|---|---|---|---|
| 7.1-7.6 | Perimeters, entry, offices, monitoring, environmental threats, secure areas | Inherited / Process | Microsoft for hosting. Your office or home working: write what applies. |
| 7.7 | Clear desk and clear screen | Process | Policy. |
| 7.8 | Equipment siting | Inherited / Process | Datacentre: Microsoft. Laptops: yours. |
| 7.9 | Assets off-premises | Process | Laptops and phones outside the office. |
| 7.10 | Storage media | Process | USB and external drives policy. |
| 7.11-7.13 | Utilities, cabling, maintenance | Inherited | Microsoft. |
| 7.14 | Disposal or re-use | Process | Laptop wipe and disposal record. |

### A.8 Technological controls (34)

| # | Control | Status | Evidence or what is needed |
|---|---|---|---|
| 8.1 | User endpoint devices | Process | Disk encryption, screen lock, updates. Cyber Essentials covers this. |
| 8.2 | Privileged access rights | Unverified | Who holds Azure Owner, Key Vault and database admin, and are they MFA-protected? Record it. |
| 8.3 | Information access restriction | Evidenced | Row-level security, deny by default (`migrations/0002`, `0003`); each query also filters by workspace; `tests/test_rls_postgres.py`. Run those tests in CI against PostgreSQL: they were skipped in the latest local run. |
| 8.4 | Access to source code | Unverified | GitHub org settings: MFA, branch protection, who can push. |
| 8.5 | Secure authentication | Partial | OIDC with PKCE, state, nonce (`accounts/oidc.py`); sessions HttpOnly, Secure, SameSite=Lax (`accounts/sessions.py`). Erase, delete and download need a sign-in from the last 10 minutes and e-mail the member (`accounts/data.py`). Customer MFA unverified. |
| 8.6 | Capacity management | Evidenced | Autoscaling and budgets (`environments/*.bicepparam`, `budgets.bicep`). |
| 8.7 | Protection against malware | Gap | Not needed until file upload exists; **required before the receipt feature ships** (type and content checks, scanning). |
| 8.8 | Technical vulnerabilities | Partial | `pip-audit` clean on 2026-12-19; `npm audit` clean for shipped packages (3 findings in the `vitest` test tool, upgrade pending). Scanning, Dependabot and CodeQL are written in `.github/workflows/` but **have not run on GitHub yet**. Container image scan is still missing. |
| 8.9 | Configuration management | Evidenced | Infrastructure as code (`infrastructure/azure/`), built in CI. |
| 8.10 | Information deletion | Partial | `accounts/data.py` deletes customer content and the account, Stripe cancelled first. PostgreSQL test written but **not yet run**. Backups expire within the retention window. |
| 8.11 | Data masking | Partial | Secrets in URLs are masked in logs (`logsafe.py`). |
| 8.12 | Data leakage prevention | Partial | `Cache-Control: no-store` on the API, CSP, no analytics cookies. No bulk-export alerting. |
| 8.13 | Information backup | Partial | Managed PostgreSQL backups (7 or 14 days). Restore never tested. |
| 8.14 | Redundancy | Partial | Zone-redundant storage in stg and prod. Database high availability **Unverified**. |
| 8.15 | Logging | Partial | Azure Monitor with 30 or 90 day retention (`monitoring.bicep`); an audit events table for data changes. Sign-in successes and failures are logged without personal details. |
| 8.16 | Monitoring activities | Partial | Availability, 5xx, latency and restart alerts (`alerts.bicep`). Security alert rules written (`alerts.bicep`) and events logged (`security_log.py`), **not yet deployed**. |
| 8.17 | Clock synchronization | Inherited | Azure platform. |
| 8.18 | Privileged utility programs | Process | Restrict database admin tools. |
| 8.19 | Software on operational systems | Evidenced | The same tagged container image is promoted dev, then stg, then prod, and prod needs an explicit tag (`infrastructure/scripts/deploy_api.sh`). |
| 8.20 | Network security | Evidenced | WAF, origin lock, private endpoints, public access disabled on database, storage and Key Vault. Exception: the AI resources in `ai.bicep` have public network access enabled (local key auth disabled); no app code uses them today. |
| 8.21 | Network services | Inherited | Microsoft. |
| 8.22 | Network segregation | Evidenced | Virtual network and separate environments (`network.bicep`, `netPrefix` per env). |
| 8.23 | Web filtering | Process | Staff browsing. |
| 8.24 | Use of cryptography | Partial | TLS 1.2+, HSTS, hashed session tokens, Key Vault with purge protection in prod. Encryption at rest is the Azure default, **Unverified** in the portal. Bank details in invoices are stored unencrypted at field level. No cryptography policy or key rotation record. |
| 8.25 | Secure development life cycle | Partial | Tests (209 backend, 88 frontend at last run), typed code, security notes in code. No written SDLC. |
| 8.26 | Application security requirements | Partial | This repo documents them in code comments. Write them down once. |
| 8.27 | Secure architecture principles | Partial | Deny-by-default tenancy, fail-closed auth (`auth.py`), server-side entitlements (`entitlements.py`). Write the principles down. |
| 8.28 | Secure coding | Partial | Input limits, parameterised queries (SQLAlchemy), strict CSP, CSV formula neutralisation on export. No static analysis tool. |
| 8.29 | Security testing | Partial | Unit and HTTP tests; a real-HTTP identity provider test. Frontend and PostgreSQL tests are in the new CI, **which has not run on GitHub yet** (the previous CI never ran: it was in a folder GitHub ignores and excluded by `.gitignore`). No penetration test. |
| 8.30 | Outsourced development | Process | Code is written with an AI assistant under developer supervision. Record that, and who reviews what, so the answer is ready when asked. |
| 8.31 | Environment separation | Evidenced | dev, stg and prod parameter files. |
| 8.32 | Change management | Partial | Git history and infrastructure as code. **No branch protection or review record: work currently sits uncommitted on `main`.** Turn on branch protection requiring the CI checks and a pull request. |
| 8.33 | Test information | Evidenced | Tests use synthetic data and throwaway databases (`tests/helpers.py`). Never copy production data into test. |
| 8.34 | Protection during audit testing | Process | Rules for auditors and penetration testers touching production. |

## 5. Questions auditors will ask, and what you can answer today

| Question | Answer today | Evidence | Open |
|---|---|---|---|
| What is in scope? | Section 3 | this file | Director to approve |
| Where is customer data held? | Azure UK South | `main.bicep` | Confirm Stripe and the email provider's locations |
| How are customers kept apart? | Row-level security in PostgreSQL plus a workspace filter in each query | migrations 0002 and 0003, `tests/test_rls_postgres.py` | Run the PostgreSQL tests in CI |
| How do customers sign in? | Microsoft Entra External ID, PKCE; we never see passwords | `accounts/oidc.py` | MFA setting |
| How do you protect sessions? | Random token, SHA-256 stored, HttpOnly Secure SameSite=Lax, 30-day sliding expiry; sensitive actions need a sign-in from the last 10 minutes | `accounts/sessions.py`, `accounts/data.py` | Customer MFA |
| How is data encrypted? | In transit TLS 1.2+; at rest Azure platform encryption | `edge.bicep`, `core.bicep` | Confirm in the portal; decide on field-level encryption for bank details |
| How are secrets managed? | Key Vault, managed identity, secret references; none in the repository | `apps.bicep`, `enable_accounts.sh` | Rotation schedule |
| How do you handle card data? | We do not. Stripe hosts Checkout | `billing/gateway.py` | SAQ A confirmation |
| How is a webhook trusted? | Stripe signature, event de-duplication, out-of-order protection | `billing/webhook.py` | |
| Backups and recovery? | Managed backups, 7 to 14 days | `data.bicep` | **Restore drill; RPO and RTO** |
| Business continuity plan? | None yet | | **Write it** |
| How do you detect attacks? | WAF, uptime and error alerts; security events logged and alert rules written | `alerts.bicep`, `security_log.py` | **Deploy and test the alert rules** |
| What is the incident process? | Draft breach procedure | `docs/legal/INTERNAL_PROCEDURES.md` section 5 | Roles, severity, exercise, 72-hour ICO rule |
| How do you manage vulnerabilities? | Pinned dependencies, `pip-audit` and `npm audit` (clean for shipped code on 2026-12-19), Dependabot and CodeQL written | `requirements.txt`, `.github/` | **First CI run; patch deadlines approved (DOO-SEC-003)** |
| How is code changed and released? | Git, tests, infrastructure as code, one image promoted dev, stg, prod | `.github/workflows/ci.yml`, `deploy_api.sh` | **First CI run, branch protection, pull requests** |
| Who has production access? | Unverified | | **List and review** |
| How do customers exercise their rights? | Download, erase, delete on the Account page; email for the rest | `accounts/data.py`, `privacy.md` | Entra identity deletion; record of processing; DPIA |
| How long do you keep data? | Content until the customer deletes it; billing records 6 years; logs 30 or 90 days; backups 7 or 14 days | `privacy.md`, `monitoring.bicep` | Solicitor confirmation |
| Do you use AI on customer data? | No application code does | `grep` of `backend/app` | Revisit before the receipt-reading feature |
| Which suppliers touch customer data? | Microsoft, Stripe, email provider, GitHub (code only) | section 3 | Agreements and risk review |
| Staff screening, training, leavers? | Not yet documented | | **Policies and records** |
| Independent testing? | None | | **Penetration test** |

## 6. Gaps to close, in order

**P1: before any audit evidence is collected (weeks 1-4)**
1. Appoint the information security owner and approve the scope. (Director)
2. Enforce MFA for every Azure, Entra, GitHub and Stripe admin. Record who has which access. (Director, Eng)
3. ~~Re-authentication before download, erase and delete; e-mail on those events.~~ **Done in code 2026-12-19** (`accounts/data.py`). (Eng)
4. Push the new CI (`.github/workflows/`), watch its first run, fix what it finds, then require the checks with branch protection and pull requests. Enable GitHub secret scanning and push protection. Upgrade `vitest`. (Eng)
5. Deploy the security alert rules in `alerts.bicep` to each environment, test one, tune the thresholds. (Eng)
6. Restore drill from a backup, with the result written down. Set RPO and RTO. (Eng)
7. Make the `backend-postgres` CI job pass: those tests have never run on a real database in this environment. (Eng)

**P2: weeks 3-8**
8. Write the policies listed under 5.1, plus a risk register and risk treatment plan. (Director, Eng)
9. Supplier register and data processing agreements on file. (Director)
10. Business continuity and incident plans, then one tabletop exercise. (Director, Eng)
11. Decide field-level encryption or removal for bank details in invoices. (Eng)
12. Record of processing activities and a DPIA for the money summary and receipts. (Director)
13. Delete the user in Microsoft Entra on account deletion (needs Microsoft Graph permission). (Eng)
14. `security.txt` and a security contact mailbox. (Eng)

**P3: weeks 8-14**
15. Staff training and screening records, leaver checklist. (Director)
16. Independent penetration test; fix and retest. (Director)
17. Internal audit and management review. (Director)
18. Before the receipt feature: malware scanning, file type checks, size and quota limits, blob deletion on erase. (Eng)

## 7. Evidence to keep from now on

Auditors want dated records, not intentions. Start a folder for: access reviews, restore drill results, incident exercise notes, training attendance, supplier agreements and certificates, policy approvals, change records (pull requests), vulnerability scan results and the fix dates, penetration test report, management review minutes.
