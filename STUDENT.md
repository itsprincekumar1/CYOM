# CYOM student specification

Indian students in classes 6–12 can take an approved paper or build one from up to 20 PDF or DOCX files of 20 MiB each. Support CBSE, ICSE/ISC, Bihar, UP and MP. English, Hindi, Urdu, Sanskrit and Punjabi are target languages. No administrator portal, payments, training on uploads or sharing across students.

Next.js presents a mobile dashboard. FastAPI owns sessions, consent, academic profiles and exam state. PostgreSQL links private subject collections to existing storage through ownership checks. Never expose raw OCR or workspace controls. Preserve historical data during migration.

Scan before parsing. Prefer deterministic extraction, then OCR and model fallback. Keep wording, context, subparts, equations and essential visuals. Split alternatives, discard solutions, flag unusable diagrams and reject subject mismatches. Deduplicate after extraction, retaining frequency. Generate within board sections and marks, shuffle options, scale duration and remove originals after successful generation. No generated filler. Review predefined content in source control.

Students write on paper. A server deadline survives reloads and disconnection. No pause. End on a tab switch or third fullscreen exit. Lock questions before the separate 30-minute submission period. Accept one complete PDF. Grade asynchronously with partial credit, no negative marks and no manual overrides. Retain marks, explanations and statuses for history and retakes. Delete handwriting and sheet data after scoring. Label all scores as estimates.

Roll out behind a separate branch. Validate with permitted representative papers before claiming curriculum coverage. No live cloud deployment.

## Development configuration

### CBSE Class X regression checks

Download Mathematics Standard (041) and Science (086) from the [2026–27 CBSE sample papers](https://cbseacademic.nic.in/sqp_classx_2026-27.html). Keep the original filenames and set `CYOM_CBSE_DIR` to the local directory. Keep these PDFs and marking schemes outside Git. The schemes are used to check synthetic submissions independently and are never sent to the grader.

* Run `python -m pytest -q tests/test_cbse.py` in backend. The two file tests skip when the directory is unset.
* In the local Chrome grading check below, set `CYOM_SUBJECT` to `Mathematics` and then `Science`. Use a development instance with local mail and Ollama. Each run submits one typeset response for the original first question under its shuffled number. Check that the result gives one mark out of 80 and leaves all other answers blank. The test deletes the disposable account on success.

The parser recognizes these specific layouts by their title, page geometry, question numbers and totals. It keeps the question body as a zoomable crop to preserve formulas and diagrams. Embedded choices retain their order. Assertion/reason choices are separate and can shuffle. Numbered alternatives share a slot. For unnumbered OR branches the parser keeps the first branch. This check does not establish accuracy for other PDFs, fully answered scripts, handwriting or diagrams in student submissions.

For the existing Windows installation run `./Start-Cyom.ps1` from the repository in PowerShell. Use `-Build` after frontend changes or `-Restart` after backend changes. This uses the existing PostgreSQL cluster and Windows user credentials in `%LOCALAPPDATA%\CYOM` (data, pass.dpapi, optional google-local.dpapi, gmail.dpapi and smtp-user.txt). It leaves the system PostgreSQL instance alone. The script checks the web server and proxy, API liveness and worker process. The separate staging readiness check also requires Redis.

Use `-LocalMail` for browser fixtures. Restart only between attempts. Never commit local credentials.

### Windows AI profiles

Install the official Windows Ollama standalone package under `D:\CYOM-AI` or pass `-OllamaHome` with another folder. Start Ollama on loopback with `OLLAMA_MODELS` pointing to the models subfolder and `OLLAMA_NO_CLOUD=1`, then run `ollama.exe pull gemma3:4b`. The launcher checks the installed model before restarting CYOM.

| Command | Effect |
| --- | --- |
| `./Start-Cyom.ps1 -Provider ollama` | Start local Gemma 3 for source-line fallback, question reports and two-pass grading. Similarity uses local rules. |
| `./Start-Cyom.ps1 -Provider off` | Disable model calls and answer submission. |
| `./Start-Cyom.ps1 -Provider openai` | Explicitly enable paid requests with the private Use-CyomOpenAI.ps1 and encrypted key. The older -EnableAI flag is equivalent. |

The optional empty file `%LOCALAPPDATA%\CYOM\local-ai.enabled` selects Ollama for new processes by default. Otherwise new processes default to off. Use an explicit profile to switch running services. Existing processes retain their settings until restarted. Pending evaluations use the active provider, so check the queue and data permissions before switching to a cloud provider.

For a synthetic Chrome check, start with `-Provider ollama -LocalMail`. In apps/web set `$env:CHROME_CHANNEL='chrome'` and `$env:CYOM_TEST_GRADE='1'`, then run `node tests/student.cjs`. This submits generated PDFs, checks three graded items and deletes the temporary account on success. Restart with `-Provider ollama` to restore configured mail delivery. Local estimates require separate validation against marked handwriting. Large papers may exceed the model context or timeout.

Run migrations and start the API and processor as described in the README. Start both processes with the same database, storage key and environment. CYOM_LOCAL_MAIL=1 writes local development verification messages to ~/.cyom/mail on HTTP only. Never use that option in production.

The reviewed library reads backend/cyom/catalog.json. Leave it empty until approved papers are available. Review the original short practice sets in backend/cyom/catalog.drafts.json for accuracy, age suitability and coverage. After human approval, move each reviewed record into catalog.json with approved set to true, update the draft test and rerun the catalog and browser tests. Short practice sets are not board templates. Each entry requires an id, title, board, grade, subject, minutes, type, difficulty, syllabus, approved boolean and questions list. Include section, text, positive marks, options and subparts on each question. Options and subparts use label and text. Do not include solutions or student material.

The optional grader requires CYOM_VISION_URL (full HTTPS chat completions endpoint), CYOM_VISION_MODEL and CYOM_VISION_KEY on both API and processor. Use a provider approved for private student data with image and JSON support. No provider is enabled by default. Each evaluation sends the questions, academic context and rendered handwritten pages twice for a consistency check. Sheet limit is 30 pages and 20 MiB. Disagreements are excluded. Provider errors pause new grading submissions for 15 minutes. The worker retries pending sheets at increasing intervals and the expiry sweep deletes outstanding sheets 24 hours after writing finishes. Results shows the retry schedule and retention deadline. The two calls use the same model and may share errors. Validate against permitted examples before enabling. No production AI or school accuracy claims.

For browser testing use node tests/student.cjs from apps/web with the development mail outbox enabled. Set CHROME_CHANNEL=chrome to use installed Chrome. The legacy journey targets the retired interface. Backend tests use isolated PostgreSQL schemas through TEST_DATABASE_URL. See the checklist for unsupported flows. Browser visibility signals are fallible and cannot prove misconduct.

### Local evidence

Run CYOM_TEST_SCAN=1 with the student browser test for the extended synthetic two-PDF journey. It exercises extraction, generation, timed writing, review markers, rough work, calculator, early submission, refresh and PDF assembly. The browser intercepts the final upload using synthetic screenshots. The PostgreSQL tests separately exercise the real submission route with a fake scanner and fake model responses. A working external grader and real device testing are still required.

Timing currently uses 2.25 minutes per mark capped at 180 minutes, with a provisional target near 40 questions. This does not establish conformance with a board pattern. Custom Mathematics, Physics, Chemistry and Accountancy papers enable arithmetic. Reviewed catalog entries opt in using the calculator flag. Subject matching uses headings and a limited vocabulary. For now only use disposable copies of papers. The generated collection may omit unrecognized material when source files are purged.

### Optional sign-in

Use a separate random CYOM_OIDC_SESSION_KEY (at least 32 characters) on the API. For Google set CYOM_GOOGLE_CLIENT_ID and CYOM_GOOGLE_CLIENT_SECRET. For mobile set CYOM_PHONE_CLIENT_ID, CYOM_PHONE_CLIENT_SECRET and CYOM_PHONE_ISSUER to a trusted HTTPS OpenID Connect issuer with mandatory SMS OTP. The issuer must return a verified phone_number claim in its signed ID token. Register WEB_ORIGIN/api/auth/provider/google/callback and WEB_ORIGIN/api/auth/provider/phone/callback respectively. Keep all secrets in the server environment.

New identities receive private accounts. Email collisions require the original login. In Settings, verified password users can re-enter their password and connect a Google identity with a matching verified email. Each link request expires after five minutes and is bound to the initiating session. Phone sign-in uses a random internal alias. Export and account deletion accept an empty password for five minutes after a provider sign-in. Use a test tenant to verify callbacks before enabling public sign-in. The test suite mocks the provider response.

### Optional matching and board templates

Question matching first normalizes numbers and common paraphrases locally. Setting all of CYOM_EMBEDDING_URL (full HTTPS embeddings endpoint), CYOM_EMBEDDING_MODEL and CYOM_EMBEDDING_KEY enables semantic matching for eligible prompts. This sends normalized text to the configured provider. Use only with an approved data policy. Images, multipart items and numeric or negated questions are excluded from vector comparisons. Similarity at or above 0.96 merges candidates. Calibrate on permitted samples before production use.

Set template to true on one reviewed catalog paper per board, grade and subject to use its section and mark slots for custom mocks. Missing slots reduce the duration in proportion to available marks. For CBSE Class 10 Mathematics a complete pool can also use the [2026–27 CBSE sample structure](https://cbseacademic.nic.in/sqp_classx_2026-27.html) for 38 questions in five sections and 80 marks over 180 minutes. This is a count and mark distribution check only. It does not certify syllabus, internal choices or marking schemes. Otherwise generation uses the provisional rules above. Frequently asked mocks filter the pool to questions found in at least two documents. An embedding outage leaves deterministic matching active. In the submission window, signing in on another phone invalidates the prior session and resumes the same server deadline.

### Progress and localization

Use node tests/progress.cjs from apps/web against the running development web server. It supplies ten synthetic attempts via browser routing. It covers grade display, per-question feedback, targeted retry actions, streaks, XP, the demo leaderboard, reminders, primary navigation and automated accessibility checks. CYOM estimates viewing time by sampling the visible question nearest the viewport centre each second. It cannot infer actual writing time. Practice grades use A+, A, B, C and D at 90, 80, 70, 60 and 40 percent, with E below 40 percent. These thresholds are provisional. The dashboard uses Indian calendar dates for exam countdowns.

### Extraction fallback

Only enable CYOM_AI_EXTRACTION=1 with an approved CYOM_VISION provider. When local extraction finds no questions or cannot verify the subject, the API can send filtered lines and the requested subject to that provider. The response must contain a boolean subject decision and ordered groups of existing line indexes. Invalid or overlapping indexes stop generation and preserve the uploaded batch for retry. Selection is limited to 64,000 characters per document. This is an optional provider integration, with synthetic tests only.

### Release checks

The worker reviews reports about library questions after the sitting and upload window close. It sends the reported question to the configured vision provider without student identity or answers. The private verdict appears in attempt history and cannot change a score. Three failed calls mark the review unavailable.

The second grading pass uses a separate prompt without the first score. Set `CYOM_REVIEW_MODEL` to use a different model on the same endpoint. Otherwise both passes use the primary model. Validate both passes on permitted handwritten work before relying on their estimates.

Successful grading clears the encrypted answer sheet. As a fallback, the expiry sweep clears ungraded submitted sheets 24 hours after the writing period ends and marks the attempt incomplete. Keep the API service running for scheduled cleanup.

Run python -m cyom.preflight from backend with the deployment environment loaded. It does not contact providers or reveal their values. It exits nonzero on missing configuration. Passing this check only establishes configuration presence. Complete a live test in an approved test tenant before launch.

The optional profile photo is reduced to a 160-pixel encrypted thumbnail without EXIF data. Students can remove it and retrieve it with their account export. Age bands are derived from date of birth.

Subject choices are suggestions with free entry for other subjects. The expanded CBSE choices draw on the [CBSE curriculum](https://cbseacademic.nic.in/curriculum_2027.html). For launch review use the [CISCE regulations](https://cisce.org/wp-content/uploads/2025/04/2-ISC-Syllabus-Regulations.pdf), [Bihar SCERT textbook index](https://scert.bihar.gov.in/textbooks), [UP board subject combinations](https://prereg.upmsp.edu.in/Downloads/SchoolFormClass_9th_10th.pdf) and [MP board academics](https://mpbse.nic.in/academics.html). These references do not establish permission to publish papers.

### Local OpenAI testing

On Windows, create an empty file named `openai.enabled` in `%LOCALAPPDATA%\CYOM` after configuring the private OpenAI script. This takes priority over `local-ai.enabled`. Restart with `./Start-Cyom.ps1 -Provider openai`. Use `-Provider off` or `-Provider ollama` for a single restart and remove the OpenAI marker to restore the previous default.

With OpenAI enabled, Create Mock sends rendered PDF pages to OpenAI, including printed personal information. Identical uploads may reuse a verified extraction within the same account, subject and language. GPT-5.4 mini identifies question boundaries and checks marks. CYOM crops the source pixels locally and validates totals. Verification reads the examination instructions, checks declared question and mark totals, and attaches referenced maps or diagrams to the appropriate questions. The OpenAI path does not assign marks from a subject-specific template. A failed extraction stops generation and retains encrypted page indexes and review progress with the private upload. Use **Retry failed uploads** to resume from the completed stages. Rechecking may use additional API credit. Discarding an upload also discards its progress. DOCX processing remains separate. Text selection and duplicate matching can send text, and grading can send questions and answer images. Only use authorized materials. Existing saved exams are unchanged.

The local SQLite ledger at `~/.cyom/openai-usage.sqlite3` tracks estimated standard token costs across processes for this OS user. The cumulative $2.00 allowance has no monthly reset. Ambiguous failures retain reservations. Requests may stop early to reserve space for maximum output. This guard does not cover other applications or replace provider billing controls. From backend check usage with `.venv\Scripts\python.exe -c "from cyom.budget import spent; print(spent()/1e9)"`.
