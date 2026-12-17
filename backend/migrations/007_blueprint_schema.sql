-- DooDoc.co.uk 2027 Production Master Blueprint Schema (Part F §20)
-- Preserves 001-006 migrations while adding all 16 product modules,
-- evidence provenance, versioned tax rules, ledger integrity, RLS & audit.

BEGIN;

-- 1. Extend members & documents with blueprint fields
ALTER TABLE doodoc.members
  ADD COLUMN IF NOT EXISTS role text NOT NULL DEFAULT 'customer'
    CHECK (role IN ('customer', 'accountant', 'tax_reviewer', 'security_officer', 'admin')),
  ADD COLUMN IF NOT EXISTS plan text NOT NULL DEFAULT 'free'
    CHECK (plan IN ('free', 'plus', 'pro', 'business', 'accountant')),
  ADD COLUMN IF NOT EXISTS jurisdiction text NOT NULL DEFAULT 'england_wales_ni'
    CHECK (jurisdiction IN ('england_wales_ni', 'scotland')),
  ADD COLUMN IF NOT EXISTS mfa_enabled boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS onboarding_completed boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS stripe_customer_id text;

ALTER TABLE doodoc.documents
  ADD COLUMN IF NOT EXISTS organisation_id uuid,
  ADD COLUMN IF NOT EXISTS file_hash text,
  ADD COLUMN IF NOT EXISTS doc_class text NOT NULL DEFAULT 'receipt'
    CHECK (doc_class IN (
      'receipt', 'sales_invoice', 'purchase_invoice', 'bank_statement',
      'p60', 'p45', 'payslip', 'p11d', 'cis_statement', 'dividend_voucher',
      'pension_statement', 'rental_statement', 'hmrc_statement', 'other'
    )),
  ADD COLUMN IF NOT EXISTS quarantine_status text NOT NULL DEFAULT 'clean'
    CHECK (quarantine_status IN ('quarantined', 'clean', 'blocked')),
  ADD COLUMN IF NOT EXISTS scan_status text NOT NULL DEFAULT 'passed'
    CHECK (scan_status IN ('pending', 'passed', 'failed')),
  ADD COLUMN IF NOT EXISTS review_status text NOT NULL DEFAULT 'pending'
    CHECK (review_status IN ('pending', 'confirmed', 'rejected')),
  ADD COLUMN IF NOT EXISTS page_count int NOT NULL DEFAULT 1 CHECK (page_count >= 1),
  ADD COLUMN IF NOT EXISTS source_origin text NOT NULL DEFAULT 'upload';

-- 2. Identity & Tenancy
CREATE TABLE IF NOT EXISTS doodoc.organisations (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
  entity_type text NOT NULL CHECK (entity_type IN ('sole_trader', 'landlord', 'limited_company', 'partnership', 'accountant_practice')),
  company_number text NOT NULL DEFAULT '',
  utr_masked text NOT NULL DEFAULT '',
  vat_number text NOT NULL DEFAULT '',
  vat_registered boolean NOT NULL DEFAULT false,
  accounting_period_start date,
  accounting_period_end date,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, id)
);

CREATE TABLE IF NOT EXISTS doodoc.memberships (
  id uuid PRIMARY KEY,
  organisation_id uuid NOT NULL REFERENCES doodoc.organisations (id) ON DELETE CASCADE,
  member_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  role text NOT NULL CHECK (role IN ('owner', 'member', 'accountant', 'viewer')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organisation_id, member_id)
);

CREATE TABLE IF NOT EXISTS doodoc.tax_profiles (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  tax_year text NOT NULL DEFAULT '2026-27',
  residence_status text NOT NULL DEFAULT 'uk_resident' CHECK (residence_status IN ('uk_resident', 'scottish_taxpayer', 'non_resident')),
  jurisdiction text NOT NULL DEFAULT 'england_wales_ni' CHECK (jurisdiction IN ('england_wales_ni', 'scotland')),
  employment_status text NOT NULL DEFAULT 'self_employed' CHECK (employment_status IN ('employed', 'self_employed', 'both', 'landlord', 'director', 'student')),
  has_employment boolean NOT NULL DEFAULT false,
  has_self_employment boolean NOT NULL DEFAULT true,
  has_property boolean NOT NULL DEFAULT false,
  has_dividends boolean NOT NULL DEFAULT false,
  has_savings_interest boolean NOT NULL DEFAULT false,
  has_pensions boolean NOT NULL DEFAULT false,
  has_overseas boolean NOT NULL DEFAULT false,
  student_loan_plan text NOT NULL DEFAULT 'none' CHECK (student_loan_plan IN ('none', 'plan_1', 'plan_2', 'plan_4', 'plan_5', 'postgraduate')),
  marriage_allowance_role text NOT NULL DEFAULT 'none' CHECK (marriage_allowance_role IN ('none', 'transferor', 'recipient')),
  gift_aid_annual_pence bigint NOT NULL DEFAULT 0 CHECK (gift_aid_annual_pence >= 0),
  pension_contributions_annual_pence bigint NOT NULL DEFAULT 0 CHECK (pension_contributions_annual_pence >= 0),
  accounting_basis text NOT NULL DEFAULT 'cash' CHECK (accounting_basis IN ('cash', 'accruals')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, tax_year)
);

CREATE TABLE IF NOT EXISTS doodoc.consent_records (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  purpose text NOT NULL CHECK (length(btrim(purpose)) BETWEEN 1 AND 120),
  lawful_basis text NOT NULL DEFAULT 'consent' CHECK (lawful_basis IN ('consent', 'contract', 'legal_obligation', 'legitimate_interest')),
  granted boolean NOT NULL,
  policy_version text NOT NULL DEFAULT '2027.1',
  granted_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz
);

CREATE TABLE IF NOT EXISTS doodoc.password_reset_codes (
  id uuid PRIMARY KEY,
  member_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  email text NOT NULL,
  code_hash text NOT NULL,
  attempts int NOT NULL DEFAULT 0,
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.data_rights_requests (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  request_type text NOT NULL CHECK (request_type IN ('export', 'correction', 'deletion')),
  status text NOT NULL DEFAULT 'submitted' CHECK (status IN ('submitted', 'processing', 'completed', 'rejected')),
  details text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz
);

-- 3. Financial Ledger & Accounts
CREATE TABLE IF NOT EXISTS doodoc.financial_accounts (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 150),
  account_type text NOT NULL CHECK (account_type IN ('personal_bank', 'business_bank', 'cash', 'savings', 'credit_card', 'loan')),
  currency text NOT NULL DEFAULT 'GBP' CHECK (currency = 'GBP'),
  opening_balance_pence bigint NOT NULL DEFAULT 0,
  current_balance_pence bigint NOT NULL DEFAULT 0,
  is_business boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.transaction_categories (
  id uuid PRIMARY KEY,
  owner_id uuid REFERENCES doodoc.members (id) ON DELETE CASCADE,
  code text NOT NULL,
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
  type text NOT NULL CHECK (type IN ('income', 'expense', 'transfer', 'tax_payment')),
  tax_deductible boolean NOT NULL DEFAULT true,
  hmrc_box text NOT NULL DEFAULT '',
  is_system boolean NOT NULL DEFAULT false
);

ALTER TABLE doodoc.transactions
  ADD COLUMN IF NOT EXISTS organisation_id uuid,
  ADD COLUMN IF NOT EXISTS account_id uuid,
  ADD COLUMN IF NOT EXISTS entry_kind text NOT NULL DEFAULT 'trading'
    CHECK (entry_kind IN ('trading', 'employment', 'property', 'dividend', 'interest', 'transfer', 'loan', 'savings_transfer', 'tax_payment', 'personal')),
  ADD COLUMN IF NOT EXISTS source_id text,
  ADD COLUMN IF NOT EXISTS idempotency_key text,
  ADD COLUMN IF NOT EXISTS is_recurring boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS recurrence_rule text NOT NULL DEFAULT '';

CREATE UNIQUE INDEX IF NOT EXISTS transactions_owner_source_unique
  ON doodoc.transactions (owner_id, source_id) WHERE source_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS doodoc.ledger_entries (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  transaction_id uuid REFERENCES doodoc.transactions (id) ON DELETE SET NULL,
  account_id uuid REFERENCES doodoc.financial_accounts (id) ON DELETE SET NULL,
  entry_date date NOT NULL,
  direction text NOT NULL CHECK (direction IN ('debit', 'credit')),
  amount_pence bigint NOT NULL CHECK (amount_pence > 0),
  currency text NOT NULL DEFAULT 'GBP' CHECK (currency = 'GBP'),
  entry_kind text NOT NULL,
  is_correction boolean NOT NULL DEFAULT false,
  corrects_entry_id uuid,
  notes text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.debts_and_assets (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  kind text NOT NULL CHECK (kind IN ('asset', 'debt')),
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 150),
  category text NOT NULL DEFAULT 'General',
  balance_pence bigint NOT NULL DEFAULT 0 CHECK (balance_pence >= 0),
  interest_rate numeric(5, 2) NOT NULL DEFAULT 0,
  monthly_repayment_pence bigint NOT NULL DEFAULT 0 CHECK (monthly_repayment_pence >= 0),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 4. Documents & Evidence Integrity
CREATE TABLE IF NOT EXISTS doodoc.extracted_fields (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  document_id uuid NOT NULL REFERENCES doodoc.documents (id) ON DELETE CASCADE,
  field_name text NOT NULL CHECK (length(btrim(field_name)) BETWEEN 1 AND 100),
  page_number int NOT NULL DEFAULT 1 CHECK (page_number >= 1),
  bbox jsonb NOT NULL DEFAULT '{}'::jsonb,
  original_value text NOT NULL DEFAULT '',
  normalised_value text NOT NULL DEFAULT '',
  confidence numeric(5, 4) NOT NULL DEFAULT 0 CHECK (confidence >= 0 AND confidence <= 1),
  extraction_method text NOT NULL DEFAULT 'ocr_tesseract',
  extraction_version text NOT NULL DEFAULT '2027.1',
  review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'confirmed', 'rejected')),
  reviewed_by uuid,
  reviewed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.evidence_links (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  document_id uuid NOT NULL REFERENCES doodoc.documents (id) ON DELETE CASCADE,
  entity_type text NOT NULL CHECK (entity_type IN ('transaction', 'tax_calculation', 'tax_return', 'tax_refund', 'tax_relief')),
  entity_id uuid NOT NULL,
  page_number int NOT NULL DEFAULT 1,
  source_file_hash text NOT NULL DEFAULT '',
  notes text NOT NULL DEFAULT '',
  created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.verification_reviews (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  document_id uuid NOT NULL REFERENCES doodoc.documents (id) ON DELETE CASCADE,
  reviewer_id uuid NOT NULL,
  decision text NOT NULL CHECK (decision IN ('approved', 'rejected', 'needs_clarification')),
  discrepancies jsonb NOT NULL DEFAULT '[]'::jsonb,
  notes text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 5. Rules & Deterministic Calculations
CREATE TABLE IF NOT EXISTS doodoc.tax_years (
  id text PRIMARY KEY,
  label text NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  mtd_threshold_gbp numeric(14, 2) NOT NULL DEFAULT 50000.00,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('upcoming', 'active', 'closed'))
);

CREATE TABLE IF NOT EXISTS doodoc.tax_rules (
  id text PRIMARY KEY,
  engine_family text NOT NULL CHECK (engine_family IN ('personal_tax', 'trading_property', 'company_assets', 'reliefs_payments')),
  jurisdiction text NOT NULL CHECK (jurisdiction IN ('uk', 'england_wales_ni', 'scotland')),
  title text NOT NULL,
  description text NOT NULL DEFAULT '',
  source_name text NOT NULL DEFAULT 'GOV.UK / HMRC',
  source_url text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.tax_rule_versions (
  id uuid PRIMARY KEY,
  rule_id text NOT NULL REFERENCES doodoc.tax_rules (id) ON DELETE CASCADE,
  tax_year_id text NOT NULL REFERENCES doodoc.tax_years (id) ON DELETE CASCADE,
  version_tag text NOT NULL,
  effective_from date NOT NULL,
  effective_to date NOT NULL,
  payload jsonb NOT NULL,
  review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'approved', 'active', 'superseded', 'rolled_back')),
  proposed_by text NOT NULL DEFAULT 'system',
  approved_by uuid,
  approved_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (rule_id, tax_year_id, version_tag)
);

CREATE TABLE IF NOT EXISTS doodoc.tax_calculations (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  tax_year_id text NOT NULL,
  jurisdiction text NOT NULL,
  engine_family text NOT NULL,
  rule_version_tag text NOT NULL,
  input_snapshot jsonb NOT NULL,
  intermediate_results jsonb NOT NULL,
  assumptions jsonb NOT NULL DEFAULT '[]'::jsonb,
  exclusions jsonb NOT NULL DEFAULT '[]'::jsonb,
  total_tax_pence bigint NOT NULL DEFAULT 0,
  verification_status text NOT NULL DEFAULT 'provisional' CHECK (verification_status IN ('provisional', 'verified', 'stale')),
  invalidated_reason text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.tax_reliefs (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  tax_year_id text NOT NULL,
  relief_code text NOT NULL,
  title text NOT NULL,
  eligible boolean NOT NULL DEFAULT false,
  estimated_saving_pence bigint NOT NULL DEFAULT 0,
  evidence_required jsonb NOT NULL DEFAULT '[]'::jsonb,
  status text NOT NULL DEFAULT 'screened' CHECK (status IN ('screened', 'claimed', 'not_applicable')),
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 6. Planning & Incentives
CREATE TABLE IF NOT EXISTS doodoc.tax_scenarios (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  tax_year_id text NOT NULL,
  scenario_type text NOT NULL,
  title text NOT NULL,
  inputs jsonb NOT NULL,
  do_nothing_result jsonb NOT NULL,
  alternative_result jsonb NOT NULL,
  tax_reduction_pence bigint NOT NULL DEFAULT 0,
  net_cost_pence bigint NOT NULL DEFAULT 0,
  assumptions jsonb NOT NULL DEFAULT '[]'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.government_schemes (
  id text PRIMARY KEY,
  title text NOT NULL,
  category text NOT NULL,
  summary text NOT NULL,
  eligibility_rules jsonb NOT NULL DEFAULT '{}'::jsonb,
  max_benefit_text text NOT NULL DEFAULT '',
  official_source_url text NOT NULL,
  expires_on date,
  active boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS doodoc.financial_forecasts (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  horizon_months int NOT NULL DEFAULT 6 CHECK (horizon_months BETWEEN 1 AND 36),
  opening_balance_pence bigint NOT NULL DEFAULT 0,
  monthly_series jsonb NOT NULL DEFAULT '[]'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 7. Filing, MTD & Refunds
CREATE TABLE IF NOT EXISTS doodoc.tax_returns (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  tax_year_id text NOT NULL,
  form_type text NOT NULL CHECK (form_type IN ('SA100', 'SA102', 'SA103', 'SA105', 'SA106', 'SA108', 'SA800', 'CT600', 'VAT', 'MTD_IT')),
  version_number int NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'validated', 'declared', 'locked', 'exported', 'submitted', 'amended')),
  payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  validation_report jsonb NOT NULL DEFAULT '{}'::jsonb,
  declared_by uuid,
  declared_at timestamptz,
  declaration_text text NOT NULL DEFAULT '',
  locked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.tax_submissions (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  tax_return_id uuid NOT NULL REFERENCES doodoc.tax_returns (id) ON DELETE CASCADE,
  channel text NOT NULL CHECK (channel IN ('export_only', 'hmrc_mtd_sandbox', 'hmrc_mtd_prod', 'hmrc_vat', 'hmrc_ct')),
  idempotency_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('queued', 'accepted', 'rejected', 'dry_run')),
  receipt_ref text NOT NULL DEFAULT '',
  hmrc_correlation_id text NOT NULL DEFAULT '',
  response_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  submitted_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS doodoc.tax_refunds (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  tax_year_id text NOT NULL,
  route_code text NOT NULL,
  title text NOT NULL,
  estimated_liability_pence bigint NOT NULL DEFAULT 0,
  payments_made_pence bigint NOT NULL DEFAULT 0,
  potential_overpayment_pence bigint NOT NULL DEFAULT 0,
  evidence_needed jsonb NOT NULL DEFAULT '[]'::jsonb,
  claim_route text NOT NULL,
  deadline_date date,
  status text NOT NULL DEFAULT 'identified' CHECK (status IN ('identified', 'evidence_gathering', 'ready_to_claim', 'claimed')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.mtd_obligations (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  tax_year_id text NOT NULL,
  period_key text NOT NULL,
  period_start date NOT NULL,
  period_end date NOT NULL,
  due_date date NOT NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'fulfilled', 'overdue')),
  gross_qualifying_income_pence bigint NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, tax_year_id, period_key)
);

-- 8. Money & Savings
CREATE TABLE IF NOT EXISTS doodoc.budgets (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  organisation_id uuid,
  category text NOT NULL,
  period text NOT NULL DEFAULT 'monthly' CHECK (period IN ('monthly', 'quarterly', 'annual')),
  limit_pence bigint NOT NULL CHECK (limit_pence > 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, category, period)
);

CREATE TABLE IF NOT EXISTS doodoc.savings_goals (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 150),
  goal_type text NOT NULL DEFAULT 'custom' CHECK (goal_type IN ('emergency_fund', 'tax_reserve', 'house_deposit', 'custom')),
  target_pence bigint NOT NULL CHECK (target_pence > 0),
  current_pence bigint NOT NULL DEFAULT 0 CHECK (current_pence >= 0),
  monthly_allocation_pence bigint NOT NULL DEFAULT 0 CHECK (monthly_allocation_pence >= 0),
  target_date date,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 9. Knowledge & Academy
CREATE TABLE IF NOT EXISTS doodoc.knowledge_sources (
  id text PRIMARY KEY,
  source_name text NOT NULL,
  category text NOT NULL,
  url text NOT NULL,
  trust_tier text NOT NULL DEFAULT 'official',
  active boolean NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS doodoc.knowledge_versions (
  id uuid PRIMARY KEY,
  source_id text NOT NULL REFERENCES doodoc.knowledge_sources (id) ON DELETE CASCADE,
  title text NOT NULL,
  content text NOT NULL,
  content_hash text NOT NULL,
  published_date date,
  effective_from date,
  review_status text NOT NULL DEFAULT 'approved' CHECK (review_status IN ('pending', 'approved', 'superseded')),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.academy_lessons (
  id text PRIMARY KEY,
  slug text NOT NULL UNIQUE,
  title text NOT NULL,
  category text NOT NULL,
  summary text NOT NULL,
  body_markdown text NOT NULL,
  worked_example jsonb NOT NULL DEFAULT '{}'::jsonb,
  quiz jsonb NOT NULL DEFAULT '[]'::jsonb,
  official_sources jsonb NOT NULL DEFAULT '[]'::jsonb,
  review_date date NOT NULL,
  sort_order int NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS doodoc.learning_progress (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  lesson_id text NOT NULL REFERENCES doodoc.academy_lessons (id) ON DELETE CASCADE,
  completed boolean NOT NULL DEFAULT false,
  quiz_score int NOT NULL DEFAULT 0 CHECK (quiz_score BETWEEN 0 AND 100),
  completed_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, lesson_id)
);

-- 10. Operations, Billing, Audit & Feature Flags
CREATE TABLE IF NOT EXISTS doodoc.subscriptions (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  plan_code text NOT NULL DEFAULT 'free' CHECK (plan_code IN ('free', 'plus', 'pro', 'business', 'accountant')),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'trialing', 'past_due', 'canceled', 'incomplete')),
  stripe_customer_id text,
  stripe_subscription_id text UNIQUE,
  current_period_end timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id)
);

CREATE TABLE IF NOT EXISTS doodoc.notifications (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL REFERENCES doodoc.members (id) ON DELETE CASCADE,
  kind text NOT NULL DEFAULT 'info',
  title text NOT NULL,
  body text NOT NULL,
  action_url text NOT NULL DEFAULT '',
  read_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.audit_events (
  id uuid PRIMARY KEY,
  owner_id uuid,
  actor_id text NOT NULL,
  actor_role text NOT NULL DEFAULT 'customer',
  action text NOT NULL,
  resource_type text NOT NULL,
  resource_id text NOT NULL DEFAULT '',
  trace_id text NOT NULL DEFAULT '',
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.regulatory_changes (
  id uuid PRIMARY KEY,
  source_id text NOT NULL REFERENCES doodoc.knowledge_sources (id) ON DELETE CASCADE,
  source_url text NOT NULL,
  content_hash text NOT NULL,
  summary text NOT NULL,
  legal_status text NOT NULL DEFAULT 'proposal' CHECK (legal_status IN ('proposal', 'enacted', 'commenced', 'expired')),
  affected_cohorts jsonb NOT NULL DEFAULT '[]'::jsonb,
  review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'approved', 'dismissed')),
  detected_at timestamptz NOT NULL DEFAULT now(),
  reviewed_by uuid,
  reviewed_at timestamptz
);

CREATE TABLE IF NOT EXISTS doodoc.ai_runs (
  id uuid PRIMARY KEY,
  owner_id uuid,
  agent_role text NOT NULL,
  trace_id text NOT NULL,
  model_name text NOT NULL DEFAULT 'deterministic-fallback',
  input_tokens int NOT NULL DEFAULT 0,
  output_tokens int NOT NULL DEFAULT 0,
  latency_ms int NOT NULL DEFAULT 0,
  estimated_cost_gbp numeric(10, 6) NOT NULL DEFAULT 0,
  quality_passed boolean NOT NULL DEFAULT true,
  escalation_flag boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.feature_flags (
  key text PRIMARY KEY,
  enabled boolean NOT NULL DEFAULT false,
  description text NOT NULL DEFAULT '',
  updated_by text NOT NULL DEFAULT 'system',
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS doodoc.idempotency_keys (
  owner_id uuid NOT NULL,
  idempotency_key text NOT NULL,
  endpoint text NOT NULL,
  response_status int NOT NULL,
  response_body jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (owner_id, idempotency_key, endpoint)
);

-- Tamper-resistance trigger for audit_events (append-only)
CREATE OR REPLACE FUNCTION doodoc.prevent_audit_mutation()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, doodoc
AS $$
BEGIN
  RAISE EXCEPTION 'audit_events is append-only';
END;
$$;

DROP TRIGGER IF EXISTS audit_events_immutable ON doodoc.audit_events;
CREATE TRIGGER audit_events_immutable
BEFORE UPDATE OR DELETE ON doodoc.audit_events
FOR EACH ROW EXECUTE FUNCTION doodoc.prevent_audit_mutation();

-- Row-Level Security on all tenant-scoped tables
DO $$
DECLARE
  tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'organisations', 'tax_profiles', 'consent_records', 'data_rights_requests',
    'financial_accounts', 'ledger_entries', 'debts_and_assets',
    'extracted_fields', 'evidence_links', 'verification_reviews',
    'tax_calculations', 'tax_reliefs', 'tax_scenarios', 'financial_forecasts',
    'tax_returns', 'tax_submissions', 'tax_refunds', 'mtd_obligations',
    'budgets', 'savings_goals', 'learning_progress', 'subscriptions',
    'notifications', 'idempotency_keys'
  ]
  LOOP
    EXECUTE format('ALTER TABLE doodoc.%I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('ALTER TABLE doodoc.%I FORCE ROW LEVEL SECURITY', tbl);
    IF NOT EXISTS (
      SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = tbl AND policyname = tbl || '_owner'
    ) THEN
      EXECUTE format(
        'CREATE POLICY %I ON doodoc.%I USING (owner_id = NULLIF(current_setting(''app.user_id'', true), '''')::uuid) WITH CHECK (owner_id = NULLIF(current_setting(''app.user_id'', true), '''')::uuid)',
        tbl || '_owner', tbl
      );
    END IF;
  END LOOP;
END $$;

ALTER TABLE doodoc.memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE doodoc.memberships FORCE ROW LEVEL SECURITY;
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = 'memberships' AND policyname = 'memberships_self') THEN
    CREATE POLICY memberships_self ON doodoc.memberships
      USING (member_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
      WITH CHECK (member_id = NULLIF(current_setting('app.user_id', true), '')::uuid);
  END IF;
END $$;

REVOKE ALL ON ALL TABLES IN SCHEMA doodoc FROM PUBLIC;

COMMIT;
