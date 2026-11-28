# DooDoc Azure readiness — 27 November 2026

Target: new Azure resources in UK South (London). Subscription selection is pending. No Azure resources were created or changed in this assessment.

## Findings

### Verification update — 27 November 2026

- `app/` now installs from a pinned lockfile and `npm run build` passes with a portable Vite configuration.
- The new FastAPI backend compiles and has an explicit `CORS_ALLOWED_ORIGINS` configuration.
- The DooDoc Foundry agent has been deployed and smoke-tested, but this does not constitute deployment of the frontend, backend, database, or document storage system.

- app contains a React/Vite frontend and PocketBase hooks. The PocketBase client uses the current origin.
- No PocketBase executable, collection migrations, database, or deployable backend configuration was found. Collection access rules and existing data cannot be verified from this checkout.
- The frontend depends on platform-provided packages, an absolute platform Vite configuration, /static/ assets and /.sfs/ fonts, which need a portable hosting solution.
- Local npm.cmd run build:prod failed because vite was not found. No successful build or end-to-end test has been established.
- The workspace root is not a Git repository; a source revision and clean working tree could not be established.

## Remaining work

1. Confirm the subscription and whether an existing PocketBase database, collections, files, and user accounts must be migrated.
2. Inventory or reconstruct the backend schema and enforce server-side owner isolation; verify authentication, file access, hooks, and password reset.
3. Make the frontend independently buildable and provide its static assets, fonts, SPA routing, and backend endpoint configuration without exposing secrets.
4. Choose compatible hosting and persistence, estimate recurring costs, and specify backups, recovery, monitoring, TLS, and access controls. Microsoft advises against SQLite on an App Service Azure Storage mount because of file locking.
5. Test build, authentication, tenant isolation, document upload, transactions, invoices, exports, and recovery. Review a concrete deployment plan before deploying.

References: https://learn.microsoft.com/en-gb/azure/reliability/regions-list and https://learn.microsoft.com/en-us/azure/app-service/configure-connect-to-azure-storage
