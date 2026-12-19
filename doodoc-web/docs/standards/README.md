# Honey-B2024 Ltd: internal standards (DooDoc)

**Status: DRAFT. Nothing here is in force until the director approves it and writes the date on it.** An unapproved standard is
only a suggestion, and an auditor will treat it that way.

These are the rules our own team works by. They are short on purpose: a rule nobody can remember is a rule nobody follows. Each one
says what we **must** do, what we do today (and which file proves it), what is still missing, and what record we keep. The
ISO/IEC 27001:2022 control numbers are noted so that a later certification audit finds the evidence already there. See
`docs/compliance/AUDIT_READINESS.md` for the full control map.

## The set

| ID | Standard | Covers |
|---|---|---|
| DOO-SEC-001 | [Information security policy](DOO-SEC-001-information-security-policy.md) | Purpose, roles, objectives, how rules are kept |
| DOO-SEC-002 | [Access control](DOO-SEC-002-access-control.md) | Accounts, MFA, least privilege, joiners and leavers, secrets |
| DOO-SEC-003 | [Secure development and change](DOO-SEC-003-secure-development-and-change.md) | Code review, tests, scanning, releases, AI-assisted code |
| DOO-SEC-004 | [Data handling, retention and customer rights](DOO-SEC-004-data-handling-and-privacy.md) | Classes of data, retention, deletion, requests |
| DOO-SEC-005 | [Incident management](DOO-SEC-005-incident-management.md) | What counts, who does what, the 72-hour rule |
| DOO-SEC-006 | [Suppliers and cloud services](DOO-SEC-006-suppliers-and-cloud.md) | Choosing, contracting and reviewing suppliers |
| DOO-SEC-007 | [Backup, recovery and continuity](DOO-SEC-007-backup-and-continuity.md) | Backups, restore drills, recovery targets |
| DOO-SEC-008 | [Devices and acceptable use](DOO-SEC-008-devices-and-acceptable-use.md) | Laptops, phones, remote work, phishing |

## How standards are kept

1. **One owner each.** The owner answers for it and reviews it.
2. **Version and date.** Every file starts with a control block. A change is a new version with a line saying what changed.
3. **Review at least once a year**, and after any serious incident or major change to the service.
4. **Exceptions** are allowed only in writing: what, why, who approved, and an end date no more than 90 days away. They go in
   `docs/standards/records/exceptions.md` (create it when the first one is needed).
5. **Records are the point.** A standard with no record of it being followed counts as not followed. Each standard lists the
   records to keep. Keep them in `docs/standards/records/` or a named system, with dates.
6. **Where code and standard disagree, fix the code or fix the standard.** Never leave both.

## Decisions only the director can make

These are left blank on purpose. Each file marks them **[DECIDE]**.

- Who is the **information security owner** (the person who runs these standards day to day)?
- Is there more than one person with production access? The development and access standards change if there is only one
  (compensating controls are written in for that case).
- **Recovery targets** (DOO-SEC-007): how much data loss and how much downtime can the business accept?
- **Patch deadlines** (DOO-SEC-003): the numbers proposed are common practice, not a requirement.
- **Which supplier sends the service emails**, and where it stores them (DOO-SEC-006).
- Whether to hold a cyber insurance policy, and whether its terms add requirements.

## First 30 days after approval

| By | Do | Record |
|---|---|---|
| Day 3 | Name the owner. Everyone with access reads the standards and confirms. | Signed acknowledgement list |
| Day 7 | Switch on MFA for every account in DOO-SEC-002 section 2. | List of accounts and MFA status |
| Day 14 | Pull requests, CI checks and branch protection in DOO-SEC-003. | Screenshot or export of the GitHub rules |
| Day 21 | Supplier register and agreements (DOO-SEC-006). | The register, with agreement links |
| Day 30 | First access review and first restore drill. | Review sheet; drill notes with times |
