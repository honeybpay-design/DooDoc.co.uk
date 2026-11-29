BEGIN;

ALTER TABLE doodoc.documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.documents FORCE ROW LEVEL SECURITY;
ALTER TABLE doodoc.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.transactions FORCE ROW LEVEL SECURITY;
ALTER TABLE doodoc.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.invoices FORCE ROW LEVEL SECURITY;
ALTER TABLE doodoc.members ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.members FORCE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = 'documents' AND policyname = 'documents_owner') THEN
        CREATE POLICY documents_owner ON doodoc.documents
            USING (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
            WITH CHECK (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = 'transactions' AND policyname = 'transactions_owner') THEN
        CREATE POLICY transactions_owner ON doodoc.transactions
            USING (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
            WITH CHECK (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = 'invoices' AND policyname = 'invoices_owner') THEN
        CREATE POLICY invoices_owner ON doodoc.invoices
            USING (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
            WITH CHECK (owner_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = 'members' AND policyname = 'members_self') THEN
        CREATE POLICY members_self ON doodoc.members
            USING ((NULLIF(current_setting('app.user_id', true), '') IS NOT NULL AND id = NULLIF(current_setting('app.user_id', true), '')::uuid) OR (NULLIF(current_setting('app.user_id', true), '') IS NULL AND external_subject = NULLIF(current_setting('app.external_subject', true), '')))
            WITH CHECK (id = NULLIF(current_setting('app.user_id', true), '')::uuid);
    END IF;
END $$;

REVOKE ALL ON ALL TABLES IN SCHEMA doodoc FROM PUBLIC;

COMMIT;
