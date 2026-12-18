# DooDoc.co.uk (design-baseline scaffold)
Scaffold from Production Blueprint v2027.1. Not production-ready; rules are illustrative and need expert approval.

    cd backend && pip install -r requirements.txt && pytest -q
    uvicorn app.main:app --reload

## Database (P1 foundation)
Schema: `backend/app/models.py` (blueprint section 20, first slice). Migrations: `backend/migrations` (Alembic).

    cd backend && DATABASE_URL=sqlite:///local.db alembic upgrade head     # local
    DATABASE_URL=postgresql+psycopg://... alembic upgrade head            # Azure (run from a host that can reach the private endpoint)

`0002` enables PostgreSQL row-level security (needs verification against a real PostgreSQL 16 instance).
Outside `ENVIRONMENT=local` the API rejects all requests until Entra External ID token validation is wired.
