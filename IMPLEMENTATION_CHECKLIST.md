# CYOM implementation checklist

Initial review against [c4379a0](https://github.com/itsprincekumar1/CYOM/tree/c4379a0), the [product plan](Create-Your-Own-Mock-Plan.md) and the [AWS preparation guide](AWS-Before-Development-Guide.md).

Checked items have evidence in the repository. Open items are unfinished or unverified. The plan’s approval checkboxes record decisions. This checklist tracks delivery. Local configuration and live infrastructure are listed separately.

**Next milestone:** add embeddings for semantic retrieval and build the source-only mock builder.

## 1. Foundation

### Development environment

Evidence in the [setup guide](README.md), [API](backend/cyom/api.py), [Compose configuration](compose.yaml), [worker](backend/cyom/worker.py) and [service tests](backend/tests/test_services.py).

- [x] Set up a Git monorepo with Next.js, TypeScript, FastAPI and Python dependencies.
- [x] Proxy browser requests from Next.js to FastAPI under `/api`.
- [x] Expose API documentation, process health and PostgreSQL/Redis readiness checks.
- [x] Configure PostgreSQL and Redis connections through environment variables.
- [x] Define local PostgreSQL and Redis services in Compose and provide a pgvector initialization script.
- [x] Register a Celery diagnostic task and test its execution in process.
- [x] Document local setup, migration, startup and test commands.
- [ ] Verify Compose startup, pgvector availability and a task round trip through Redis and Celery.
- [x] Add ordered schema upgrades, a seed strategy and migration tests for future releases.
- [ ] Automate formatting, linting, type checks, tests and builds in CI.
- [ ] Standardize API errors, pagination, request IDs and idempotency for retries.

### Student accounts and workspaces

Evidence in the [web interface](apps/web/app/page.tsx), [account API](backend/cyom/accounts.py), [schema](backend/cyom/001_accounts.sql), [migration](backend/cyom/migrate.py) and [account tests](backend/tests/test_accounts.py).

- [x] Create tables for students, sessions, authentication limits and workspaces.
- [x] Register students with validated email addresses and passwords.
- [x] Normalize email addresses, prevent duplicate accounts and hash passwords with Argon2id.
- [x] Sign in, restore the signed-in user on reload and sign out.
- [x] Store session token digests, expire sessions after 24 hours and revoke them on logout.
- [x] Set HttpOnly and SameSite cookies, enabling Secure cookies for HTTPS origins.
- [x] Check request origin and a custom header on account and workspace mutations.
- [x] Limit registration and login attempts per email.
- [x] Create a private default workspace during registration.
- [x] List, open, create, switch and rename workspaces.
- [x] Confirm deletion, prevent duplicate names per owner and retain at least one workspace.
- [x] Restrict workspace reads and changes to the owner.
- [x] Test account lifecycle, expiry, attempt limits and isolation between two students in PostgreSQL.
- [ ] Add email verification and password recovery as identified in the README.
- [ ] Extend ownership checks and isolation tests to every project, file, job, exam, attempt and result.

### Projects, uploads and background processing

- [x] Build the student dashboard and create projects inside a workspace.
- [x] Store projects and document metadata with workspace ownership.
- [x] Store pages, jobs and processing status.
- [ ] Set upload size, page and file-count limits using representative papers.
- [x] Support single and multi-file PDF and DOCX uploads.
- [ ] Resolve legacy DOC and source-image support. The broader MVP lists both, while section 14B explicitly approves PDF and DOCX.
- [x] Check PDF and DOCX structure, reject oversized files and deduplicate retries per project.
- [x] Scan files for malware and quarantine suspicious uploads.
- [x] Store originals privately with encryption and short-lived signed access. See [storage](backend/cyom/storage.py), [document API](backend/cyom/documents.py) and [upload interface](apps/web/app/Documents.tsx).
- [x] Queue extraction jobs with timeouts, bounded retries and handling for repeatedly failed jobs.
- [x] Show progress, failures and retry controls. Resume from checkpoints without requiring another upload.

See the [scanner](backend/cyom/scan.py), [job processor](backend/cyom/processor.py), [extractor](backend/cyom/extract.py) and [tests](backend/tests/test_accounts.py).

## 2. Extraction and question bank

See [OCR](backend/cyom/ocr.py), [numbered question parsing](backend/cyom/questions.py) and [sample tests](backend/tests/test_extraction.py). The current parser targets common single-column papers. Review drafts before use.

- [x] Normalize embedded text and retain PDF page numbers and DOCX sections separated by explicit page breaks.
- [ ] Resolve rendered DOCX pagination and detailed source coordinates.
- [x] Extract digital PDF text and DOCX body text in the background and show a private text preview.
- [x] Flag pages with no embedded text for review.
- [x] Run local English OCR on scanned PDF pages and embedded DOCX raster images.
- [x] Show OCR confidence and flag low-confidence text for review.
- [ ] Detect columns, tables, diagrams, equations, sections and answer-key regions.
- [x] Parse question numbers, subparts, options, marks and answer keys into structured records.
- [x] Store encrypted draft questions with document, page or DOCX section, and starting line references.
- [x] Preserve source references across edits and retain the original extraction and encrypted revisions.
- [x] Show source text and editable extraction side by side on desktop, with OCR confidence where available and review status.
- [x] Let students correct parsing errors, save drafts, confirm questions and reopen confirmed questions.
- [x] Prevent stale edits from overwriting newer revisions.
- [x] Reprocess selected PDF pages or DOCX sections while preserving saved drafts, confirmations, revision history and original sources. See the [merge logic](backend/cyom/reprocess.py).
- [x] Deduplicate questions within each project, retaining all source copies and preferring confirmed revisions.
- [x] Tag questions by subject, topic, chapter, format and difficulty in the review editor.
- [x] Search the [question bank](apps/web/app/QuestionBank.tsx) by text, filter by all five tags and inspect duplicate sources.
- [ ] Store searchable question records and generate embeddings for retrieval.
- [ ] Version extraction results, provider settings, models and prompts.

## 3. Mock builder

- [ ] Configure question count, distribution, duration, difficulty, formats and topic coverage.
- [ ] Configure marks, negative marking, randomization and answer-key options.
- [ ] Infer a default preset from all uploaded papers and show the contributing papers and values.
- [ ] Average compatible values and handle missing data, outliers and conflicting formats explicitly.
- [ ] Generate source-only mocks from extracted questions with attribution and deduplication.
- [ ] Allow students to enable or disable related questions derived only from their uploads.
- [ ] Retrieve source context, label generated questions and show references for each variation.
- [ ] Check duplicates, coverage, difficulty, grounding and quality. Review or exclude uncertain items.
- [ ] Preview sections and questions, allow corrections and freeze an immutable exam version.
- [ ] Support downloading and printing the exam and answer key.

## 4. Timed attempts

- [ ] Build an exam lobby with instructions, timing rules and explicit start confirmation.
- [ ] Record server-controlled start and end times and display the remaining time.
- [ ] Build a responsive exam view with question navigation and on-screen answers.
- [ ] Autosave answers, display save status and recover after refresh or network interruption.
- [ ] Apply documented pause and resume rules and isolate attempts from subsequent source edits.
- [ ] Confirm manual submission and submit automatically on expiry.
- [ ] Make repeated submissions safe and preserve immutable submitted answers.
- [ ] Show attempt history and allow students to reopen their own results.

## 5. Answer sheets and grading

- [ ] Capture or upload answer images and PDFs and store the originals privately.
- [ ] OCR answers, normalize text and map responses to question numbers and subparts.
- [ ] Let students review and correct extracted answers before scoring.
- [ ] Score objective answers and MCQ options deterministically using stored keys and marking rules.
- [ ] Grade numerical answers with configurable tolerance and equivalent forms.
- [ ] Flag ambiguous responses and low-confidence matches for review.
- [ ] Approve the subjective-grading disclaimer, reviewer responsibilities and override policy first.
- [ ] Implement rubric-based AI estimates with evidence, confidence and clearly labeled limitations.
- [ ] Record authorized overrides, reasons and resulting score changes.

## 6. Results and revision

- [ ] Show total marks, percentage and counts of correct, incorrect and unanswered questions.
- [ ] Break down scores by topic, chapter, difficulty and source versus related questions.
- [ ] Show time spent where captured, correct answers and explanations.
- [ ] Build performance dashboards and downloadable reports.
- [ ] Support reattempts and revision mocks based on previous results.

## 7. Validation and release readiness

### Product and quality

- [ ] Finalize subjects, languages and board coverage for CBSE, ICSE, state boards through Class 12, NEET and IIT/JEE.
- [ ] Record browser versions, responsive breakpoints and wireframes for every MVP screen.
- [ ] Verify keyboard navigation, accessibility, error messages and mobile layouts.
- [ ] Collect 10–20 permitted sample papers spanning digital, scanned, complex and mixed layouts.
- [ ] Label expected questions, printed and handwritten answers, rubrics and reference grades.
- [ ] Set release thresholds and measure extraction precision, recall, OCR accuracy and answer mapping.
- [ ] Measure question grounding, duplicates, distribution, edits, human approval and unsupported claims.
- [ ] Test MCQ exactness, numerical edge cases and subjective agreement and confidence calibration.
- [ ] Benchmark provider accuracy, latency and cost and record reproducible model settings.
- [ ] Test the full journey with three or four papers against the [MVP acceptance criteria](Create-Your-Own-Mock-Plan.md#11-mvp-acceptance-criteria).
- [ ] Run browser, load, concurrency, failure recovery and privacy tests before the student beta.
- [ ] Assign release owners, run a representative beta and resolve launch blockers.

### Privacy and operations

- [ ] Publish terms, permitted-use rules, privacy notices and data retention and deletion policies.
- [ ] Enforce provider processing, training, residency and regional privacy decisions.
- [ ] Implement student data export, account deletion and scheduled removal of expired data.
- [ ] Audit uploads, edits, submissions and overrides without logging credentials or private document contents.
- [ ] Complete the threat model, access review, encryption checks and incident-response procedures.
- [ ] Add structured logs, metrics, traces, job dashboards and operational alerts.

### AWS and deployment

Follow the [AWS guide](AWS-Before-Development-Guide.md) in stages. Provision managed services when needed. No live AWS setup was verified in this review.

- [ ] Secure root access with MFA, configure IAM Identity Center and verify CLI access through SSO.
- [ ] Choose the region and account boundaries, check quotas and separate development, staging and production.
- [ ] Configure budgets, billing alerts, cost tags and provider usage limits.
- [ ] Enable foundational audit logging and threat detection with CloudTrail and GuardDuty.
- [ ] Select and configure private networking, PostgreSQL, Redis, object storage and lifecycle policies.
- [ ] Evaluate OCR and AI providers, approve data handling and separate provider credentials by environment.
- [ ] Configure workload roles, secret storage and rotation, and short-lived CI/CD credentials.
- [ ] Build container images, publish to a registry and deploy the web, API and worker services.
- [ ] Configure domain, DNS, HTTPS certificates, ingress and traffic limits when ready.
- [ ] Automate staged deployments, migrations, smoke tests and rollback.
- [ ] Verify monitoring, alert delivery, log retention, backup restoration and disaster recovery.

## Deferred beyond the MVP

These items are explicitly outside the initial release. Revisit scope before scheduling them.

- [ ] Live proctoring and webcam monitoring.
- [ ] Native mobile applications and real-time collaborative exams.
- [ ] Educator and institution accounts and workflows.
- [ ] Public question bank, marketplace and licensed external question sources.
- [ ] Arbitrary-script handwriting recognition and complex diagram grading.
- [ ] High-stakes or certification-grade assessment guarantees.
