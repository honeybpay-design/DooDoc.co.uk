# Legal documents

The live texts are in **`frontend/src/legal/`** (`terms.md`, `privacy.md`, `refunds.md`, `complaints.md`). They are rendered
on the site (`#/terms`, `#/privacy`, `#/refunds`, `#/complaints`), so there is one source of truth. Company details and prices
are filled in from `frontend/src/company.ts` and `frontend/src/plans.ts`; a test fails if a placeholder is left or a price drifts.

- **`LEGAL_REVIEW_BRIEF.md`** is what to give a solicitor: the rules we built to, how each is met, the decisions made on your
  behalf, and the questions only a lawyer can answer.
- **Status: not yet reviewed by a solicitor.** While `LEGAL_REVIEWED` in `frontend/src/plans.ts` is `false`, each legal page
  shows an "awaiting final legal review" banner. Set it to `true` only after sign-off, and bump `LEGAL_VERSION` (in `plans.ts`
  and `backend/app/billing/notices.py`, a test keeps them equal) whenever a text changes, because the version is recorded
  with every purchase.
- The earlier drafts (`TERMS.md`, `PRIVACY.md`, `REFUNDS.md`) were replaced by these.
