-- Run only against a disposable database after applying 001_records.sql.
-- Requires a test administrator with CREATEROLE. All changes are rolled back.
BEGIN;
CREATE ROLE doodoc_rls_test NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA doodoc TO doodoc_rls_test;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA doodoc TO doodoc_rls_test;
SET LOCAL ROLE doodoc_rls_test;

-- No identity context must not reveal rows.
SELECT set_config('app.user_id', '', true);
DO $$ BEGIN
  IF (SELECT count(*) FROM doodoc.documents) <> 0 THEN
    RAISE EXCEPTION 'missing identity exposed documents';
  END IF;
END $$;

SELECT set_config('app.user_id', '00000000-0000-4000-8000-000000000001', true);
INSERT INTO doodoc.documents (id, owner_id, name, storage_key, original_filename, content_type, size_bytes)
VALUES ('10000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000001', 'A', 'a', 'a.pdf', 'application/pdf', 1);

SELECT set_config('app.user_id', '00000000-0000-4000-8000-000000000002', true);
INSERT INTO doodoc.documents (id, owner_id, name, storage_key, original_filename, content_type, size_bytes)
VALUES ('10000000-0000-4000-8000-000000000002', '00000000-0000-4000-8000-000000000002', 'B', 'b', 'b.pdf', 'application/pdf', 1);
DO $$ BEGIN
  IF (SELECT count(*) FROM doodoc.documents) <> 1 OR EXISTS (
    SELECT 1 FROM doodoc.documents WHERE id = '10000000-0000-4000-8000-000000000001'
  ) THEN RAISE EXCEPTION 'cross-user read was not isolated'; END IF;
  BEGIN
    INSERT INTO doodoc.documents (id, owner_id, name, storage_key, original_filename, content_type, size_bytes)
    VALUES ('10000000-0000-4000-8000-000000000003', '00000000-0000-4000-8000-000000000001', 'forged', 'c', 'c.pdf', 'application/pdf', 1);
    RAISE EXCEPTION 'cross-user insert was accepted';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
  BEGIN
    INSERT INTO doodoc.transactions (id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status)
    VALUES ('20000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', '10000000-0000-4000-8000-000000000001', 'expense', '2026-11-27', 'test', 10, 0, 'Other', 'confirmed');
    RAISE EXCEPTION 'cross-user document reference was accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;
END $$;
ROLLBACK;
