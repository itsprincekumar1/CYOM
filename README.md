# Create Your Own Mock (CYOM)

CYOM is a planned web app for students who want to turn past exam papers and study materials into timed practice tests. Students will be able to check extracted questions, build a mock exam, and trace each question back to the material they uploaded.

**Project status — Planning.** The MVP scope is approved. This repository contains the product plan and AWS preparation guide. There is no runnable application yet.

[Product and engineering plan](Create-Your-Own-Mock-Plan.md) · [AWS setup guide](AWS-Before-Development-Guide.md) · [Development roadmap](#development-roadmap)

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
