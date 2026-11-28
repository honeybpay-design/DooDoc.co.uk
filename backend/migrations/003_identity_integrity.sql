-- Identity integrity and ownership constraints. Apply after 002_identity.sql.
BEGIN;

ALTER TABLE doodoc.members
  ADD CONSTRAINT members_email_trimmed CHECK (email = btrim(email));

CREATE UNIQUE INDEX members_email_ci_unique
  ON doodoc.members (lower(email));

ALTER TABLE doodoc.documents
  ADD CONSTRAINT documents_owner_fk
  FOREIGN KEY (owner_id) REFERENCES doodoc.members (id);

ALTER TABLE doodoc.transactions
  ADD CONSTRAINT transactions_owner_fk
  FOREIGN KEY (owner_id) REFERENCES doodoc.members (id);

ALTER TABLE doodoc.invoices
  ADD CONSTRAINT invoices_owner_fk
  FOREIGN KEY (owner_id) REFERENCES doodoc.members (id);

CREATE OR REPLACE FUNCTION doodoc.touch_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, doodoc
AS $$
BEGIN
  NEW.updated_at = clock_timestamp();
  RETURN NEW;
END;
$$;

CREATE TRIGGER members_touch_updated_at
BEFORE UPDATE ON doodoc.members
FOR EACH ROW EXECUTE FUNCTION doodoc.touch_updated_at();

CREATE TRIGGER transactions_touch_updated_at
BEFORE UPDATE ON doodoc.transactions
FOR EACH ROW EXECUTE FUNCTION doodoc.touch_updated_at();

CREATE TRIGGER invoices_touch_updated_at
BEFORE UPDATE ON doodoc.invoices
FOR EACH ROW EXECUTE FUNCTION doodoc.touch_updated_at();

COMMIT;
