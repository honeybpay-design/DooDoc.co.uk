# Backend data foundation

Status: API/PostgreSQL integration implemented locally; database migrations,
Entra External ID configuration, document storage, and deployment verification
are still required before production.

Run the API after installing `requirements.txt` and copying `.env.example` to
`.env`:

```powershell
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

`/healthz` is public, `/readyz` checks PostgreSQL, and `/v1/me` requires a
validated Entra token. Authenticated CRUD reads and creates are available at
`/v1/documents`, `/v1/transactions`, and `/v1/invoices`; each supports
authenticated list/create/update/delete operations. `owner_id` is always
derived from the validated subject and is never accepted from the client.
Document binary upload/storage lifecycle remains separate release work.

`migrations/001_records.sql` defines documents, transactions, and invoices using UUID identifiers, exact decimal amounts, owner-based row-level security, and a composite foreign key so a transaction cannot refer to another owner's document. `migrations/002_identity.sql` adds the external-subject identity bridge, `migrations/003_identity_integrity.sql` adds owner foreign keys, case-insensitive email uniqueness, and update timestamp triggers, and `migrations/004_local_auth.sql` adds development-only local credentials and VAT settings. `migrations/005_enquiries.sql` stores public contact enquiries. The migrations revoke public access; no runtime privileges are granted automatically.

A trusted API must validate the identity provider's token (signature, issuer, audience, expiry and other required claims), set the validated subject with transaction-local scope for the member lookup, map it to an internal UUID, then set `app.user_id` and perform all queries in that transaction. It must never accept that UUID or a database session setting from a browser as proof of identity. Connections must not retain identity context across transactions. The runtime database role must not own tables, bypass RLS, be a superuser, or have schema modification privileges. A custom PostgreSQL setting is not an authentication mechanism: arbitrary SQL or direct database access by an attacker who can change it would defeat this design. Protect database access and prevent SQL injection.

`tests/rls.sql` is intended for a disposable PostgreSQL database after applying migrations 001–003. It creates a non-bypass test role inside a transaction and rolls back changes. It requires an administrator permitted to create roles. It has not been executed. Do not run it against production.

For local testing, set `AUTH_MODE=local` and a long random `JWT_SECRET`; this mode is not a production identity solution. Production must use `AUTH_MODE=entra` with validated Entra tokens. The frontend now uses the API client and PostgreSQL-backed routes instead of PocketBase. Before release, verify identity mapping, API authorization, profile data, audit controls, safe document storage and lifecycle, upload size and content verification, malware handling, idempotency, backups, migrations, observability, and end-to-end tests.
