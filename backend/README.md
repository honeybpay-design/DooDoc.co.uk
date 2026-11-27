# Backend data foundation

Status: migration boundary implemented locally; database, Entra External ID
configuration, and deployment are still required before production.

Run the API after installing `requirements.txt` and copying `.env.example` to
`.env`:

```powershell
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

`/healthz` is public, `/readyz` checks PostgreSQL, and `/v1/me` requires a
validated Entra token. The API does not yet expose records or documents until
external-subject-to-internal-user mapping is added.

`migrations/001_records.sql` defines documents, transactions, and invoices using UUID identifiers, exact decimal amounts, owner-based row-level security, and a composite foreign key so a transaction cannot refer to another owner's document. The migration revokes public access; no runtime privileges are granted automatically.

A future trusted API must validate the identity provider's token (signature, issuer, audience, expiry and other required claims), map the verified identity to an internal UUID, start a database transaction, set `app.user_id` with transaction-local scope using a parameterized `set_config`, and perform all queries in that transaction. It must never accept that UUID or a database session setting from a browser as proof of identity. Connections must not retain identity context across transactions. The runtime database role must not own tables, bypass RLS, be a superuser, or have schema modification privileges. A custom PostgreSQL setting is not an authentication mechanism: arbitrary SQL or direct database access by an attacker who can change it would defeat this design. Protect database access and prevent SQL injection.

`tests/rls.sql` is intended for a disposable PostgreSQL database after applying the migration. It creates a non-bypass test role inside a transaction and rolls back changes. It requires an administrator permitted to create roles. It has not been executed. Do not run it against production.

Before release, add and verify identity mapping, API authorization, profile data, audit controls, safe document storage and lifecycle, upload size and content verification, malware handling, idempotency, backups, migrations, observability, and end-to-end tests. Current frontend expects PocketBase contracts and is not wired to this schema.
