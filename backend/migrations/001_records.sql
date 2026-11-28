-- Application schema candidate. Apply only through a reviewed migration process.
-- A trusted API must validate identity and set app.user_id locally in each transaction.
-- The runtime role must not own these tables, have BYPASSRLS, or be a superuser.
BEGIN;
CREATE SCHEMA doodoc;
REVOKE ALL ON SCHEMA doodoc FROM PUBLIC;

CREATE TABLE doodoc.documents (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL,
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
  storage_key text NOT NULL UNIQUE,
  original_filename text NOT NULL CHECK (length(original_filename) BETWEEN 1 AND 255),
  content_type text NOT NULL CHECK (content_type IN ('application/pdf', 'image/jpeg', 'image/png')),
  size_bytes bigint NOT NULL CHECK (size_bytes BETWEEN 1 AND 10485760),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, id)
);

CREATE TABLE doodoc.transactions (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL,
  document_id uuid,
  type text NOT NULL CHECK (type IN ('income', 'expense')),
  transaction_date date NOT NULL,
  description text NOT NULL CHECK (length(btrim(description)) BETWEEN 1 AND 200),
  amount numeric(14, 2) NOT NULL CHECK (amount > 0),
  vat numeric(14, 2) NOT NULL DEFAULT 0 CHECK (vat >= 0 AND vat <= amount),
  category text NOT NULL CHECK (length(btrim(category)) BETWEEN 1 AND 100),
  status text NOT NULL CHECK (status IN ('confirmed', 'review')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (owner_id, document_id) REFERENCES doodoc.documents (owner_id, id)
);

CREATE TABLE doodoc.invoices (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL,
  number text NOT NULL CHECK (length(btrim(number)) BETWEEN 1 AND 100),
  from_name text NOT NULL DEFAULT '' CHECK (length(from_name) <= 200),
  client text NOT NULL CHECK (length(btrim(client)) BETWEEN 1 AND 200),
  description text NOT NULL DEFAULT '' CHECK (length(description) <= 5000),
  amount numeric(14, 2) NOT NULL CHECK (amount > 0),
  issue_date date NOT NULL,
  due_date date NOT NULL CHECK (due_date >= issue_date),
  status text NOT NULL CHECK (status IN ('paid', 'unpaid')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, number)
);

CREATE INDEX documents_owner_created_idx ON doodoc.documents (owner_id, created_at DESC, id);
CREATE INDEX transactions_owner_date_idx ON doodoc.transactions (owner_id, transaction_date DESC, id);
CREATE INDEX transactions_owner_document_idx ON doodoc.transactions (owner_id, document_id);
CREATE INDEX invoices_owner_created_idx ON doodoc.invoices (owner_id, created_at DESC, id);

ALTER TABLE doodoc.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.documents FORCE ROW LEVEL SECURITY;
ALTER TABLE doodoc.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.transactions FORCE ROW LEVEL SECURITY;
ALTER TABLE doodoc.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_owner ON doodoc.documents
  USING (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
  WITH CHECK (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
CREATE POLICY transactions_owner ON doodoc.transactions
  USING (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
  WITH CHECK (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
CREATE POLICY invoices_owner ON doodoc.invoices
  USING (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
  WITH CHECK (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
REVOKE ALL ON ALL TABLES IN SCHEMA doodoc FROM PUBLIC;
COMMIT;
