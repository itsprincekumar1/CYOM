# CYOM student specification

Indian students in classes 6–12 can take an approved paper or build one from up to 20 PDF or DOCX files of 20 MiB each. Support CBSE, ICSE/ISC, Bihar, UP and MP. English, Hindi, Urdu, Sanskrit and Punjabi are target languages. No administrator portal, payments, training on uploads or sharing across students.

Next.js presents a mobile dashboard. FastAPI owns sessions, consent, academic profiles and exam state. PostgreSQL links private subject collections to existing storage through ownership checks. Never expose raw OCR or workspace controls. Preserve historical data during migration.

Scan before parsing. Prefer deterministic extraction, then OCR and model fallback. Keep wording, context, subparts, equations and essential visuals. Split alternatives, discard solutions, flag unusable diagrams and reject subject mismatches. Deduplicate after extraction, retaining frequency. Generate within board sections and marks, shuffle options, scale duration and remove originals after successful generation. No generated filler. Review predefined content in source control.

Students write on paper. A server deadline survives reloads and disconnection. No pause. End on a tab switch or third fullscreen exit. Lock questions before the separate 30-minute submission period. Accept one complete PDF. Grade asynchronously with partial credit, no negative marks and no manual overrides. Retain marks, explanations and statuses for history and retakes. Delete handwriting and sheet data after scoring. Label all scores as estimates.

Roll out behind a separate branch. Validate with permitted representative papers before claiming curriculum coverage. No live cloud deployment.

## Development configuration

Run migrations and start the API and processor as described in the README. Start both processes with the same database, storage key and environment. CYOM_LOCAL_MAIL=1 writes local development verification messages to ~/.cyom/mail on HTTP only. Never use that option in production.

The reviewed library reads backend/cyom/catalog.json. Leave it empty until approved papers are available. Each entry requires an id, title, board, grade, subject, minutes, type, difficulty, syllabus, approved boolean and questions list. Include section, text, positive marks, options and subparts on each question. Options and subparts use label and text. Do not include solutions or student material.

The optional grader requires CYOM_VISION_URL (full HTTPS chat completions endpoint), CYOM_VISION_MODEL and CYOM_VISION_KEY on both API and processor. Use a provider approved for private student data with image and JSON support. No provider is enabled by default. Each evaluation sends the questions, academic context and rendered handwritten pages twice for a consistency check. Sheet limit is 30 pages and 20 MiB. Disagreements are excluded. Three failed attempts end processing and remove the stored sheet. The two calls use the same model and may share errors. Validate against permitted examples before enabling. No production AI or school accuracy claims.

For browser testing use node tests/student.cjs from apps/web with the development mail outbox enabled. Set CHROME_CHANNEL=chrome to use installed Chrome. The legacy journey targets the retired interface. Backend tests use isolated PostgreSQL schemas through TEST_DATABASE_URL. See the checklist for unsupported flows. Browser visibility signals are fallible and cannot prove misconduct.

### Local evidence

Run CYOM_TEST_SCAN=1 with the student browser test for the extended synthetic two-PDF journey. It exercises extraction, generation, timed writing, review markers, rough work, calculator, early submission, refresh and PDF assembly. The browser intercepts the final upload using synthetic screenshots. The PostgreSQL tests separately exercise the real submission route with a fake scanner and fake model responses. A working external grader and real device testing are still required.

Timing currently uses 2.25 minutes per mark capped at 180 minutes, with a provisional target near 40 questions. This does not establish conformance with a board pattern. Custom Mathematics, Physics, Chemistry and Accountancy papers enable arithmetic. Reviewed catalog entries opt in using the calculator flag. Subject matching uses headings and a limited vocabulary. For now only use disposable copies of papers. The generated collection may omit unrecognized material when source files are purged.

### Optional sign-in

Use a separate random CYOM_OIDC_SESSION_KEY (at least 32 characters) on the API. For Google set CYOM_GOOGLE_CLIENT_ID and CYOM_GOOGLE_CLIENT_SECRET. For mobile set CYOM_PHONE_CLIENT_ID, CYOM_PHONE_CLIENT_SECRET and CYOM_PHONE_ISSUER to a trusted HTTPS OpenID Connect issuer with mandatory SMS OTP. The issuer must return a verified phone_number claim in its signed ID token. Register WEB_ORIGIN/api/auth/provider/google/callback and WEB_ORIGIN/api/auth/provider/phone/callback respectively. Keep all secrets in the server environment.

New identities receive private accounts. Email collisions require the original login, with no automatic linking. Phone sign-in uses a random internal alias. Export and account deletion accept an empty password for five minutes after a provider sign-in. Use a test tenant to verify callbacks before enabling public sign-in. The test suite mocks the provider response.
