-- Identity bridge. Apply only after reviewing the Entra External ID claims.
BEGIN;
CREATE TABLE doodoc.members (
  id uuid PRIMARY KEY,
  external_subject text NOT NULL UNIQUE CHECK (length(btrim(external_subject)) BETWEEN 1 AND 255),
  email text NOT NULL CHECK (length(btrim(email)) BETWEEN 3 AND 320),
  display_name text NOT NULL DEFAULT '' CHECK (length(display_name) <= 200),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE doodoc.members ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.members FORCE ROW LEVEL SECURITY;
CREATE POLICY members_self ON doodoc.members
  USING (id = NULLIF(current_setting('app.user_id', true), '')::uuid)
  WITH CHECK (id = NULLIF(current_setting('app.user_id', true), '')::uuid);
REVOKE ALL ON doodoc.members FROM PUBLIC;
COMMIT;
