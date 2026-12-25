# Create Your Own Mock (CYOM)

CYOM is a planned web app for students who want to turn past exam papers and study materials into timed practice tests. Students will be able to check extracted questions, build a mock exam, and trace each question back to the material they uploaded.

**Project status — Student accounts and workspaces.** Register, sign in, and organize private workspaces locally. Uploads, exams, and scoring are still planned.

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
python -m cyom.migrate
python -m uvicorn cyom.api:app --reload
```

Open [API docs](http://127.0.0.1:8000/docs). [Health](http://127.0.0.1:8000/health) checks the API process. [Readiness](http://127.0.0.1:8000/ready) also checks PostgreSQL and Redis and returns HTTP 503 if either is unavailable. Override `DATABASE_URL` and `REDIS_URL` in the backend environment to use other services.

### 3. Start the worker

In another terminal, change to `backend`, activate the same virtual environment, and run:

```sh
python -m celery -A cyom.worker:app worker --pool=solo --loglevel=INFO
```

The worker shares the API configuration and registers a diagnostic task called `cyom.ping`. Document processing is still planned.

### 4. Start the web app

```sh
cd apps/web
npm ci
npm run dev
```

Visit [localhost:3000](http://localhost:3000). Choose **Create an account** to start. Next.js proxies `/api/*` to FastAPI. Set `API_URL` before development or build to override `http://127.0.0.1:8000`.

### Accounts and workspaces

Run `python -m cyom.migrate` in the activated backend environment against the intended PostgreSQL database before first use, including for existing development volumes. The initial schema can be applied repeatedly.

- Registration creates a student account and a private **My workspace**. Switch workspaces by selecting a name. Selection resets to the oldest workspace on reload. Deletion is permanent and each account must retain one workspace.
- FastAPI exposes `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, and `POST /auth/logout`. Use `GET/POST /workspaces` and `GET/PATCH/DELETE /workspaces/{id}` for owner-only access. Mutations require the configured Origin and `X-CYOM: 1`.
- Passwords use Argon2id and must contain 15–128 characters. PostgreSQL stores a digest of each session token. The HttpOnly cookie expires after 24 hours. Signing out revokes the current session. Registration and login share a ten-attempt limit per email per ten minutes, reset on successful login.
- Set the backend variable `WEB_ORIGIN` to the exact browser origin (default `http://localhost:3000`). Use an HTTPS origin outside local development to enable Secure cookies. Keep database credentials outside Git. Email verification, account recovery, and deployment-level traffic controls remain future work.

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
