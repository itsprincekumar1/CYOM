# Create Your Own Mock (CYOM)

## 1. Product Vision

**Create Your Own Mock (CYOM)** will convert uploaded previous-year papers and study material into configurable practice examinations.

Core capabilities:

- Upload one or more PDF, DOC/DOCX, or image files.
- Extract questions, options, answers, marks, sections, and metadata.
- Choose source-only questions or source-inspired/related questions.
- Configure question count, duration, difficulty, marks, subjects/topics, and question types.
- Run a timed, exam-like attempt.
- Submit answers through the web interface, answer images, or an answer PDF.
- Automatically score supported answer types and report topic-wise results.
- Preserve source traceability for generated questions.

Assumptions:

- Initial deployment is web-only and responsive on desktop and mobile.
- The launch target is CBSE, ICSE, and State Boards through Class 12, plus NEET and IIT/JEE practice papers.
- Supported languages and board/state combinations will be finalized after the target specification is completed; language support is not assumed to be universal at launch.
- AI-generated questions should be clearly labeled and reviewed before use.
- MCQs can be objectively scored; subjective-answer scoring policy is deferred and will be approved later.
- Related-question mode uses only the user's uploaded papers and modifications derived from those PDFs; no licensed external question corpus is planned for MVP.
- Uploaded PDFs remain the user's documents. CYOM will process and modify questions from them without administering an additional licensing scheme in MVP.
- CYOM is intended for individual student use; educator and institution accounts are not in scope.

## 2. Recommended MVP Scope

### In scope

- Account registration/login and user workspaces.
- Upload PDF, DOC/DOCX, and images.
- Multi-file ingestion and text extraction.
- Document parsing review and correction.
- Exam configuration:
  - Number of questions.
  - Duration.
  - Difficulty.
  - Question types.
  - Subject/topic.
  - Source-only vs source-inspired/related questions.
  - Default mode based on uploaded papers.
- Mock generation and preview.
- Timed attempt and auto-submit.
- MCQ on-screen answering.
- Answer PDF/image upload.
- OCR extraction.
- MCQ and numerical-answer scoring.
- Basic subjective-answer AI evaluation.
- Score summary and topic-wise analysis.
- Download/print mock and answer key.

### Defer from MVP

- Live proctoring or webcam monitoring.
- Handwriting recognition across arbitrary scripts.
- Complex diagram/grading support.
- Native mobile apps.
- Real-time collaborative exams.
- Full marketplace or public question bank.
- High-stakes/certification grading guarantees.
- External/licensed question-corpus integration.
- Educator and institution account/workflows.

The MVP scope and deferrals above are approved.

## 3. Recommended Architecture

### Frontend

- React/Next.js with TypeScript.
- Secure exam attempt state in the frontend plus server-authoritative timers.
- Upload management, document review, exam builder, timer, answer entry, and results dashboards.

### Backend

- FastAPI or NestJS with modular services:
  - Authentication and authorization.
  - Document ingestion.
  - Parsing and question normalization.
  - Mock generation.
  - Exam attempt and submission.
  - Answer/OCR processing.
  - Scoring and analytics.
  - Job and notification management.

### Data and infrastructure

- PostgreSQL for users, documents, questions, exams, attempts, scores, and audit records.
- Object storage such as S3/Blob Storage for uploaded documents and answer sheets.
- Redis for queues, rate limiting, short-lived exam state, and background jobs.
- A worker/queue system for parsing, OCR, embedding, and generation.
- A vector database or PostgreSQL pgvector for semantic retrieval.
- LLM and OCR providers behind internal interfaces so providers can be replaced.

For an MVP, a modular monolith with a separate worker is preferable to many independently deployed services.

## 4. End-to-End Workflow

### Phase A: Upload and ingestion

1. The user creates a mock project and uploads one or multiple source files.
2. The system validates file type, size, page count, malware, and duplicate uploads.
3. A background job:
   - Converts documents to canonical text/pages.
   - Runs OCR on PDFs/images where needed.
   - Separates pages and detects columns/tables.
   - Extracts question blocks and answer sections.
4. The user reviews extraction confidence and unresolved questions.
5. Extracted questions are normalized into structured records.

Parsing should remain editable: AI is an assistant, not the final authority.

### Phase B: Configuration

The user chooses:

- Source-only or include related questions.
- Number and distribution of questions.
- Duration.
- Difficulty.
- Question formats.
- Subject/topic/chapter coverage.
- Marks per question and negative marking.
- Randomization and answer-key options.
- Default preset.

**Default mode:** derive duration, question count, marks, and formats from all uploaded papers. If documents conflict, calculate an average across the papers for duration and where applicable for marks/pattern values, while handling missing or nonnumeric fields and outliers conservatively. The system should show which papers contributed and the detected/averaged values.

### Phase C: Mock generation

For source-only mode:

- Select questions from the extracted question bank.
- Preserve source attribution.
- Apply deduplication and requested constraints.

For source-inspired/related mode:

- Retrieve similar questions and topics from uploads.
- Generate additional questions grounded in retrieved source context.
- Require every generated question to include source topic/reference metadata.
- Avoid presenting a generated question as copied source text unless it is known to be copied.
- Run duplicate, coverage, and quality checks.
- Place low-confidence items in a review queue or exclude them.

### Phase D: Exam preview and attempt

1. The user previews sections and questions.
2. The system creates an immutable exam version.
3. The exam starts only after explicit confirmation.
4. Frontend and server maintain remaining time.
5. The server auto-submits on expiry.
6. Navigation and saving behavior handle refresh and network interruptions.
7. Test attempts are isolated from source data and other users.

### Phase E: Answer submission

Supported paths:

- Answer directly in the UI.
- Upload answer PDF.
- Capture/upload answer images.
- Optional document/image of the answer sheet.

Processing:

1. Store original answer artifacts privately.
2. OCR and normalize responses.
3. Identify question numbers and parts.
4. Present extracted answers for user confirmation before final grading.
5. Submit for scoring.

MCQs in the mock should have an answer key stored with the question.

### Phase F: Scoring

- Objective questions: deterministic exact match.
- Numerical answers: configurable tolerance and accepted equivalent forms.
- MCQs: option/index matching with optional negative marking.
- Subjective answers:
  - AI compares the answer with the model answer/rubric.
  - Returns per-rubric points and confidence.
  - Manual override behavior and the responsible reviewer policy are to be finalized later.
- Flag low-confidence and ambiguous answers for review.

The MVP result should avoid claiming perfect subjective grading. Use wording such as "AI-assisted estimate" and show evidence/confidence.

### Phase G: Results

- Total score and percentage.
- Correct, incorrect, and unanswered counts.
- Topic/chapter breakdown.
- Time spent if captured.
- Source vs related question performance.
- Difficulty-wise performance.
- Correct answer and explanation.
- Downloadable score report.
- Option to reattempt or create a revision mock.

## 5. Important Domain Models

- User
- Workspace/subscription
- SourceDocument
- DocumentPage
- ExtractedQuestion
- QuestionOption
- AnswerKey
- Rubric
- Topic/chapter
- MockExam
- ExamSection
- ExamAttempt
- AttemptAnswer
- SubmissionArtifact
- ScoringResult
- AuditEvent

Questions should have an immutable source relationship, confidence, status, and provenance.

## 6. API Areas

- `auth/*`
- `projects/*`
- `documents/upload`
- `documents/{id}/pages`
- `documents/{id}/questions`
- `questions/{id}`
- `mocks/generate`
- `mocks/{id}/preview`
- `attempts/start`
- `attempts/{id}/save`
- `attempts/{id}/submit`
- `submissions/upload`
- `submissions/{id}/review`
- `attempts/{id}/score`
- `attempts/{id}/results`

## 7. Reliability and Data Integrity

- Server-authoritative attempt start/end timestamps.
- Immutable submitted attempt snapshot.
- Idempotent upload and submission APIs.
- Background-job retries and dead-letter handling.
- Page-level document processing checkpoints.
- Explicit statuses for upload, extraction, review, generation, and scoring.
- Preserve original files and allow reprocessing.
- Version extraction, prompts, and scoring configuration.
- Encrypt data in transit and at rest.
- Signed, short-lived object-storage URLs.
- Role and workspace authorization on every document/exam/attempt.
- Audit logging for uploads, changes, submissions, and overrides.
- Delete and export flows for privacy compliance.

## 8. User Experience

Primary screens:

1. Dashboard.
2. Create mock/project.
3. Upload documents.
4. Extraction review.
5. Mock configuration.
6. Mock preview.
7. Exam lobby.
8. Timed attempt.
9. Answer-sheet upload/OCR review.
10. Results and analysis.
11. Retake/revision mock.

Exam mode should have minimal distractions, clear question navigation, save status, autosave feedback, and a confirmation for submission.

## 9. Validation and Evaluation

Track parsing quality by:

- Question extraction precision/recall.
- Option and subpart association accuracy.
- Marks/section assignment accuracy.
- OCR character/page accuracy.
- Answer-sheet question-number mapping accuracy.

Track generation quality by:

- Duplicate detection.
- Difficulty and topic distribution.
- Source grounding.
- Human approval/rejection rate.
- User edit frequency.
- Unsupported or hallucinated claims.

Track grading quality by:

- MCQ exactness.
- Numerical tolerance cases.
- Subjective agreement with human graders.
- Calibration and confidence accuracy.

Add golden test sets for common PDF layouts before broad launch.

## 10. Phased Delivery Plan

### Milestone 1: Foundation

- Authentication and workspace.
- Basic PDF/DOCX upload.
- Object storage.
- Document extraction.
- Status and job tracking.
- PostgreSQL core schema.

### Milestone 2: Question bank

- Page/text/OCR extraction.
- Structured question review and editing.
- Question deduplication.
- Answer-key capture.
- Topic tagging.

### Milestone 3: Mock builder

- Default preset.
- Configuration UI.
- Source-only generation.
- Related-question generation.
- Mock preview and export.

### Milestone 4: Attempt experience

- Exam lobby.
- Authoritative timer.
- Responsive exam interface.
- Save/resume.
- Auto-submit.
- Attempt history.

### Milestone 5: Answer and grading

- Answer-sheet image/PDF upload.
- OCR and extraction review.
- MCQ/numerical auto-grading.
- Subjective AI-assisted scoring.
- Manual override.

### Milestone 6: Analytics and hardening

- Topic/difficulty analytics.
- Performance dashboards.
- Security/privacy review.
- Load, retry, and failure testing.
- Prompt/provider versioning.
- Beta rollout.

## 11. MVP Acceptance Criteria

- A user can upload 3–4 papers and obtain a reviewable question set.
- Default mode derives a plausible configuration and explains the detected basis.
- Source-only generation uses only uploaded, extracted questions.
- Related mode includes user-visible provenance and can be disabled.
- A timed attempt can survive refresh and submit on expiry.
- Answer images/PDFs can be reviewed before grading.
- MCQ answers receive deterministic scores.
- Subjective answers receive clearly marked AI-assisted scores and human override.
- Results show score, breakdown, and correct answers.
- Private documents and results are not accessible across accounts.
- Processing failures are visible and retryable.
- A failed extraction or generation can be corrected without restarting uploads.

## 12. Major Technical Risks

- PDFs with columns, equations, tables, or scanned pages.
- Ambiguous OCR of answer sheets.
- Subjective grading fairness and hallucination.
- Copyrighted content handling.
- Generated questions leaking or misrepresenting sources.
- Timer/security integrity in an offline/untrusted browser.
- Equation and diagram representation.
- Cost and latency for OCR/LLMs over large papers.

Mitigation: human review checkpoints, source grounding, confidence thresholds, provider abstractions, asynchronous jobs, and conservative MVP claims.

## 13. Recommended Initial Technology Set

- Frontend: Next.js + TypeScript.
- Backend: FastAPI + Pydantic.
- Database: PostgreSQL.
- Queue: Redis/Celery or managed equivalent.
- Object storage: S3-compatible storage.
- Vector: pgvector for MVP.
- OCR: managed OCR/document intelligence.
- LLM: provider abstraction for extraction assistance and generation/scoring.
- Observability: structured logs, traces, metrics, and job dashboards.

## 14. Pre-Development Prerequisites

This section is the required readiness checklist before starting application development.

### A. Product decisions

- [x] Approve the MVP scope and explicitly defer proctoring, native apps, and other post-MVP features.
- [x] Define target exams/boards, subjects, classes, and languages for launch.
  - Approved target: students preparing for CBSE, ICSE, and State Boards through Class 12, plus NEET and IIT/JEE practice papers.
  - Subjects, exact state-board coverage, and launch languages remain to be finalized before implementation scope is locked.
- [x] Decide whether related-question mode should generate from user uploads only or also use a licensed question corpus.
  - Approved MVP approach: use only the user's uploaded papers and modified questions derived from those PDFs.
  - No licensed external question corpus is planned for MVP.
- [x] Define copyright and permitted-use rules for uploaded and generated content.
  - Approved MVP interpretation: uploaded PDFs belong to the user; CYOM is not to add a separate licensing model and only processes/modifies questions from the uploaded documents.
  - Final terms should still describe user responsibility and permitted use of uploaded content.
- [ ] Approve a subjective-grading disclaimer and human-review/override policy.
  - Deferred as approved; this policy will be decided later.
- [x] Decide whether default mode is based on one “reference” paper or all uploaded papers.
  - Approved: default configuration is calculated from all uploaded papers.
- [x] Define conflict rules for papers with different durations, patterns, and marks.
  - Approved: take an average across the uploaded papers.
  - Missing fields and incompatible formats require documented fallback behavior rather than silently mixing units or structures.
- [x] Define account types: individual, educator, and institution, if relevant.
  - Approved: not relevant for MVP; the application is intended only for students.
- [x] Approve minimum supported browsers and mobile/responsive behavior.
  - Approved; exact browser versions and responsive breakpoints remain to be recorded during technical specification.
- [x] Create core wireframes or mockups for upload, extraction review, mock configuration, exam, answer submission, and results.
  - Approved as an MVP prerequisite; wireframes/mockups are to be produced for all listed screens.

### B. Functional specifications

Create a written specification for:

- [ ] Supported file types, maximum file size, maximum page count, and maximum number of uploads.
  - Approved file types: PDF and DOCX.
  - Maximum file size, page count, and number of uploads remain to be decided and validated through POC/performance testing.
- [x] Upload validation and duplicate detection.
- [x] Extraction states, confidence thresholds, and manual-correction workflow.
- [x] Question schema, including subparts, sections, options, marks, diagrams, equations, and source references.
- [x] Supported question types and subject-specific formats.
  - Approved direction: support every question type used through Class 12, subject-dependent formats included.
  - Exact launch subset and format-specific limitations must be recorded before implementation is locked.
- [x] Default preset algorithm and fallback behavior.
  - Approved direction: select the best configuration algorithmically from all uploaded papers.
  - The system should explain detected choices and transparently fall back when evidence is insufficient or papers conflict.
- [x] Related-question generation boundaries and grounding requirements.
- [x] Exam timing, pause/resume rules, refresh behavior, and auto-submit behavior.
  - Default to the paper-derived configuration when the user does not customize it.
- [x] Answer-entry formats and auto-save behavior.
- [x] Answer-sheet/OCR extraction confirmation workflow.
- [x] Objective and subjective scoring rules.
  - Functional scoring workflows are approved.
  - The subjective-grading disclaimer and human-review/override policy remain deferred from the earlier prerequisite decision.
- [x] Negative marking and numerical tolerance.
  - Apply these rules only when required by the paper/pattern or enabled for the mock.
- [x] Result, report, reattempt, and revision-mock requirements.
- [x] Accessibility, keyboard navigation, and error-message standards.

### C. Data, privacy, and legal prerequisites

- [x] Confirm ownership/rights for uploaded source material and answer sheets.
- [x] Define terms of use, privacy policy, data-retention policy, and deletion policy.
- [x] Decide whether data is used for model training and document the choice.
- [x] Define regional privacy requirements (for example, GDPR/India DPDP requirements, if applicable).
- [x] Define encryption and access-control requirements.
- [x] Define retention periods for source files, answer sheets, logs, and deleted accounts.
- [x] Decide whether OCR/LLM providers are permitted to process user documents.
- [x] Prepare provider data-processing terms and any required data-residency constraints.
- [x] Define incident-response and breach-notification owners.

### D. Infrastructure and accounts

See the beginner-focused [AWS Before Development Guide](AWS-Before-Development-Guide.md) for an account and console setup sequence from first AWS login through readiness for development.

- [ ] Select cloud/provider and deployment region.
  - AWS is selected as the cloud provider.
  - Deployment region has not yet been finalized; complete the region-selection checklist below and record the result.
- [ ] Create or obtain development, staging, and production environments.
- [ ] Create domain/DNS and certificate plan.
- [ ] Select managed or self-hosted PostgreSQL and Redis.
- [ ] Select object storage.
- [ ] Select OCR/document intelligence and LLM providers.
- [ ] Configure separate provider accounts/API keys for development and production.
- [ ] Set budget alerts and provider usage limits.
- [ ] Configure CI/CD, secret storage, and environment-variable management.
- [ ] Define backup, restore, log retention, and disaster-recovery procedures.
- [ ] Establish monitoring and alerting tools.

#### AWS D1. Select an AWS region and account structure

1. List target users and required data-residence jurisdictions. Confirm that the selected region is permitted for uploaded documents and answer sheets.
2. In AWS, open **Service Quotas** and verify availability for the services planned: RDS, ElastiCache, S3, ECS or EKS, Textract, Bedrock, CloudWatch, Secrets Manager, and Certificate Manager.
3. Compare candidate regions for:
   - Bedrock model availability and model entitlements.
   - Textract availability/features.
   - Latency for target users.
   - RDS and ElastiCache instance availability.
   - Pricing and support for required regions.
   - Regulatory/data-residency constraints.
4. Choose one primary region for the MVP (for example, a region geographically close to the target student population) and document the rationale. Start with one region unless multi-region redundancy is an approved MVP requirement.
5. Create a management account using AWS Organizations or, for a very small MVP, a dedicated AWS account with strong identity controls. Recommended account structure:
   - Management/organization account.
   - Development account.
   - Staging account.
   - Production account.
   - Optional security/log archive account.
6. Apply AWS Organizations SCPs only after the team understands them; start with preventive account boundaries and add controls incrementally.
7. Enable organization/cloud/management account security defaults:
   - MFA for the root user.
   - Do not create/access keys for the root user.
   - Account/root email and recovery details.
   - Security audit contact and alternate contacts.
   - AWS CloudTrail organization trail.
   - AWS IAM Identity Center (formerly AWS SSO), if appropriate.
8. Create administrator and developer permission sets/groups in IAM Identity Center. Grant temporary elevated access rather than standing administrator access.
9. Record account IDs, management account, workload accounts, primary region, backup region, and environment owners in a private infrastructure inventory.

Exit criteria:

- AWS selected.
- Primary region and backup/disaster-recovery region, if any, are documented.
- Development, staging, and production account boundaries are decided.
- Root and human IAM access controls are configured.

#### AWS D2. Create development, staging, and production environments

1. Create or obtain separate AWS workload accounts for development, staging, and production. If Organizations is too heavy initially, separate AWS accounts are still preferable to only separate VPCs.
2. Use one repeatable infrastructure-as-code template for all environments, for example Terraform or AWS CDK.
3. For each environment create:
   - One VPC.
   - Public subnets for internet-facing load balancers/NAT where required.
   - Private subnets for application and worker workloads.
   - Private subnets or appropriate subnet groups for RDS and ElastiCache.
   - NAT Gateway or controlled outbound connectivity.
   - Route tables and network ACL baseline.
   - Security groups following least privilege.
4. Create separate naming/tagging conventions for `Application`, `Environment`, `Owner`, `CostCenter`, `DataClassification`, and `ManagedBy`.
5. Start with a minimal architecture:
   - Internet-facing Application Load Balancer.
   - ECS Fargate or an EC2-based container deployment for frontend/backend.
   - Background workers as ECS tasks or a separate worker service.
   - RDS PostgreSQL.
   - ElastiCache Redis.
   - S3.
   - AWS Secrets Manager.
   - CloudWatch.
6. Restrict production to approved deployment roles and protected CI/CD branches.
7. Keep environment values in parameter/configuration stores and provision secrets separately.
8. Deploy an empty “health check” application to staging and production to validate DNS, TLS, networking, logs, IAM, and deployment automation.
9. Add environment smoke tests and rollback procedures before application workloads are deployed.

Exit criteria:

- Three environments exist and are isolated.
- Network, compute, database, cache, storage, and observability baselines are documented.
- A health-check deployment succeeds in staging and production.

#### AWS D3. Domain, DNS, and certificates

1. Decide production domain/subdomains, for example `cyom.app`, `app.cyom.app`, and `api.cyom.app`.
2. Purchase or select the domain. If using Route 53, create a public hosted zone and update the registrar's nameservers only after verifying the zone.
3. Create private or public DNS records for required environments:
   - `dev...`
   - `staging...`
   - `api...`
   - `app...`
4. In AWS Certificate Manager:
   - Request certificates in the region required by the load balancer/cloud distribution.
   - Validate via DNS.
   - For a CloudFront distribution, request certificates in `us-east-1`.
5. Attach certificates to the Application Load Balancer or CloudFront distribution.
6. Redirect HTTP to HTTPS and require modern TLS policy settings.
7. Configure Route 53 health checks/records later if failover is implemented.
8. Document registrar ownership and ensure at least two team contacts/control methods for DNS and certificates.

Exit criteria:

- Domain and environment hostnames are documented.
- ACM certificates validate and renew automatically.
- HTTPS works for staging and production.

#### AWS D4. PostgreSQL and Redis selection

AWS managed services are the recommended MVP baseline:

- **PostgreSQL:** Amazon RDS for PostgreSQL.
- **Redis:** Amazon ElastiCache for Redis OSS.

PostgreSQL steps:

1. Choose RDS PostgreSQL in the primary region.
2. Select a small initial instance class based on POC load; do not provision for unknown peak scale. Enable storage autoscaling if appropriate.
3. Place RDS in private subnets and a dedicated DB subnet group.
4. Configure security groups to allow application/worker ingress only.
5. Enable encryption, automated backups, and deletion protection.
6. Generate/rotate a strong master credential and store it in AWS Secrets Manager.
7. Enable pgvector later if the MVP uses PostgreSQL for embeddings; verify extension support and compatibility for the selected engine version.
8. Require TLS for application connections and configure certificate validation.
9. Establish a migration tool, for example Alembic or a framework equivalent.

Redis steps:

1. Create an ElastiCache subnet group in private subnets.
2. Start with one primary-node configuration appropriate for MVP testing; add replicas/multi-AZ only based on recovery requirements.
3. Restrict Redis security-group ingress to application/worker security groups.
4. Enable encryption in transit and at rest where supported.
5. Enable Redis AUTH/IAM where supported and appropriate.
6. Decide whether Redis is used for cache/queues only or also attempts/state. If Redis is used for authoritative exam state, document persistence and failover implications.

Exit criteria:

- RDS PostgreSQL and ElastiCache designs are documented.
- Services are private and least-privilege controlled.
- Application/worker can connect securely.
- Backup, migration, and restore processes are validated.

#### AWS D5. Object storage

1. Create separate S3 buckets by data type or sensitivity, for example:
   - Source documents.
   - Answer submissions.
   - Generated mocks/results.
   - Application exports/backups, if needed.
2. Keep buckets private. Block all public access.
3. Enable default encryption (SSE-S3 or SSE-KMS).
4. Enable S3 Object Ownership/ACL-disabled and bucket policies that require secure transport.
5. Create separate prefixes and IAM policies for upload/download applications rather than broad `s3:*`.
6. Use presigned URLs or scoped application endpoints for uploads/downloads.
7. Set expected object size and number limits in application validation.
8. Add lifecycle policies for temporary processing files and configurable document retention.
9. Enable versioning for critical buckets based on recovery and cost requirements.
10. Enable access logs or CloudTrail S3 data events and monitoring for sensitive buckets.
11. Plan malware scanning or quarantine for uploads if required; do not expose directly processed files.

Exit criteria:

- Buckets are private and encrypted.
- Least-privilege IAM and presigned URL policies are implemented.
- Lifecycle and audit requirements are configured.
- Restore/delete behavior is documented.

#### AWS D6. OCR/document intelligence and LLM providers

Recommended AWS baseline:

- **OCR/document intelligence:** Amazon Textract.
- **LLM:** Amazon Bedrock, subject to regional model availability and approved data terms.

Steps:

1. Review the AWS data-processing terms for Textract and Bedrock in the selected region and document whether customer content is used to improve provider services.
2. Check Bedrock model access in the AWS console and enable/request access for only approved models.
3. Use a separate AWS workload account/role for development and production.
4. Create IAM policies that permit only required Textract and Bedrock actions; avoid wildcard resource permissions where possible.
5. Keep provider calls behind an internal interface so OCR/LLM providers can be swapped.
6. Create Bedrock and Textract POCs using non-sensitive representative documents.
7. Measure:
   - Text extraction quality.
   - Table/column handling.
   - Equation/image limitations.
   - Cost.
   - Latency.
   - Regional availability.
   - Quota/headroom.
8. Decide and document fallback behavior when extraction or generation is unavailable or low-confidence.
9. Store prompt/model/provider versions with generated output and log a request identifier, not unnecessary document content.
10. If Bedrock or Textract is insufficient for a required format, evaluate a second provider and document the vendor, privacy, region, pricing, and DPA requirements.

Exit criteria:

- Provider(s), regions, and model choices are recorded.
- POC meets approved quality/cost/latency thresholds.
- IAM and data-handling review is complete.
- Provider abstraction and fallback behavior are approved.

#### AWS D7. Separate AWS and third-party provider credentials

1. Use IAM roles for workloads; application runtime AWS credentials should come from ECS task roles or EC2 instance roles, not access keys.
2. Configure ECS task execution and task roles separately:
   - Execution role: pull images/write required logs.
   - Task role: application access only to approved AWS services.
3. Use GitHub Actions to AWS with OIDC for CI/CD when using GitHub:
   - Create an OIDC provider for GitHub in AWS IAM.
   - Create one or more deploy roles with subject/branch restrictions.
   - Avoid long-lived AWS access keys in GitHub.
4. Store third-party API keys in AWS Secrets Manager or an approved secrets service.
5. Use separate secrets and, when practical, separate provider projects/accounts for development/staging and production.
6. Configure automatic or documented key rotation.
7. Never commit secrets or put them in normal environment-variable files. Use managed secrets references and ECS secret injection.
8. Add secret access CloudTrail/audit monitoring and alerts.

Example AWS CLI placeholders:

```text
aws iam list-open-id-connect-provider-arns
aws sts get-caller-identity
aws secretsmanager create-secret --name cyom/staging/app --secret-string '{"KEY":"VALUE"}'
```

Use a checked-in infrastructure template rather than manually depending on console-created OIDC providers/roles.

Exit criteria:

- Workloads run with scoped IAM roles.
- No production third-party secret is shared with development.
- CI/CD uses OIDC or another short-lived credential flow.
- Secrets are stored and rotation ownership is defined.

#### AWS D8. Budgets and usage limits

1. In AWS Billing and Cost Management, enable cost allocation tags and activate the tags defined for CYOM.
2. Create cost budgets for development, staging, and production:
   - Monthly total.
   - Per-environment or account.
   - RDS.
   - ElastiCache.
   - Bedrock/Textract/S3/NAT where available.
3. Configure alerts for forecasted and actual thresholds such as 50%, 80%, and 100%.
4. Create SNS topics and email/incident notification channels for budget alerts.
5. Set Bedrock/Textract/provider quotas and application-level limits.
6. Add application limits for:
   - File count.
   - File size.
   - Page count.
   - Processing concurrency.
   - Daily or monthly per-user usage.
   - Maximum retries.
7. Configure AWS Service Quotas increases before load tests if relevant.
8. Review Cost Explorer weekly during MVP development and monthly after launch.

Exit criteria:

- Account/environment budgets and alert contacts exist.
- Provider and application usage controls are defined.
- No critical service is expected to run uncapped.

#### AWS D9. CI/CD, secret storage, and environment variables

1. Use separate build/deploy pipelines for frontend, backend, and workers.
2. Protect `main`, staging, and production branches.
3. Require tests and infrastructure plan review before deploy.
4. Configure GitHub Actions or another CI/CD system to:
   - Run lint/type/tests.
   - Build and scan container images.
   - Push images to Amazon ECR.
   - Assume a scoped AWS deployment role using OIDC.
   - Deploy to staging.
   - Require approval for production.
5. Create separate ECR repositories or controlled environments.
6. Configure image vulnerability scanning and signed image provenance if appropriate.
7. Store non-secret configuration in Systems Manager Parameter Store or environment-specific configuration:
   - Region.
   - Database endpoint.
   - Object-storage bucket names.
   - Provider model IDs.
   - Feature flags.
8. Store secrets in Secrets Manager and inject through ECS or retrieve at runtime using task IAM.
9. Add deploy rollback and ECS service health check steps.
10. Ensure logs and artifacts do not print secret values.

Exit criteria:

- Staging deployment is automated.
- Production requires approval.
- Secrets are not stored in source control or CI variables.
- Rollback is documented and tested.

#### AWS D10. Backup, restore, logs, and disaster recovery

1. Document RPO and RTO for MVP data:
   - Source documents.
   - Extracted questions.
   - Mocks.
   - Attempts/submissions.
   - Audit logs.
2. Enable RDS automated backups and choose/record retention appropriate to the MVP.
3. Configure AWS Backup or RDS snapshots across required environments.
4. Enable S3 versioning and/or backups according to restore requirements.
5. Test a point-in-time RDS restore and document the procedure.
6. Test restoring a known S3 object and application file.
7. Define log sources:
   - Application and worker logs.
   - ALB/CloudFront logs.
   - RDS/Audit where applicable.
   - AWS CloudTrail.
   - S3 access/data-event logs.
8. Send application logs to CloudWatch Logs with environment and retention tags.
9. Decide log retention and sensitive-data masking.
10. Do not write document content, answer sheets, secrets, or personal data unnecessarily to application logs.
11. Run a quarterly or pre-launch restore test and assign an owner.
12. Because an MVP single-region design may be acceptable, explicitly document:
   - Regional outage impact.
   - Manual recovery scope.
   - Cross-region backup copy if required.
   - Not-supported disaster scenarios.

Exit criteria:

- RPO/RTO are approved.
- Backups exist and restore tests pass.
- Log retention and audit trail are configured.
- Regional outage/disaster procedure is documented.

#### AWS D11. Monitoring and alerting

1. Create a CloudWatch dashboard for:
   - ECS/Fargate CPU/memory.
   - ALB 5xx/4xx and target health.
   - RDS connections, CPU, storage, IOPS, and replication.
   - ElastiCache CPU/memory/connections.
   - Queue depth/job failures.
   - Background processing duration.
   - OCR/LLM latency/errors.
2. Create CloudWatch alarms for:
   - Service unavailable or unhealthy targets.
   - Elevated 5xx.
   - RDS storage/CPU/connections.
   - ElastiCache memory/connections.
   - Worker failure/retry/dead-letter backlog.
   - Cost/budget thresholds.
   - Security/CloudTrail anomalies.
3. Send actionable alarms to SNS and then email/chat/on-call tooling.
4. Enable AWS Security Hub and GuardDuty based on account/security scope.
5. Enable AWS Config if compliance monitoring is required for the MVP.
6. Add structured application logs with request/job/attempt identifiers.
7. Create runbooks for top failures:
   - Upload failures.
   - OCR failures.
   - Database connectivity.
   - Worker backlog.
   - 5xx/outage.
   - Provider quota/cost incident.
8. Define on-call/response ownership even if initially manual.

Exit criteria:

- Dashboards and alarms cover critical availability, data, cost, and worker failures.
- Alerts reach an accountable person/channel.
- Runbooks exist for common incidents.

#### Section D completion checklist

- [ ] AWS Organizations/accounts and IAM identity controls are configured.
- [ ] Primary and backup regions are documented.
- [ ] Development, staging, and production environments exist.
- [ ] Domain/DNS/TLS is configured.
- [ ] RDS PostgreSQL and ElastiCache Redis are selected and deployed securely.
- [ ] S3 storage design is implemented.
- [ ] OCR and LLM POCs/provider choices are complete.
- [ ] CI/CD and runtime credentials avoid long-lived keys.
- [ ] AWS budgets and application/provider limits are active.
- [ ] CI/CD and environment configuration are implemented.
- [ ] Backup/restore/log retention/DR procedures are tested.
- [ ] Monitoring and alerting are active.

### E. Engineering prerequisites

- [ ] Approve frontend/backend architecture and repository structure.
- [ ] Choose package and dependency-management tools.
- [ ] Decide monorepo versus separate repositories.
- [ ] Establish coding conventions, linting, formatting, type checking, and test conventions.
- [ ] Set up authentication and authorization approach.
- [ ] Prepare database migration and seed strategy.
- [ ] Prepare local development environment with Docker or equivalent.
- [ ] Define background-job retry, timeout, and dead-letter behavior.
- [ ] Define API conventions, error shapes, pagination, and idempotency rules.
- [ ] Create threat model and security checklist.
- [ ] Define observability events and correlation/request IDs.

### F. Technical proof-of-concept work

Before full implementation, validate with representative papers:

- [ ] Digital PDF text extraction.
- [ ] Scanned PDF OCR.
- [ ] DOC/DOCX conversion.
- [ ] Multi-column, table, diagram, and equation-heavy layouts.
- [ ] Question, subpart, option, and mark association.
- [ ] Answer-sheet OCR and question-number mapping.
- [ ] Related-question generation grounding.
- [ ] Source-only generation.
- [ ] OCR/LLM cost and latency at expected document size.
- [ ] Test whether chosen providers meet accuracy thresholds on the golden set.

Record provider and model settings used for each test so results can be reproduced.

### G. Test data and evaluation baseline

- [ ] Gather 10–20 representative papers under permitted terms.
- [ ] Include digital, scanned, one-column, multi-column, table, diagram, and equation cases.
- [ ] Create a golden question extraction set with expected structured output.
- [ ] Create answer-sheet samples for printed and handwritten test cases.
- [ ] Define acceptable extraction, OCR, and grading metrics.
- [ ] Establish a human-review process and labeled subjective answers/rubrics.
- [ ] Create test accounts and fixtures for authorization and isolation.

## 15. Suggested Prerequisite Exit Criteria

Development should start only when:

- MVP scope and target launch subjects/boards are approved.
- Supported formats and limits are defined.
- Data/privacy obligations and provider usage are approved.
- Architecture, repository, environments, and provider accounts are selected.
- Representative POCs pass agreed accuracy thresholds.
- Golden test data is available.
- Upload, extraction review, mock, attempt, scoring, and results flows are specified.
- Wireframes or mockups cover every MVP screen.
- Team roles and responsible owners are assigned.

## 16. Risks and Mitigations

| Risk | Mitigation |
| --- | --- |
| PDFs with complex layouts | Human review checkpoints, layout-specific parsers, OCR fallbacks |
| Ambiguous answer-sheet OCR | OCR review before scoring, confidence flags, question-number mapping |
| Subjective grading fairness | Rubrics, confidence scores, human override, clear AI-assisted disclaimers |
| Copyright issues | Usage terms, uploader responsibility, source isolation, deletion/export controls |
| Source misrepresentation | Provenance metadata, source-only enforcement, generated-question labels |
| Timer/security integrity | Server-authoritative timing, immutable submissions, anti-tampering controls |
| Equations and diagrams | Canonical text/image representation and targeted POC tests |
| OCR/LLM cost and latency | Limits, async processing, caching, budgets, and provider abstraction |

## 17. Initial Development Sequence

1. Implement infrastructure and core schema.
2. Add upload and object-storage workflows.
3. Build text extraction/OCR worker.
4. Build structured question review/editing.
5. Add source-only mock generation.
6. Add related-question generation.
7. Implement timed attempts and autosave.
8. Implement answer-sheet upload and OCR.
9. Implement deterministic and assisted scoring.
10. Implement results and analytics.
11. Harden security, reliability, and privacy controls.
12. Run beta with representative target users.

This is the right stage for detailed product architecture and backlog creation; implementation should begin by validating PDF/DOCX extraction and answer-sheet OCR before building the full frontend.
