# DOO-SEC-007 Backup, recovery and continuity

| | |
|---|---|
| Version | 0.1 draft (2026-12-19) |
| Owner | **[DECIDE]** engineering lead |
| Approved by / date | (not yet approved) |
| Next review | 12 months after approval |
| ISO 27001:2022 | 5.29, 5.30, 8.13, 8.14 |

## 1. What is backed up today

| What | How | Kept | Source |
|---|---|---|---|
| PostgreSQL (all customer data) | Managed automatic backups | 14 days prod; 7 days dev and stg; not geo-redundant | `infrastructure/azure/modules/data.bicep`, `environments/*.bicepparam` |
| Blob storage (documents, when used) | Soft delete for blobs and containers, zone-redundant in stg and prod | 14 days | `modules/core.bicep` |
| Secrets | Key Vault soft delete 90 days; purge protection in prod | 90 days | `modules/core.bicep` |
| Infrastructure | In git, rebuildable from Bicep | n/a | `infrastructure/azure/` |
| Application | Tagged images in the container registry | n/a | `infrastructure/scripts/deploy_api.sh` |

## 2. Recovery targets

| Target | Meaning | Proposed |
|---|---|---|
| **RPO** | The most data we can lose | **[DECIDE]** proposed 24 hours until a restore drill proves better |
| **RTO** | The longest the service can be down | **[DECIDE]** proposed 8 hours |

These are the business's choices, not the engineer's. Set them, then prove the system meets them.

## 3. Rules

1. **A backup you have not restored is a hope.** Run a restore drill at least twice a year and once before any certification audit:
   restore the database to a new server, start the app against it, check a test workspace, record the times.
2. **Restore into a new place**, never over production.
3. **Test data only** in the drill unless the owner approves otherwise. If production data is restored for a drill, the restored copy
   is deleted afterwards and the deletion recorded.
4. **Backups hold deleted customer data until they expire.** This is stated in `privacy.md` (within 14 days). Never restore a backup
   without first replaying account deletions made since (keep the deletion request log, DOO-SEC-004 section 4).
5. **Know the order of recovery:** identity and secrets, database, app, edge, alerts.

## 4. Continuity

| Situation | First actions |
|---|---|
| Release breaks the app | Roll back to the previous image tag (DOO-SEC-003 section 6) |
| Database damaged or deleted | Point-in-time restore to a new server, cut the app over |
| Azure region problem | Wait for Microsoft or rebuild in another region from code and the latest backup. **Not rehearsed; geo-redundancy is off. [DECIDE whether to accept this risk]** |
| Stripe or identity provider down | The free tools keep working; members cannot sign in or buy. Tell customers on the status message |
| Key or secret leaked | DOO-SEC-005, rotate in Key Vault, redeploy |
| Key person unavailable | Runbooks and break-glass account (DOO-SEC-002 section 3) let someone else act |

**Gap:** no runbooks written for deploy, rollback, restore and secret rotation. Write them as short numbered steps.

## 5. Monitoring

Availability, 5xx, latency and restart alerts go to the owner's address (`infrastructure/azure/alerts.bicep`). Check the alert e-mail
reaches a person who is awake, and that a second person also receives it.

## 6. Records

Restore drill notes (date, who, steps, times, result, fixes); runbooks; recovery target approval; alert test results.
