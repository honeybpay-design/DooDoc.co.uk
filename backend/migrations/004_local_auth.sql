-- Local email/password auth for development and controlled E2E only.
-- Production must use AUTH_MODE=entra and Entra External ID.
BEGIN;

ALTER TABLE doodoc.members ADD COLUMN vat_registered boolean NOT NULL DEFAULT false;

CREATE TABLE doodoc.credentials (
  member_id uuid PRIMARY KEY REFERENCES doodoc.members (id) ON DELETE CASCADE,
  email text NOT NULL UNIQUE CHECK (email = btrim(email) AND length(email) BETWEEN 3 AND 320),
  password_hash text NOT NULL CHECK (length(password_hash) BETWEEN 80 AND 500),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX credentials_email_ci_unique ON doodoc.credentials (lower(email));
REVOKE ALL ON doodoc.credentials FROM PUBLIC;

CREATE TRIGGER credentials_touch_updated_at
BEFORE UPDATE ON doodoc.credentials
FOR EACH ROW EXECUTE FUNCTION doodoc.touch_updated_at();

COMMIT;
