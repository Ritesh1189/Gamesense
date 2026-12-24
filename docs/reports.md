# GameSense assessment report

A student (or their teacher) can create a **six-page PDF report** from the games the student has finished. It is made
only from saved gameplay records: nothing in it is typed in, estimated or sampled.

## The six pages

| Page | Content |
|---|---|
| 1 Cover | GameSense logo, title, student name, ID, class, division, school, roll number, board, assessment date, report ID and the games assessed |
| 2 Quick summary | Games completed (of 4), levels/scenarios/rounds completed, average accuracy (without hints), average response time, overall progress bar, streams explored, a "how to read your results" guide and a one-line description of each game played |
| 3 Game-wise performance | One card per **finished** game: completed activities, difficulty reached, finished sessions, accuracy, response time, hints used, improvement since the previous attempt, five key measures with score bars, and a plain-language summary |
| 4 Skill analysis and question review | Every measured skill (bars grouped by stream) and a radar of the top skills; "Not enough data yet" for the rest; examples of real decisions the student made, marked Correct / Partly / Needs work, each with a short learning note |
| 5 Strengths and career exploration | Strong areas (70+) and developing areas, the top 3-5 careers with exploration match, reasons, strengths shown and skills not yet measured, the student's recorded interests, and exploration activities |
| 6 Improvement plan and verification | A practice plan for the skills with most room to grow, teacher comment, space for parent/teacher notes, methodology, limitations, and the verification block (QR code, report ID, generated date, status, verification code, data fingerprint) |

## Rules the report follows

* **No fabricated scores.** A skill or measure without enough evidence prints "Not enough data". A report cannot be made until at
  least one game session has been **finished**.
* **Only games the student finished appear.** A game that was started but not finished is mentioned as "not included" and none of its data is shown.
* **Hints are disclosed.** For Test Tube Color Sorter the report shows hints used and marks accuracy "(with hints)". Hint-assisted accuracy is
  left out of the overall average.
* **Careers are exploratory.** Page 5 repeats that matches are ideas, not aptitude scores, and that no stream limits options.
* **Always six pages.** Each page's content is fitted to its page, so a report never spills onto a seventh page.

## Where the numbers come from

| Report item | Saved record |
|---|---|
| Student details | `students`, `classes`, `divisions`, `schools` |
| Activities completed, difficulty reached | `game_attempts` (verified by replaying the moves) |
| Key measures and scores | `game_parameter_results` (scoring version `v1`) |
| Improvement since the previous attempt | `game_parameter_results` (raw values) of the previous and latest finished session |
| Response time, hints, decision examples | `gameplay_events` of the latest finished session |
| Skills | `skill_scores` |
| Careers and reasons | `career_recommendations` |
| Interests | `student_interests` |

The data is copied into a **snapshot** (JSON) stored with the report (`student_reports.snapshot`). The PDF is rendered from the snapshot, so a lost
file is rebuilt exactly as it was issued, and later changes to scoring rules do not rewrite old reports.

## Access and privacy

* A **student** can create, view and download only their own reports.
* A **teacher** can create, view, download and list reports only for students in their assigned classes, and can add a **teacher comment**
  (up to 1000 characters) when creating a report. Students cannot add one.
* An **admin** can do all of the above for any student.
* Anyone else receives "not found" (never "forbidden"), so report codes cannot be probed.
* PDFs are stored in a private folder (`backend/storage/reports`, in `.gitignore`) and are only sent by the authorised download endpoint, with
  `Cache-Control: no-store`. There is no public link to a PDF.
* Every generate / view / download is written to `report_history` (who and when). When a teacher or admin creates a report, the student gets a notification record.
* Text typed by students and teachers (names, comments) is always printed as plain text, never interpreted as markup, so a name like
  `<img src=...>` cannot make the PDF read a file.
* Names in Devanagari and other scripts print correctly when a suitable system font exists (Windows: Nirmala UI; Linux: Noto/DejaVu). Fonts come from
  the operating system and are not bundled. Without one, unsupported letters print as `?` and the report still generates.

## Verification

Page 6 carries a QR code, a **verification code** (like `GS-SWR8-8UCN-YFA7`) and a **data fingerprint** (SHA-256 of the report data).
The QR opens `/verify/<code>` on the website, which calls the public endpoint `GET /api/reports/verify/<code>`. That page shows only: valid or not,
the issue date, the issuer and the first 24 characters of the fingerprint. It shows no student information. If the stored data no longer matches its
fingerprint it says so and tells the reader not to rely on the report. The fingerprint on the page lets anyone compare a printed copy with the issued one.

Set `PUBLIC_BASE_URL` (see `.env.example`) to the real website address when you deploy, so printed QR codes point to the right place.

## API

| Method and path | Who | Purpose |
|---|---|---|
| `POST /api/reports/generate/<studentId>` | student (own), teacher (assigned), admin | Create a report. Optional body `{"teacher_comment": "..."}` for teachers. 409 if no game is finished. Limited to 20 per hour. |
| `GET /api/reports/<reportId>` | same | Report details (no PDF) |
| `GET /api/reports/<reportId>/download` | same | The PDF |
| `GET /api/students/reports` | student | My reports, newest first |
| `GET /api/teachers/reports[?student_id=...]` | teacher | Reports of my students |
| `GET /api/reports/verify/<code>` | public | Genuine / altered / unknown, no student data |

## Limits

* There is no teacher or admin screen for reports yet (the API works and is tested); students use **My profile > My report**.
* Admin-editable report templates are not built; wording lives in `backend/app/reports/content.py`.
* The improvement plan, career activities and "how to read" text are general guidance written for all students, not personalised advice.
* Report quality depends on the evidence: a student who finished a single level gets a report with mostly "Not enough data".
* The PDF opens in any viewer, but accessibility tagging for screen readers (PDF/UA) is not implemented.
