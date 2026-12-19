# DOO-SEC-004 Data handling, retention and customer rights

| | |
|---|---|
| Version | 0.1 draft (2026-12-19) |
| Owner | **[DECIDE]** information security owner (privacy lead) |
| Approved by / date | (not yet approved) |
| Next review | 12 months after approval |
| ISO 27001:2022 | 5.9, 5.12, 5.13, 5.14, 5.33, 5.34, 8.10, 8.11, 8.12, 8.24 |

## 1. Classes of information

| Class | Examples | Rules |
|---|---|---|
| **Public** | Lessons, Tax-To-Grow, legal texts | Anyone may see. Must be accurate (legal and tax content is reviewed). |
| **Internal** | Logs without personal details, infrastructure code, internal documents | Staff and contractors with a need. |
| **Confidential: personal** | Customer e-mail address, account id | Need to know. Never in logs, tests, chat or tickets. |
| **Confidential: financial** | Income and spending entries, saved invoices (client names, addresses, any bank details typed in), receipts (when built) | As above, plus: tenant-isolated in the database; encrypted in transit and at rest; no copies outside production. |
| **Secret** | Keys, tokens, passwords | DOO-SEC-002 section 4. |

## 2. Rules

1. **Collect the least.** Every new field that stores personal or financial data needs a reason, a retention period and a line in
   `privacy.md` before it ships.
2. **Customer data lives only in production.** Not in dev, stg, tests, screenshots, spreadsheets, e-mail or AI tools.
   Support looks at it only with the customer's request, only the minimum, and notes why.
3. **Encrypted.** TLS 1.2 or higher in transit (Front Door, Storage; HSTS). At rest, platform encryption (**Unverified in the portal**).
   **Decision open:** bank details typed into invoices are stored in plain text in the database; either encrypt that field in the
   application or stop storing it **[DECIDE]**.
4. **Never in logs.** Secrets in URLs are masked (`backend/app/logsafe.py`). Do not log e-mail addresses, amounts, descriptions or
   invoice content.
5. **Exports are untrusted.** Spreadsheet exports neutralise formula cells (`backend/app/accounts/data.py`).
6. **We say what we do.** The privacy text, the product screens and this standard must agree. When they do not, fix the one that
   is wrong before the next release.

## 3. Retention

| Data | Kept | Then |
|---|---|---|
| Income and spending entries, saved invoices, documents | Until the customer erases them or deletes the account | Deleted at once from the database; gone from backups when they expire (14 days in prod) |
| Account (e-mail, sign-in link) | While the account exists | Deleted on account deletion |
| Payment and consent records (Stripe ids, consent time, terms version) | 6 years (tax and consumer law) | Deleted. Contain no financial entries or invoice content |
| Server logs and traces | Up to 90 days (30 in dev and stg) | Expire automatically |
| Messages and complaints | 2 years after closing | Deleted |
| Backups | 14 days (prod), 7 days (dev, stg) | Expire automatically |

Source of truth for the public promise: `frontend/src/legal/privacy.md`. Keep this table and that file identical.

## 4. Customer rights

| Right | How a customer does it | Our deadline |
|---|---|---|
| See / take a copy | Account page: download JSON and spreadsheet | Immediate |
| Delete their content | Account page: "Erase my income, spending and invoices" | Immediate |
| Delete the account | Account page: "Delete my account". The paid membership is cancelled first; nothing is deleted if that fails | Immediate |
| Have the Microsoft sign-in record removed | E-mail us | **One month at most** (the legal limit); **gap:** no automatic removal yet |
| Correct, restrict, object, anything else | E-mail us | One month at most |

The privacy lead logs each e-mailed request (date received, what, date done) and keeps the log for 2 years. Verify the person's
identity by asking them to write from the e-mail address on the account. Do not ask for more personal data than needed.

## 5. Records of processing and impact assessments

Keep a record of processing activities (what personal data, why, where, who sees it, how long, which suppliers) and a data protection
impact assessment for the money summary and, before it is built, receipt upload. **Gap:** neither exists yet.

## 6. Records

Record of processing; DPIAs; rights-request log; retention reviews; privacy text version history.
