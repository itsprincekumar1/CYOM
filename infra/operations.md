# Deployment preparation

No cloud deployment, registry push or AWS spend is enabled. Use a distinct database, credentials, storage key and data boundary per environment. The staging Compose template assumes PostgreSQL, Redis, an updated ClamAV database and an HTTPS proxy already exist. It creates no AWS resources.

## Before a release

1. Record approved jurisdictions, service availability, quotas, costs and owners. Configure IAM Identity Center, root MFA, account boundaries, budgets, CloudTrail and GuardDuty in the approved accounts.
2. Plan private subnets for PostgreSQL, Redis and workers. Only the HTTPS load balancer should be public. Set exact WEB_ORIGIN, DNS, ACM, ingress limits and private service discovery. The frontend image compiles API_URL at build time. Use a private API hostname.
3. Store secrets in a managed vault. Inject them using the variable names in [containers.yaml](containers.yaml). Keep an independently protected backup of CYOM_STORAGE_KEY. Do not rotate that value until all original files, extracted content, revisions and exams can be re-encrypted. Rotate mail and database credentials independently.
4. Use short-lived GitHub OIDC roles restricted to the approved branch and environment. Use separate ECS task roles for runtime and image pulling. No deployment roles are created by the test workflow.
5. Build the API and web images for a commit SHA. The API and worker use the same image. Supply current, verified ClamAV signatures with read-only access to both. Validate scanner availability before allowing uploads. The local estimator requires a separately approved, loopback-only model server. Leave it disabled otherwise.

## Stage and roll back

Run `docker compose -f infra/containers.yaml config --quiet` with staging inputs, then build with an immutable RELEASE tag. Back up the database, verify restoration into an isolated database and record the snapshot and previous release. Stop old processors before migrations. Run the migration job once, wait for readiness, then start workers and web. Run the synthetic browser journey on isolated data before promotion. No automatic production promotion.

Watch request failures and latency, database connection usage, queue depth, oldest job age, repeated processing failures, scanner signature age, backups and cost alerts. Assign and test paging routes before production. On regressions, stop new writes and processing, switch to the previous compatible image and repeat smoke checks. For incompatible schemas, restore to an isolated database, reconcile writes and get approval before changing traffic. Never delete the original database during recovery.

## Incident response

Restrict affected ingress, pause processing, preserve access-controlled audit records and snapshots, identify affected users and notify the designated incident owner. Rotate affected credentials, validate recovery and document follow-up actions. Assign incident, notification and recovery owners before release. Set approved log and backup retention and test deletion propagation before accepting real student data.
