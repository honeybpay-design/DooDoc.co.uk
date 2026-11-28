# DooDoc PostgreSQL deployment plan

Status: Approved

## Scope

Provision the first PostgreSQL persistence resource for the DooDoc go-to-market environment. This plan does not deploy the application or modify existing resources.

## Target

- Service: Azure Database for PostgreSQL Flexible Server
- Subscription: 84e45a75-b64b-47d7-9357-b9e97842f1a1
- Resource group: rg-honeybpay-6295
- Region: UK South
- Database: doodoc
- Initial tier: Burstable MVP configuration, subject to later production sizing review
- Backup: enabled with a short initial retention suitable for MVP; production retention and restore testing remain required

## Security boundaries

- No credentials will be printed in command output or chat.
- The database password must be stored outside Git and rotated before production launch.
- Network access will be restricted to the minimum required for the current application stage.
- The existing migration files are applied only after the server is reachable.

## Validation proof

- 2026-11-28: subscription and resource-group checks found no existing PostgreSQL Flexible Server.
- 2026-11-28: workspace contains PostgreSQL migrations and a local DATABASE_URL target, but no reachable local listener.
- 2026-11-28: Azure provider registered and server `doodoc-pg-1128023005b6` created in `rg-honeybpay-6295` / `uksouth`, with public access limited to the current client IP.
- 2026-11-28: migration execution remains blocked because the server closes the PostgreSQL client handshake; TCP 5432 is reachable and Azure reports the server as Ready.

## Execution steps

1. Validate Azure context, provider and quota.
2. Provision the PostgreSQL Flexible Server and database.
3. Store connection configuration without exposing the secret.
4. Apply migrations 001, 002 and 003.
5. Verify database readiness and API `/readyz`.
6. Record exact resource identifiers and remaining production gates.
