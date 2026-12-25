# AWS Setup Before CYOM Development

This guide is for someone using AWS for the first time. It is a preparation and learning runbook, not a production deployment procedure.

The goal before development starts is:

- Create an AWS account safely.
- Create separate development and later staging/production boundaries.
- Configure identity, billing alerts, and basic security.
- Understand AWS regions and choose one.
- Prepare a minimal, inexpensive environment.
- Avoid using AWS console access keys or creating expensive services unnecessarily.

CYOM does not need all AWS services before coding begins. For an MVP, use AWS selectively and keep infrastructure simple.

## 1. Before opening AWS

Prepare these items:

- A unique email address for the AWS account.
- A payment card or supported payment method.
- Mobile phone access for MFA.
- Account and billing address.
- A business or project name: **Create Your Own Mock (CYOM)**.
- A person or team responsible for AWS billing.
- A primary AWS region candidate based on expected users. India-based target users commonly consider `ap-south-1` (Mumbai), subject to service availability, latency testing, legal, and cost review.

Before proceeding, decide this is a learning/setup account. Do not enter real student data or use it to process sensitive documents yet.

## 2. Create the AWS account

1. Go to `https://aws.amazon.com/` and choose **Create an AWS Account**.
2. Enter account email, account name, and a strong unique password.
3. Select account type:
   - Use **Personal** only for personal learning.
   - Use **Business** for a company/organization account.
4. Enter address and payment details.
5. Complete identity verification.
6. Choose a support plan. For initial setup, **Basic support** is sufficient unless production support is required.
7. Sign in to the AWS console using the **root user** email and password.

Important:

- The root user should be used only for account setup and rare emergency actions.
- Do not create access keys for the root user.
- Do not share root credentials.

## 3. Secure the root account

1. Open the AWS console.
2. Search for **IAM** and open it.
3. On the IAM dashboard, find the root security status.
4. For the root user:
   - Add MFA.
   - Use an authenticator application or supported hardware MFA.
   - Store recovery codes using the secure method recommended for the account.
5. Open **Account** / account settings and verify billing, primary contact, operations, and alternate contacts.
6. Confirm MFA and sign-out/sign-in with the root account.

Do not proceed until MFA is enabled.

## 4. Enable IAM Identity Center

AWS IAM Identity Center is the preferred way to provide human console access for a team.

1. Search for **IAM Identity Center**.
2. Choose **Enable**.
3. If prompted, create or review the IAM Identity Center organization instance.
4. Choose a deployment/organization region. Follow the AWS console recommendation.
5. Create or assign users:
   - Your name.
   - Your project email.
6. Add users to a group such as `CYOM-Admins`.
7. Create a permission set:
   - Start with **AdministratorAccess** only for an individual initial administrator.
   - This is not appropriate for application workloads or every team member.
8. Assign the permission set and AWS account to the user/group.
9. Open the AWS access portal URL shown by IAM Identity Center.
10. Set MFA for the identity-center user.

For an MVP with one person, root and one IAM Identity Center administrator may be enough. Later, add:

- Developer permissions.
- Read-only/billing permissions.
- Deployment permissions.
- Application runtime roles.

## 5. Enable billing access and cost alerts

Billing should be visible to an appropriate IAM administrator.

1. While signed in as root or an authorized billing administrator, open **Account**.
2. Under IAM user and role access to Billing, enable/confirm IAM access if available.
3. Open **Billing and Cost Management**.
4. Enable **Billing preferences** such as:
   - AWS Free Tier usage alerts.
   - Email budget notifications.
   - PDF invoice delivery if appropriate.
5. Search for **Budgets**.
6. Create a budget:
   - Type: Cost budget.
   - Period: Monthly.
   - Amount: choose a safe MVP limit.
   - Suggested alerts: 50%, 80%, and 100% of forecasted/actual amount.
7. Add an email address for alerts.
8. If the project can tolerate it, set a low initial budget such as a test-specific ceiling and do not treat the budget as a hard technical cap.

AWS Budgets is a notification mechanism, not guaranteed spend prevention. Application-level caps, provider quotas, and deletion of test resources are also needed.

## 6. Understand regions

AWS resources are usually created in a region.

1. Look at the region selector in the top-right AWS console.
2. Read the region code, for example `ap-south-1`.
3. Search for services in the selected region.
4. Check whether needed services and models are available:
   - Amazon RDS.
   - Amazon ElastiCache.
   - Amazon ECS.
   - Amazon S3.
   - AWS Secrets Manager.
   - Amazon CloudWatch.
   - Amazon Textract.
   - Amazon Bedrock.
   - AWS Certificate Manager.
5. Use the AWS console, pricing calculator, and **Service Quotas** to compare regions.
6. Choose a primary region only after considering:
   - Target-user latency.
   - Required Bedrock model availability.
   - Textract availability/features.
   - Regulatory/data-residence requirements.
   - RDS/ElastiCache instance availability.
   - Expected cost.

For an MVP, start with one region. Do not attempt multi-region deployment yet.

Record:

- Primary region.
- Reason for selection.
- Bedrock models checked.
- Textract region support checked.
- Backup/disaster region decision.

## 7. Decide whether to use AWS Organizations

For a beginner, AWS Organizations is useful but can add complexity.

For the simplest MVP:

- Use separate AWS accounts where possible:
  - Development.
  - Staging.
  - Production.
- Or use separate environments in one account.

Separate accounts are safer but require Organizations, invitations/creation, billing, and account governance.

Recommended CYOM structure:

1. Management/organization account.
2. Development workload account.
3. Staging workload account.
4. Production workload account.
5. Optional log/archive account.

If this feels too advanced before application development:

- Start with one account.
- Use separate names, S3 buckets, database resources, and IAM roles for environments.
- Plan to split accounts later.
- Do not put sensitive real user data in the initial account.

Do not create Organizations SCPs until basic identity and account operation are understood.

## 8. Create AWS Organizations or an initial account

If Organizations is selected:

1. Open **AWS Organizations** using the management account.
2. Create the organization.
3. Create or invite AWS accounts for development, staging, and production.
4. Confirm AWS Organizations and consolidated billing behavior.
5. Assign descriptive names and account owners.
6. Apply only basic organizational units, for example:
   - `Workloads`
   - `Infrastructure`
7. Avoid custom SCPs initially unless a known requirement demands them.

If using only one account:

1. Ensure the account is named clearly.
2. Record account ID.
3. Record owner and recovery contact.
4. Plan environment naming: `dev`, `staging`, `prod`.

## 9. Enable foundational logging and security

Before running workloads:

1. Enable AWS CloudTrail.
   - Organization trail for Organizations.
   - At least one account trail for a single account.
   - Store data in a protected S3 bucket or leave a default CloudTrail trail if appropriate.
   - Enable log file validation if available.
2. Enable **Amazon GuardDuty** in the primary region/account.
3. Enable **AWS Security Hub** where appropriate.
4. Enable **AWS Config** only if desired; it has ongoing cost and rules complexity.
5. Create log and backup buckets with restrictive access if using custom trails.

Start with CloudTrail and GuardDuty; do not enable many optional services in a first session.

## 10. Decide the initial MVP architecture

For CYOM's MVP, a simple starting architecture is:

- Amazon S3 for uploaded documents.
- Amazon RDS for PostgreSQL.
- Amazon ElastiCache for Redis.
- Amazon ECS with AWS Fargate for application and worker containers.
- Application Load Balancer for public HTTP(S).
- Amazon Textract for document/OCR processing.
- Amazon Bedrock for approved AI features.
- AWS Secrets Manager.
- Amazon CloudWatch.

Do not build this entire architecture before there is application code to deploy.

Before development:

- Create only the account, identity, billing, region, and security foundation.
- Keep RDS/ECS/ElastiCache resources for later, when environment and application plans are ready.
- Run local Docker/PostgreSQL/Redis for local development.

## 11. Prepare DNS and certificates only when a domain exists

Do not purchase AWS resources without a domain plan.

When ready:

1. Decide production and environment hostnames.
2. Register a domain or use an existing one.
3. If using Route 53:
   - Create a public hosted zone.
   - Update registrar nameservers.
4. In AWS Certificate Manager:
   - Request certificates for required hostnames.
   - Use DNS validation.
   - ALB certificates must be in the ALB region.
   - CloudFront certificates must be in `us-east-1`.

Do not create/load an application certificate until an actual load balancer or CloudFront distribution is available.

## 12. Learn the AWS console areas used first

The beginner team should become familiar with:

- **Billing and Cost Management:** spend and budgets.
- **IAM Identity Center:** human access.
- **IAM:** roles and policies.
- **CloudTrail:** API audit logs.
- **CloudWatch:** logs, metrics, alarms.
- **S3:** object storage.
- **RDS:** PostgreSQL.
- **ElastiCache:** Redis.
- **ECS:** application containers.
- **Secrets Manager:** secrets.
- **ACM:** certificates.
- **Route 53:** DNS.
- **Textract:** OCR.
- **Bedrock:** approved AI models.

Avoid experimenting in **Organizations**, SCPs, **AWS Config**, and advanced networking until the fundamentals are understood.

## 13. Install AWS CLI safely

AWS CLI is useful but console setup should come first.

1. Install AWS CLI v2 for Windows:
   - Download and run the official AWS installer.
   - Confirm: `aws --version`
2. Do not enter root access keys.
3. Configure IAM Identity Center using:

```text
aws configure sso
```

4. Enter:
   - SSO start URL.
   - SSO region.
   - Account.
   - Permission set/role.
   - CLI default region.
   - Output format: `json`.
5. Sign in with:

```text
aws sso login --sso-session <session-name>
```

6. Verify:

```text
aws sts get-caller-identity
```

If Identity Center SSO is not configured yet, do not create personal IAM access keys as a shortcut.

## 14. Resources to create before development

Create these:

- AWS account.
- Root MFA.
- IAM Identity Center administrator.
- Billing access.
- Monthly budget and alerts.
- Primary region decision.
- Account/environment structure.
- CloudTrail and basic GuardDuty/Security Hub setup.
- Private inventory for account IDs and owners.
- Infrastructure and access runbook.

Do not create these yet unless needed for an approved POC:

- RDS production database.
- ElastiCache cluster.
- ECS production cluster.
- NAT gateways.
- Load balancers.
- Bedrock production model entitlements.
- Textract production integration.
- Multiple VPCs.
- Multi-region resources.
- Native mobile infrastructure.

## 15. Do not create expensive resources accidentally

Before clicking **Create**:

- Read the **Monthly estimate**.
- Check region.
- Check instance size.
- Check whether a NAT Gateway is required.
- Check multi-AZ/replica options.
- Check public IP/NAT/load-balancer costs.
- Check logs/storage/CloudWatch ingestion.
- Check Bedrock/Textract/API usage.
- Confirm whether a Free Tier resource is actually free in the selected region/account.
- Tag the resource.
- Set delete/cleanup ownership.

After setup, regularly review:

- AWS Cost Explorer.
- AWS Billing.
- AWS Budgets.
- Unused resources.
- NAT Gateway.
- Load Balancers.
- RDS.
- ElastiCache.
- S3 storage and requests.
- CloudWatch logs.
- GuardDuty and Config costs.

## 16. Beginner-safe AWS account checklist

- [ ] AWS account created.
- [ ] Root MFA enabled.
- [ ] Root access keys do not exist.
- [ ] Primary contact and alternate contacts configured.
- [ ] IAM Identity Center enabled.
- [ ] Administrator human user/group created.
- [ ] Administrator MFA enabled.
- [ ] Billing access is configured.
- [ ] Monthly budget and alerts configured.
- [ ] Primary AWS region recorded.
- [ ] Development/staging/production account strategy recorded.
- [ ] CloudTrail enabled.
- [ ] GuardDuty and Security Hub reviewed/enabled appropriately.
- [ ] AWS CLI SSO access tested.
- [ ] Account owner and emergency contact documented.
- [ ] No sensitive real documents uploaded.
- [ ] No unnecessary always-on resources created.

## 17. Recommended sequence in plain language

1. Create AWS account.
2. Secure root account.
3. Enable IAM Identity Center.
4. Add your human admin.
5. Configure billing and budget alerts.
6. Choose region.
7. Decide one-account versus multiple-account setup.
8. Enable CloudTrail and basic security tools.
9. Install AWS CLI SSO.
10. Keep application infrastructure off until development environment/architecture is ready.
11. Build locally.
12. Deploy a health-check application to staging.
13. Add RDS, Redis, S3, workers, OCR/LLM, and monitoring only when application milestones require them.

## 18. Stop and ask for help when

- AWS asks you to enter a root access key.
- An SCP blocks normal actions.
- A support plan or organization setup has unclear billing consequences.
- A service has a large monthly estimate.
- Bedrock model access or regional availability is unclear.
- IAM policies or trust relationships are unfamiliar.
- A production account needs real sensitive documents.

For CYOM, the correct first AWS milestone is **safe account and identity setup**, not provisioning the entire application.
