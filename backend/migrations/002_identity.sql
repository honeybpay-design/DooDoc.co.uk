-- Identity bridge. Apply only after reviewing the Entra External ID claims.
BEGIN;
CREATE TABLE doodoc.members (
  id uuid PRIMARY KEY,
  external_subject text NOT NULL UNIQUE CHECK (external_subject = btrim(external_subject) AND length(external_subject) BETWEEN 1 AND 255),
  email text NOT NULL CHECK (email = btrim(email) AND length(email) BETWEEN 3 AND 320),
  display_name text NOT NULL DEFAULT '' CHECK (length(display_name) <= 200),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE FUNCTION doodoc.prevent_member_subject_change()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, doodoc
AS $$
BEGIN
  IF NEW.external_subject <> OLD.external_subject THEN
    RAISE EXCEPTION 'external_subject is immutable';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER members_external_subject_immutable
BEFORE UPDATE ON doodoc.members
FOR EACH ROW EXECUTE FUNCTION doodoc.prevent_member_subject_change();

ALTER TABLE doodoc.members ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.members FORCE ROW LEVEL SECURITY;
CREATE POLICY members_self ON doodoc.members
  USING (
    (
      NULLIF(current_setting('app.user_id', true), '') IS NOT NULL
      AND id = NULLIF(current_setting('app.user_id', true), '')::uuid
    )
    OR (
      NULLIF(current_setting('app.user_id', true), '') IS NULL
      AND external_subject = NULLIF(current_setting('app.external_subject', true), '')
    )
  )
  WITH CHECK (id = NULLIF(current_setting('app.user_id', true), '')::uuid);
REVOKE ALL ON doodoc.members FROM PUBLIC;
COMMIT;
