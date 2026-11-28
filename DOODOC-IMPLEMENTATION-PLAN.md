# DooDoc rebuild implementation plan

Date: 27 November 2026

## Goal and status

Build a new DooDoc system for Azure UK South, retaining the existing user-facing workflows. This is a proposed architecture, not a deployed or verified system. The selected subscription is Subscription-bee-office (84e45a75-b64b-47d7-9357-b9e97842f1a1); the monthly budget ceiling is GBP 1,000. An itemized cost estimate remains outstanding.

### Verification update — 27 November 2026

- The standalone React/Vite frontend now has pinned dependencies and a portable Vite configuration. `npm run build` passes in `app/`.
- The FastAPI backend compiles successfully and now exposes an explicit, environment-controlled CORS policy for a separate frontend origin.
- A DooDoc-specific Microsoft Foundry hosted agent is deployed and smoke-tested separately. It is not yet connected to the DooDoc document and bookkeeping API.
- The frontend still uses PocketBase contracts for authentication and records; PostgreSQL API integration remains the next application integration milestone.

## Proposed architecture

- Portable React frontend and separately deployed backend/API. Preserve current workflows while replacing platform-specific build and hosting dependencies, including icon: virtual imports.
- Azure Container Apps for the application/API, with managed identity where supported; private Azure Database for PostgreSQL Flexible Server for application records; private Blob Storage for documents; Key Vault for secrets; monitoring and alerts. Assess availability and costs in UK South and subscription before selecting SKUs.
- Use a supported identity service for customer authentication, with verified password reset, session controls and email delivery. Confirm tenant location, data residency and pricing before selection.
- Store documents privately, authenticate every access and enforce ownership server-side. Encrypt data in transit and at rest; establish tested backup and recovery processes.
- Evaluate networking, high availability, audit logs and operational costs before provisioning. Do not put a PocketBase SQLite database on a network storage mount.

## Implementation sequence

1. Establish a reproducible local build and replace platform-specific paths without changing existing assets or features unnecessarily.
2. Define backend contracts and PostgreSQL schema for users, documents, transactions, invoices and enquiries; enforce tenant isolation and validation server-side.
3. Implement secure identity and document storage, then connect existing screens to the API. Replace the old reset hook; it currently uses Math.random for a six-digit security code.
4. Test sign-up, sign-in, reset, document upload and download, cross-user access denial, transactions, invoices, exports, error handling, backup and restore.
5. Prepare an itemized UK South infrastructure plan and cost estimate, validate subscription access and quota, then obtain the required deployment approval before creating Azure resources.

## Evidence and open decisions

- Current frontend calls PocketBase directly for all main data workflows; there are no collection migrations or database files in the checkout.
- No running backend, production data, verified build, live Azure resources or service pricing has been established.
- New build requested; whether there is historical data to migrate still requires confirmation. Microsoft.App was NotRegistered when checked. Provider registration and resource creation remain pending; quota, region availability, pricing and billing permissions have not been verified.
- Do not claim compliance or production readiness until security, operational and end-to-end checks pass.

References: https://learn.microsoft.com/en-us/azure/well-architected/service-guides/azure-container-apps and https://learn.microsoft.com/en-us/azure/app-service/configure-connect-to-azure-storage


## Indicative UK South retail pricing — 27 November 2026

Source: Azure Retail Prices API, GBP, consumption rates; 730 hours/month. These are component estimates, not a complete bill or a confirmed subscription quote. GBP rates are indicative; taxes, discounts, policy and negotiated pricing are not verified.

- Container Apps dedicated workload environment management: GBP 0.0752/hour; dedicated vCPU: GBP 0.0608/vCPU-hour; dedicated memory: GBP 0.005/GiB-hour. Illustrative environment plus 2 vCPU and 4 GiB continuously: approximately GBP 158.26/month. This is capacity, not proof the intended replicas or availability-zone configuration fit.
- PostgreSQL Flexible Server General Purpose Ddsv5, 4 vCore: GBP 0.3098/hour. Illustrative 730-hour single server compute: GBP 226.15/month. An indicative two-server high-availability compute allowance would be GBP 452.31/month; actual SKU and standby pricing must be validated.
- PostgreSQL Flex Server Storage meter: GBP 0.10 per GB/month; backup LRS meter: GBP 0.0752 per GB/month. Actual disk and included backup configuration need confirmation.
- The two illustrative compute allowances total roughly GBP 610.57/month. This excludes database disks, backup, storage transactions, network, identity, email, logs, monitoring, registry, support and tax. It is not a complete forecast and does not prove that the GBP 1,000 ceiling will be met.
- The Retail API was queried after an elevated read-only network request. Pricing is not a deployment, quota or billing confirmation.

## Portable frontend build progress — 27 November 2026

- `tools/portable-build/prepare.mjs` prepares an isolated copy, including static OCR assets and compatibility for `icon:` imports; it does not change the platform-owned app.
- In `doodoc-build-teL9io`, `npm install --no-audit --no-fund` exited 0 and `npm run build` exited 0 (Vite 8.4.0). Brand and OCR files exist in the output.
- The install lockfile was saved under `tools/portable-build/`; a subsequent preparation copied the same lockfile by SHA-256. The later copy has not been installed or built.
- Browser behaviour, PocketBase API, tenant security, and Azure integration are not verified. This is not a deployable production system yet.

## OCR and AI document processing — 27 November 2026

- The existing browser implementation uses Tesseract English data. It uses PDF text extraction where available, but for a scanned PDF it renders only the first page. OCR quality and full workflows have not been verified in this session.
- Proposed Azure Document Intelligence integration: server-side processing of user-authorized files using receipt, invoice or layout models as appropriate; retain page-level provenance and confidence, and require the user to review extracted values before committing financial records. The backend must enforce document ownership, file limits, per-user usage caps and idempotent job handling. No service is connected yet.
- An Azure Retail Prices API query for UK South returned S0 pre-built pages at GBP 7.5185 per 1,000 pages. For illustration, 10,000 billable pre-built pages would be about GBP 75.19, excluding other model features, storage, compute, tax and contract differences. Service availability, exact model/region and effective pricing still require validation. Counts are pages, not uploaded files.
- The requested AI feature beyond OCR requires clarification of whether it means document analysis, procurement, or both. Identity, search, model deployment and data residency must be confirmed before selecting additional services.

References: https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/invoice?view=doc-intel-4.0.0 and https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices
