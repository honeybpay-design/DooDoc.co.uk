# DOO-SEC-006 Suppliers and cloud services

| | |
|---|---|
| Version | 0.1 draft (2026-12-19) |
| Owner | **[DECIDE]** information security owner |
| Approved by / date | (not yet approved) |
| Next review | 12 months after approval |
| ISO 27001:2022 | 5.19 to 5.23 |

## 1. Rules

1. **Before using a supplier that can touch customer data**, the owner checks: what data, where it is held, what security evidence
   they publish (certificates, audit reports), what their data processing terms say, and how we leave. The result is written in
   the register.
2. **A data processing agreement is signed or accepted before real customer data flows.** Most large suppliers publish one to accept
   online; file a copy with the date.
3. **Prefer the UK or the EEA** for customer data. Any transfer outside needs a lawful transfer route, noted in the register, and a
   line in `privacy.md`.
4. **One owner per supplier** watches their security notices and renews or ends the contract.
5. **Review every supplier once a year**: newest certificate or report, incidents, price and terms changes, whether we still need
   them. Review sooner after a supplier incident.
6. **Exit plan.** For each supplier holding customer data, we know how to get the data out and where it would go.
7. **New tools are approved first.** Staff do not sign customer data up to a new service on their own.

## 2. Supplier register (to be completed and kept current)

| Supplier | What they do for us | Customer data they touch | Where | Agreement on file | Last review | Owner |
|---|---|---|---|---|---|---|
| Microsoft Azure (hosting, Front Door WAF, PostgreSQL, Blob, Key Vault, Container Apps, Monitor) | Runs the service | All of it | UK South (`infrastructure/azure/main.bicep`) | **[to file]** | | **[DECIDE]** |
| Microsoft Entra External ID | Customer sign-in | E-mail, password (held by Microsoft) | **[confirm tenant region]** | **[to file]** | | |
| Stripe | Payments, subscriptions | Name, e-mail, billing details, payment method (held by Stripe) | **[confirm]** | **[to file]** | | |
| E-mail sending provider | Billing notices | Recipient e-mail, message text | **[not named in the repository; confirm which]** | **[to file]** | | |
| GitHub | Source code, CI | Source code only. **No customer data** | **[confirm]** | **[to file]** | | |
| GOV.UK Atom feeds | Tax news | None (outbound, allow-listed) | UK | not needed | | |
| Azure AI (Document Intelligence, AI Foundry, AI Search) | Provisioned for a future document-reading feature | **None today: no application code calls them** (`infrastructure/azure/modules/ai.bicep`) | UK South | **Required before any customer document is sent** | | |

## 3. Cloud rules (ISO 27001 5.23)

- Use the platform's private networking; public network access stays off for the database, storage and Key Vault. The AI
  resources currently allow public network access (with key sign-in disabled): close or justify before use.
- Turn on the platform's own security recommendations and review them monthly. **[Unverified: Defender for Cloud status.]**
- Production is in UK South. Do not create customer-data resources in other regions without the owner's approval.
- Keep a current list of what runs where (the infrastructure code is that list) and do not leave test resources running.

## 4. Records

Supplier register; agreements and the date accepted; annual review notes; exit plans.
