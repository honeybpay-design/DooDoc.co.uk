-- Run only against a disposable database after applying all migrations in order:
﻿-- 001_records.sql, 002_identity.sql, and 003_identity_integrity.sql.
-- Requires a test administrator with CREATEROLE. All changes are rolled back.
BEGIN;
-- Requires 001_records.sql, 002_identity.sql, and 003_identity_integrity.sql.
CREATE ROLE doodoc_rls_test NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA doodoc TO doodoc_rls_test;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA doodoc TO doodoc_rls_test;
SET LOCAL ROLE doodoc_rls_test;

-- The API may look up a validated external subject, but cannot write a
-- member unless the internal identity context matches the new row.
SELECT set_config('app.user_id', '00000000-0000-4000-8000-000000000001', true);
INSERT INTO doodoc.members (id, external_subject, email, display_name)
VALUES (
  '00000000-0000-4000-8000-000000000001',
  'subject-a',
  'a@example.test',
  'A'
);
SELECT set_config('app.user_id', '', true);
SELECT set_config('app.external_subject', 'subject-a', true);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM doodoc.members WHERE external_subject = 'subject-a') THEN
    RAISE EXCEPTION 'validated subject lookup was blocked';
  END IF;
END $$;

SELECT set_config('app.user_id', '00000000-0000-4000-8000-000000000002', true);
INSERT INTO doodoc.members (id, external_subject, email, display_name)
VALUES (
  '00000000-0000-4000-8000-000000000002',
  'subject-b',
  'b@example.test',
  'B'
);

-- An inconsistent context must not widen the visible member set. When the
-- internal identity exists, the external-subject fallback is not considered.
SELECT set_config('app.user_id', '00000000-0000-4000-8000-000000000001', true);
SELECT set_config('app.external_subject', 'subject-b', true);
DO $$ BEGIN
  IF (SELECT count(*) FROM doodoc.members) <> 1
     OR EXISTS (SELECT 1 FROM doodoc.members WHERE external_subject = 'subject-b') THEN
    RAISE EXCEPTION 'inconsistent identity context widened member visibility';
  END IF;
END $$;

-- The external identity binding must not be mutable by a member update.
BEGIN
  UPDATE doodoc.members
  SET external_subject = 'subject-forged'
  WHERE id = '00000000-0000-4000-8000-000000000001';
  RAISE EXCEPTION 'external subject was mutable';
EXCEPTION WHEN raise_exception THEN
  IF SQLERRM <> 'external_subject is immutable' THEN
    RAISE;
  END IF;
END;

-- No identity context must not reveal rows.
SELECT set_config('app.user_id', '', true);
SELECT set_config('app.external_subject', '', true);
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
