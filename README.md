# CYOM student redevelopment

This branch is under development. Start with the [student specification](STUDENT.md) and [release checklist](IMPLEMENTATION_CHECKLIST.md). The older workspace walkthrough below describes the legacy implementation.

# Create Your Own Mock (CYOM)

CYOM is a planned web app for students who want to turn past exam papers and study materials into timed practice tests. Students will be able to check extracted questions, build a mock exam, and trace each question back to the material they uploaded.

**Project status — Private document processing.** Students can create workspaces and projects, upload PDFs and DOCX files, and review extracted text and numbered questions after malware scanning and local English OCR. See the [implementation checklist](IMPLEMENTATION_CHECKLIST.md).

[Product and engineering plan](Create-Your-Own-Mock-Plan.md) · [AWS setup guide](AWS-Before-Development-Guide.md) · [Development roadmap](#development-roadmap)

## Local development

Use Node.js 22, Python 3.13, and Docker Compose v2. No AWS account or AI provider key is needed. Run each service in its own terminal, starting from the repository root.

### 1. Start PostgreSQL and Redis

```sh
docker compose up -d --wait
```

Compose binds both services to localhost. The database uses disposable development credentials. The [initialization script](infra/init.sql) enables pgvector on first startup. Use `docker compose down` to stop the services and retain the database volume.

### 2. Install the backend and run FastAPI

```sh
cd backend
python -m venv .venv
# PowerShell
.venv/Scripts/Activate.ps1
# On macOS or Linux use: source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
python -m cyom.migrate
python -m uvicorn cyom.api:app --reload
```

Open [API docs](http://127.0.0.1:8000/docs). [Health](http://127.0.0.1:8000/health) checks the API process. [Readiness](http://127.0.0.1:8000/ready) also checks PostgreSQL and Redis and returns HTTP 503 if either is unavailable. Override `DATABASE_URL` and `REDIS_URL` in the backend environment to use other services.

### 3. Start the worker

In another terminal, change to `backend`, activate the same virtual environment, and run:

```sh
python -m cyom.processor
```

Use the same database and storage key as the API. Apply migrations before starting either service. The worker polls PostgreSQL every two seconds. Existing uploads enter the queue on migration. Celery is optional for the diagnostic task and does not process these jobs.

On Windows, keep an active AMSI antivirus provider such as Microsoft Defender. Other hosts require `clamscan` on PATH with current ClamAV signatures. Check your provider’s data sharing settings before processing private documents.

### 4. Start the web app

```sh
cd apps/web
npm ci
npm run dev
```

Visit [localhost:3000](http://localhost:3000). Choose **Create an account** to start. Next.js proxies `/api/*` to FastAPI. Set `API_URL` before development or build to override `http://127.0.0.1:8000`.

### Accounts and workspaces

Run `python -m cyom.migrate` in the activated backend environment against the intended PostgreSQL database before first use, including for existing development volumes. Numbered SQL migrations run once in order. Append new scripts without editing applied ones. Production starts without demo data. For local data, register a student and create a project from the workspace dashboard. Tests seed disposable schemas through fixtures and API calls.

- Registration creates a student account and a private **My workspace**. Switch workspaces by selecting a name. Selection resets to the oldest workspace on reload. Deletion is permanent and each account must retain one workspace.
- FastAPI exposes `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, and `POST /auth/logout`. Use `GET/POST /workspaces` and `GET/PATCH/DELETE /workspaces/{id}` for owner-only access. Mutations require the configured Origin and `X-CYOM: 1`.
- Passwords use Argon2id and must contain 15–128 characters. PostgreSQL stores a digest of each session token. The HttpOnly cookie expires after 24 hours. Signing out revokes the current session. Registration and login share a ten-attempt limit per email per ten minutes, reset on successful login.
- Set the backend variable `WEB_ORIGIN` to the exact browser origin (default `http://localhost:3000`). Use an HTTPS origin outside local development to enable Secure cookies. Keep database credentials outside Git. Email verification, account recovery, and deployment-level traffic controls remain future work.

### Private project documents

Open **Private documents** under a project, select one or more PDF or DOCX files, and choose **Upload files**. The web app sends files individually, with a provisional 8 MiB limit per file. A failed file does not undo other uploads. Repeating the same content in a project returns the existing document. Deleting a workspace permanently deletes its projects and documents.

The local API encrypts original file bytes with Fernet before storing them in PostgreSQL. Filenames and metadata are stored separately in plain text. Downloads require an owner session and a signed ticket valid for 60 seconds. Tickets are sent in a request header.

The API uses `CYOM_STORAGE_KEY` if supplied. Otherwise it creates `~/.cyom/storage.key` under the server user's home directory on first use. **Back up the key separately from the database.** Losing or replacing it makes previous uploads unreadable. Use a shared, secret-managed Fernet key for multiple API instances. Never commit it.

Open **Private documents** to follow each file. Originals stay inaccessible while queued, scanning or extracting. A scanner detection quarantines the upload. Scanner errors block access. Scans time out after 65 seconds, OCR after 40 seconds per image, and extraction after 10 minutes per document. Jobs retry up to three total attempts. After that, choose **Retry processing** to resume from the last successful scan. Quarantined files cannot be retried from the dashboard.

**Review text and questions** shows text and draft questions by PDF page or DOCX section. Both are encrypted at rest. DOCX sections follow explicit page breaks, not printed pagination. The worker handles at most 500 pages or sections and two million characters per document. Run `npm ci` in `backend` as well as `apps/web`. The processor uses PDFium and Tesseract.js with locally installed English language data. No cloud OCR credentials are required. Migration 005 queues previously processed documents for automatic reprocessing.

Image-only PDF pages, pages with a short header and an image, and embedded DOCX raster images are candidates for OCR. Confidence is a recognition score, not a measure of answer correctness. Low scores and unreadable pages are flagged. Standalone image uploads, handwriting, multilingual recognition, complex layouts and equation reconstruction are outside this implementation.

The [parser](backend/cyom/questions.py) recognizes numbered prompts, uppercase choices, lowercase subparts, trailing marks and inline or separate answer keys. For example:

```text
1. Which number is even? [2 marks]
(A) 1
(B) 2
Answer key: 1-B
```

Open a project's private documents and choose **Review text and questions**. Check the page and line for each draft. Unnumbered prompts or unconventional layouts may be missed. Choose **Review and correct** to compare a question with the extracted source text. The highlighted line is the original starting line. On mobile the source appears above the editor.

Edit the number, section, prompt, options, subparts, marks or answer key. **Save draft** leaves the question open for review. **Save and confirm** records approval. Editing a confirmed question and saving a draft reopens it. **Restore original extraction in editor** fills the form with the original values without saving. Cancel discards unsaved changes.

Each save appends an encrypted revision. The document, page or DOCX section, starting line and original extraction remain unchanged. If another tab saves first, reopen the review to load the latest revision. The worker runs locally without OS sandboxing, so use trusted test files during development.

### Selective reprocessing

Stop the previous worker before applying migration 007, then restart the API and worker. Under **Review text and questions**, select PDF pages or DOCX sections and choose **Reprocess selected**. Reopen the review after processing finishes. The worker uses the stored original without another upload.

Only machine drafts starting in the selected material are replaced. Save any corrections first. Reviewed questions keep their identifiers, revision history and confirmation status. Open the editor to see the original source snapshot alongside the saved question. The main preview shows the latest extraction.

The worker uses surrounding text for context. Select the starting page of a question as well as any continuation or answer-key pages you want to refresh. Matching uses the original question number and section on that page, then exact prompt text. If both change, check for an extra draft. Review saves pause during processing. A failed run leaves the previous results intact.

### Project question bank

Open **Private documents → Question bank** to search prompts, options and subparts. Combine subject, topic, chapter, format and difficulty filters, or select **Show duplicates only**. Expand a group and choose **Review source** to locate a copy. Use **Review and correct** to tag it, then save a draft or confirm. Tags are encrypted in that copy’s revision. Options suggest MCQ and subparts suggest Multipart. Other tags are assigned manually. Reopen the bank to refresh the results.

The [matching rules](backend/cyom/bank.py) group equal prompts with the same ordered subpart text and the same set of option texts, including repeated options. Whitespace and Unicode composition are normalized. Case, symbols, numbers and units are preserved. Question numbering, option order, marks, answers and tags do not affect grouping. Confirmed copies appear first. Each source retains its own answer, tags and review history. A group is shown when a single copy meets all active filters.

Grouping is computed per project on read. It preserves originals and does not detect paraphrases or compare diagrams. Check source context before treating matches as interchangeable.

### Checks

- From `backend` with the virtual environment active, run `python -m pytest`. Set `TEST_DATABASE_URL` to a dedicated PostgreSQL test database with schema creation privileges to include the account and isolation tests. They create and remove a temporary schema. Without this variable the database tests are skipped.
- From `apps/web`, run `npm run typecheck` and `npm run build`.

## How a practice session will work

Imagine a student preparing for a physics exam with three past papers. They want a 45-minute test focused on mechanics. The planned workflow lets them choose whether to revisit familiar questions or try variations.

1. **Upload and review.** Add PDFs, Word documents, or images. Review the extracted questions alongside their sources and correct any transcription errors.
2. **Build the test.** Start with settings inferred from the papers or choose the topics, difficulty, duration, question count, and question types. Preview the test before starting.
3. **Take the exam.** Answer on screen or upload an answer sheet as a PDF or image. The timer should survive a page refresh, and the exam should submit automatically when time runs out.
4. **Review the results.** Check recognized answers before grading, then see the score, correct answers, and a breakdown by topic.

### Where questions come from

| Mode | What the student gets |
| --- | --- |
| Source only | Questions extracted directly from the uploaded material. |
| Related questions | Clearly labeled AI-generated variations based on the student's uploaded papers, with links back to their sources for review. |

The MVP will use the student's own materials. An external question bank is outside its scope.

## Who the MVP is for

The first release targets individual students preparing for CBSE, ICSE, and state board exams through Class 12, as well as NEET and IIT-JEE. The web interface is planned for desktop and mobile browsers. Specific language and state board coverage is still being defined.

The scoring plan covers multiple-choice and numerical answers. The policy for AI-assisted grading of written responses is still open. Educator accounts, live proctoring, and native mobile apps are deferred.

## Proposed architecture

The plan recommends a single backend organized into modules, with a separate worker for time-consuming tasks such as document extraction, optical character recognition (OCR), and question generation.

| Component | Proposed technology | Responsibility |
| --- | --- | --- |
| Web client | Next.js and TypeScript | Document review, exam setup, timed attempts, and results |
| API | FastAPI and Pydantic | Workspace access, exam rules, submission, and scoring |
| Background jobs | Celery and Redis | Queue and retry document processing and generation jobs |
| Database | PostgreSQL and pgvector | Store questions, source references, attempts, and scores, and support similarity search |
| File storage | Amazon S3 | Store original documents and answer sheets privately |

The design calls for workspace access checks on every document, exam, and attempt. File access will use short-lived signed URLs. The server will enforce exam deadlines and preserve a snapshot of each submitted attempt.

## Preparing for development

Start with the [product plan](Create-Your-Own-Mock-Plan.md) for the workflow, data models, API areas, and acceptance criteria. The [AWS guide](AWS-Before-Development-Guide.md) covers account preparation and cost controls. No AWS account is needed to review these documents.

For early development, the guide recommends running PostgreSQL and Redis locally with Docker. If preparing an AWS account, secure the root account with MFA, configure IAM Identity Center, set billing alerts, choose a region, and enable foundational logging. Leave managed services such as RDS, ECS, and ElastiCache until there is application code to deploy.

## Development roadmap

1. **Foundation** — Establish the database schema, user workspaces, and private file uploads.
2. **Question extraction** — Build the OCR worker and an editor for reviewing questions against their sources.
3. **Mock generation** — Implement source-only tests first, followed by optional related questions.
4. **Exam delivery** — Add timed attempts, autosave, automatic submission, and answer-sheet review.
5. **Scoring and beta** — Deliver topic-level results, verify account isolation and recovery from failures, and test with students.

See the [MVP acceptance criteria](Create-Your-Own-Mock-Plan.md#11-mvp-acceptance-criteria) for the checks that will determine release readiness.

