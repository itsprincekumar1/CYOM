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
