BEGIN;

CREATE TABLE doodoc.enquiries (
  id uuid PRIMARY KEY,
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
  email text NOT NULL CHECK (length(btrim(email)) BETWEEN 3 AND 320),
  message text NOT NULL CHECK (length(btrim(message)) BETWEEN 1 AND 5000),
  created_at timestamptz NOT NULL DEFAULT now()
);

REVOKE ALL ON doodoc.enquiries FROM PUBLIC;
COMMIT;
