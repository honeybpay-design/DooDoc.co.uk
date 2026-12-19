# DOO-SEC-002 Access control

| | |
|---|---|
| Version | 0.1 draft (2026-12-19) |
| Owner | **[DECIDE]** information security owner |
| Approved by / date | (not yet approved) |
| Next review | 12 months after approval |
| ISO 27001:2022 | 5.3, 5.15, 5.16, 5.17, 5.18, 6.1, 6.5, 8.2, 8.3, 8.4, 8.5 |

## 1. Principles

- **Least privilege.** People get the access their job needs and nothing more.
- **Named accounts only.** No shared logins. Every action can be traced to a person.
- **Access is temporary until reviewed.** It is checked every quarter and removed when no longer needed.

## 2. Accounts that must have multi-factor authentication (MFA)

An authenticator app or a hardware key. SMS only if nothing else is offered.

| System | Today | Gap |
|---|---|---|
| Microsoft Azure and Entra administrator accounts | **Unverified** | Confirm and record |
| Key Vault, database and container registry admins | **Unverified** | Confirm and record |
| GitHub accounts (organisation owners and anyone who can push) | **Unverified** | Confirm and record |
| Stripe dashboard | **Unverified** | Confirm and record |
| Domain registrar and DNS | **Unverified** | Confirm and record |
| E-mail accounts of staff | **Unverified** | Confirm and record |
| Customer sign-in (Microsoft Entra External ID) | **Unverified** | Offer MFA to customers; consider requiring it for paying members |

## 3. Production access

- Only people who need it to run or fix the service hold production roles. **[DECIDE: list them.]**
- Use the lowest role that works (Reader, then Contributor; Owner only for the director and a break-glass account).
- Database administrator access is used only to fix a fault or run a migration, and that use is noted in the change record. The app
  itself connects as a **non-superuser** database role so that row-level security applies (`infrastructure/scripts/enable_accounts.sh`
  creates it). No one points the app at a superuser.
- Keep one **break-glass** administrator account, stored offline, tested twice a year, with an alert whenever it signs in.

## 4. Secrets

- Secrets (Stripe keys, session secret, identity provider secret, database passwords) live in **Azure Key Vault** or container-app
  secret references. They never go in git, chat, tickets or screenshots. Today: the repository holds none; the infrastructure scripts
  read them from the environment and store them as secret references (`enable_accounts.sh`, `enable_billing.sh`).
- Rotate a secret at once if it may have been seen, when a person with access leaves, and at least once a year.
- Local `.env` files hold test or sandbox keys (the HMRC sandbox client's file holds an HMRC sandbox secret and Stripe **test** keys).
  They must stay out of git: `hmrc-sandbox-client/.gitignore` excludes `.env`, and on 2026-12-19 it was confirmed that the file is
  not tracked and never appears in the history. Keep only test or sandbox keys in local files, never production keys. Check
  this again whenever a new `.env` file is created.
- `.env.ci` at the repository root holds a **GitHub personal access token** (the file is git-ignored and not tracked). Keep its
  scope to the minimum, give it an expiry, rotate it, and delete the file if nothing uses it. Prefer a read-only deploy key over a personal
  token (the ACR Task only needs to read the code).

## 5. Joiners, movers, leavers

| Event | Do | When |
|---|---|---|
| Joiner | Create named accounts with the lowest role. Set up MFA. Read the standards and sign. | Before first use |
| Mover | Remove access the new role no longer needs | Same week |
| Leaver | Remove Azure, Entra, GitHub, Stripe, registrar, e-mail and any shared secret knowledge. Rotate secrets they knew. Collect devices. | **Same day** |

## 6. Quarterly access review

The owner lists everyone with access to each system in section 2, asks "do they still need it, at this level?", removes what is not
needed, and signs the sheet with the date. Another person (or the director) checks the owner's own access.

## 7. Customer access

Customers sign in through Microsoft Entra External ID. We never see or store their password. A session is a random token held in an
HttpOnly, Secure, SameSite=Lax cookie; only its hash is stored (`backend/app/accounts/sessions.py`). Every data query is limited to
the customer's own workspace in the application and again by row-level security in PostgreSQL (`migrations/0002`, `0003`;
`backend/tests/test_rls_postgres.py`). Download, erase and account deletion need a sign-in from the **last 10 minutes**: a stolen session is not enough. The page sends the
member to sign in again (the provider is told to ask for the password again), the old session is replaced, and the member is e-mailed
whenever one of these actions is done (`backend/app/accounts/data.py`, `backend/tests/test_data_rights.py`). Not yet in place: customer MFA
(see section 2).

## 8. Records

Account and MFA list; quarterly review sheets; joiner and leaver checklists; break-glass test notes; secret rotation log.
