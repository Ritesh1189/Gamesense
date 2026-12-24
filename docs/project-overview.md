# GameSense: project overview for external readers

*A game-based skill discovery and career exploration platform for students in Classes 8, 9 and 10.*

This document explains what GameSense is, how it works, which technologies it uses, how its database is designed, how
results are calculated, how student data is protected, and, just as important, **what is finished and what is not**.
Every number below was measured from the project itself.

---

## 1. In one minute

Students aged about 13-16 play four short 2D games. The platform records **how** they play (the choices they make, the
mistakes, the timing), not just whether they win. It turns that behaviour into skill scores (for example *Planning*,
*Critical Thinking*, *Financial Planning*), compares the skill profile with assumed profiles of professions, and produces
a **six-page PDF report** with strengths, career ideas to explore and a practice plan.

It is an **exploration tool, not a test**. Career matches are ideas, not aptitude scores or predictions.

| At a glance | |
|---|---|
| Users | Student, Teacher, Admin (role-based access) |
| Games | 4: two Science, one Commerce, one Arts |
| Behaviours measured | 20 per game, 80 in total |
| Skills scored | 20 (7 Science, 6 Commerce, 7 Arts) |
| Professions in the matching engine | 41 |
| Database | 26 tables (relational), SQLAlchemy ORM, migration-managed |
| API | 35 REST endpoints (Flask) |
| Code | about 5,400 lines backend, 3,500 lines frontend, 3,600 lines of tests |
| Automated tests | **261 Python + 19 client tests, all passing** |

---

## 2. The problem and the idea

Traditional aptitude tests are multiple-choice, stressful and say little about *how* a student thinks. GameSense instead
lets students play, and measures behaviour that games reveal naturally:

* Does the student plan ahead or move randomly? (puzzle moves, undo patterns)
* Do they change approach after a mistake? (maths battles)
* Do they notice risk, spoilage, market news? (shop simulation)
* Do they check sources, reject fake news, and make an ethical call under time pressure? (newsroom)

A student may play **any** stream. Playing Science never closes Commerce or Arts, and the combined profile shows
strengths across streams.

---

## 3. Who uses it, and what they can do

| Role | Signs in with | Can do | Status |
|---|---|---|---|
| **Student** | Student ID + password (e.g. `DYP-STU-0001`) | Register with a class invitation code, play all four games, see skills, radar chart and career ideas, create and download a PDF report, see their report history | **Built and tested** |
| **Teacher** | Teacher ID + password (e.g. `DYP-TEA-001`) | Through the API: see their assigned students' analytics, create and download reports, add a teacher comment | **API built; dashboard screens not built** |
| **Admin** | Username + password | Through the API: register schools, create classes/divisions, create teachers, assign teachers, list students, edit scoring weights | **API built; dashboard screens not built** |

---

## 4. System architecture

```
 ┌──────────────────────────┐        ┌───────────────────────────────────────────┐
 │  Browser (React app)     │  HTTPS │  Flask REST API (Python)                  │
 │  - login / register      │ ─────► │  routes: auth, students, games, analytics,│
 │  - student dashboard     │  JSON  │          reports, admin, newsroom         │
 │  - 4 games (React+canvas)│ ◄───── │  services: game rules, scoring, reports   │
 │  - profile, charts       │        └───────┬───────────────────────┬───────────┘
 └──────────────────────────┘                │ SQLAlchemy ORM        │ files
                                             ▼                       ▼
                                  ┌────────────────────┐   ┌──────────────────────┐
                                  │ Relational database│   │ Private report folder│
                                  │ (SQLite for dev,   │   │ (PDF files, served   │
                                  │  PostgreSQL target)│   │  only after auth)    │
                                  └────────────────────┘   └──────────────────────┘
```

**Key architectural idea: the server is the referee.** The browser shows the game and gives instant feedback, but the
**server re-plays every move through its own copy of the rules** before using it for assessment. A student cannot raise
their score by sending fake results.

Code is split into clear layers (`backend/app/`):

| Folder | Responsibility |
|---|---|
| `models/` | Database tables (SQLAlchemy models) |
| `routes/`, `authentication/` | HTTP endpoints, JWT login, role checks, audit log |
| `game_engine/` | Pure game rules and solvers (no web or database code), one file per game |
| `analytics/` | Extract the 20 behaviours from the raw event log (one file per game) |
| `scoring/` | Normalise behaviours to 0-100, group into skills, apply safeguards |
| `career_matching/` | Rule-based profession matching and explanations |
| `reports/` | Report data builder, six-page PDF renderer, storage, fonts |
| `services/` | ID generation, game and profession seeding, the per-game registry |
| `validation/` | Request validation helpers |

Game logic is deliberately **separate from the assessment engine**: a game can be changed without touching scoring, and
scoring rules can change without touching a game.

---

## 5. Technology stack

### 5.1 Backend

| Technology | Version | Why it is used |
|---|---|---|
| **Python** | 3.13 | Main backend language; strong libraries for data, PDFs and testing |
| **Flask** (+ Flask-RESTful) | 3.1 / 0.3 | Lightweight, explicit web framework; easy to test and reason about |
| **SQLAlchemy** (+ Flask-SQLAlchemy) | 2.1 / 3.1 | ORM: parameterised queries (protects against SQL injection) and database portability |
| **Flask-Migrate / Alembic** | 4.1 / 1.20 | Versioned database migrations, so any machine can build the same schema |
| **Flask-JWT-Extended** | 4.7 | Signed login tokens (JWT) carrying the user's role; revocable on logout |
| **Flask-Bcrypt / bcrypt** | 1.0 / 5.1 | Password hashing; plain passwords are never stored |
| **Flask-Limiter** | 3.12 | Rate limiting (login, registration, report creation, verification) |
| **Flask-CORS** | 5.0 | Only the configured website origin may call the API |
| **ReportLab** | 4.5 | Draws the six-page PDF report, charts included |
| **qrcode + Pillow** | 8.2 / 13 | QR code on the report |
| **python-dotenv** | 1.2 | Secrets and settings come from environment variables, not code |
| **pytest, pypdf** | 8.4 / 7.3 | Automated tests; pypdf reads generated PDFs back to check their content |

### 5.2 Frontend

| Technology | Version | Why it is used |
|---|---|---|
| **React** | 19 | Component-based UI; one reusable codebase for all screens and games |
| **Vite** | 8 | Fast development server and production build |
| **Tailwind CSS** | 4 | Consistent design system with design tokens |
| **React Router** | 7 | Page routing and protected routes by role |
| **Axios** | 1.x | API client with automatic login-token header and expiry handling |
| **Chart.js + react-chartjs-2** | 4 / 6 | Skill radar chart |
| **Lucide React** | 1.x | Consistent SVG icon set |
| **Nunito + DM Sans** (self-hosted via Fontsource) | variable | Rounded, friendly typography bundled with the app (no requests to Google servers, a privacy choice for minors) |
| **HTML canvas, SVG, CSS animation** | | Game graphics: pixel-art sprites are drawn from small character grids; no image files needed |

> **Honest note:** the original specification listed Phaser.js. The package is installed, but the four games are built
> with React, canvas, SVG and CSS instead, which proved enough for these 2D games. Phaser is currently unused.

### 5.3 Database

| | |
|---|---|
| Engine | **Relational.** SQLite for local development (zero setup); **PostgreSQL** is the intended production database (driver `psycopg2` installed) |
| Access | SQLAlchemy ORM only, with no hand-written SQL strings |
| Schema management | Alembic migrations (`backend/migrations/`); `flask db check` confirms the migrations match the models, and a fresh database was built from them during testing |

> **Honest note:** every test and demonstration so far ran on SQLite. The code is written to be PostgreSQL-compatible
> (portable types, row locking for ID counters) but **has not yet been run against PostgreSQL**. That should be done on a
> copy before deployment.

### 5.4 Tooling

A Git repository (initialised; no commits made yet); PowerShell scripts (`setup.ps1`, `start.ps1`, `stop.ps1`, `test.ps1`) that set up, run
and test the whole project with one command each; oxlint for JavaScript linting; pytest and Node's built-in test runner for tests.

---

## 6. The database in detail

### 6.1 Design principles

1. **Permanent, meaningless IDs.** Student IDs look like `DYP-STU-0001` and teacher IDs like `DYP-TEA-001`. They are assigned in
   sequence per school and **never contain the name, class or division**, because those change when a student moves up a
   class. A locked counter per school guarantees no two students ever get the same number.
2. **Raw events are kept forever.** Every move, choice and timing is stored exactly as it happened. Scores are *derived*
   from this log, so if the scoring rules change, every student can be re-scored without replaying anything.
3. **Results are versioned.** Raw behaviour values are stored under version `raw-v1`; scored values under `v1`. A new rule set gets a new
   version beside the old one.
4. **Rules live in data, not code, where it matters.** Skill weights and profession profiles are database rows an admin can edit
   through the API, validated and audit-logged.
5. **The database enforces the rules too.** Unique constraints block duplicate IDs and duplicate roll numbers in a division;
   check constraints restrict classes to 8-10, boards to the allowed list, difficulty and stream names, session status, and
   require positive weights.
6. **School separation by structure.** Every student, teacher and class links to a school, and a teacher sees a student only through
   an explicit teacher-to-division assignment row.

### 6.2 The 26 tables

**A. People and school structure (8 tables)**

| Table | Purpose |
|---|---|
| `schools` | Registered schools: unique school code (e.g. `DYP`), location, education board, and the counters used to issue student and teacher IDs |
| `classes` | A grade (8-10) in a school for an academic year |
| `divisions` | A division (A, B...) of a class, with its **class invitation code** used at student registration |
| `students` | Student account: permanent ID, school, division, name, roll number, board, password hash, consent flag and time, active flag |
| `teachers` | Teacher account: permanent ID, school, name, email, password hash, active flag |
| `teacher_class_assignments` | Which teacher may see which divisions (one teacher, many divisions; many teachers per division) |
| `admin_users` | Administrator accounts |
| `token_blocklist` | Login tokens that were revoked at logout |

**B. Games and gameplay data (8 tables)**

| Table | Purpose |
|---|---|
| `games` | The four games and whether each is playable |
| `game_levels` | Levels/scenarios/editions, difficulty, and each level's full configuration as JSON (including the solver's optimal answer, kept server-side) |
| `game_questions` | *Reserved* for admin-managed question banks (not used yet) |
| `game_assignments` | *Reserved* for teacher-assigned games with deadlines (table exists; assignment screens/API not built) |
| `game_sessions` | One play session of one game by one student (in progress / completed / abandoned) |
| **`gameplay_events`** | **The telemetry log**: event type, level, selected action, response time, difficulty, client and server timestamps, and game-specific details as JSON. The most important table |
| `game_attempts` | One row per level attempt, with `completed` verified by replaying the moves |
| `game_parameter_results` | The 20 behaviour values per session, raw and 0-100 normalised, with a flag for "not enough data" |

**C. Skills and careers (6 tables)**

| Table | Purpose |
|---|---|
| `skill_categories` | The 20 skills and their admin-editable parameter weights (JSON) |
| `skill_scores` | Each student's score per skill (empty when evidence is insufficient) |
| `professions` | 41 professions |
| `profession_skill_weights` | Which skills matter for each profession, and how much |
| `career_recommendations` | Each student's top matches with the full explanation stored as JSON |
| `student_interests` | Streams explored (and, later, stated interests) |

**D. Reports and platform (4 tables)**

| Table | Purpose |
|---|---|
| `student_reports` | Issued reports: report ID, verification code, private file path, and the **data snapshot** the PDF was made from |
| `report_history` | Who generated, viewed or downloaded each report, and when |
| `notifications` | Messages for users (for example "a report was made for you"); the screen to show them is not built yet |
| `audit_logs` | Sensitive admin actions (school created, teacher created, scoring weights changed) |

### 6.3 How the tables relate

```
 schools ──< classes ──< divisions ──< students ──< game_sessions ──< gameplay_events
    │                       │   ▲            │            │
    │                       │   │            │            ├──< game_attempts
    └──< teachers ──< teacher_class_assignments            └──< game_parameter_results
                                │                                  (raw-v1 and v1 rows)
 students ──< skill_scores >── skill_categories >──< profession_skill_weights >── professions
 students ──< career_recommendations >── professions
 students ──< student_reports ──< report_history
 games ──< game_levels        (< means "one to many")
```

Relationships required by the specification all hold: a school has many teachers and students; a teacher can manage many
classes; a class has many students; a student plays many games; a session holds many events; a student has many reports;
a profession links to many skills.

### 6.4 JSON columns

Flexible game-specific data is stored as JSON inside otherwise strictly structured tables: event details, level
configurations, skill weights, career explanations and report snapshots. This keeps the schema stable while the four
very different games record very different details.

---

## 7. The four games

| Game | Stream | What the student does | Visual identity | Size |
|---|---|---|---|---|
| **Test Tube Color Sorter** | Science | Pour coloured liquids between tubes until every tube holds one colour; undo, hints, restart | Cartoon laboratory | 10 levels (easy to hard) |
| **Super Algebrawl** | Science | Lead a Boar King and squad; combine unit numbers with `+ − × ÷ x²` cards to hit each enemy's target exactly; going over costs a heart | Retro pixel-art RPG, boss battles | 9 levels, bosses every third level |
| **Bazaar Boss: Run Your Shop** | Commerce | Run a shop for 10 days from Rs 10,000: compare suppliers, buy stock, set prices and discounts, take loans, react to events, keep cash positive | Cartoon shop | 3 scenarios |
| **Newsroom Rush: Editor for a Day** | Arts | Check sources, use or reject cards, spot fake and biased information, order the story, pick a fair headline, make an ethical decision before a deadline; a tempting late tip arrives mid-round | Newspaper desk | 5 rounds in one edition |

**Cheating protection, per game.** Tube and Algebrawl moves are re-played on the server with exact solvers (breadth-first or
exhaustive search), so "optimal" is provably optimal. The shop's demand formula is deterministic and shared; its day-by-day
results are re-computed on the server. Newsroom Rush never sends the answer tags to the browser at all: source checks,
the late tip, drafts and publishing are served and timed by the server.

---

## 8. From gameplay to insight: the assessment pipeline

```
 1. Telemetry         browser sends events (moves, choices, timing) ──► gameplay_events
 2. Replay            server re-plays them through the real game rules; fake or illegal events are ignored and counted
 3. 20 behaviours     extracted per game  ──► game_parameter_results (raw values)
 4. Normalise         each behaviour becomes a 0-100 score using a documented rule  (version v1)
 5. Skills            weighted average of the related behaviours; needs ≥ 50% evidence else "Not enough data"
 6. Combine           skills from all games a student has played merge into one cross-stream profile
 7. Careers           profile compared with 41 profession profiles ──► top 3-5 with reasons
 8. Report            snapshot of all of the above ──► six-page PDF
```

**Normalisation uses several kinds of rule**: ratios (already 0-100), "lower is better", difficulty-dependent values
(compared with what a level required), and **time bands**. Faster is *not* assumed better: both rushing and being slow lose
marks.

**Safeguards against misleading scores**

* A behaviour without enough evidence is shown as **"Not enough data"**, never as an invented number.
* **Difficulty cap:** a perfect game on easy levels cannot score above 70 (medium 85, hard 100).
* **Hint penalty:** reasoning skills are reduced when hints were used; the report also discloses hints and keeps hint-assisted
  accuracy out of the overall average.
* **Pauses:** time away from the browser tab, and any single response over 120 seconds, is not counted as thinking time.
* **Playing one game never penalises a skill** that two games feed: the evidence requirement counts only games actually played.
* Unfinished sessions are never scored as completed; a finished level must be reproduced by replaying the student's own moves.

**Career matching** is rule-based and explainable: `match = Σ(weight × skill score) ÷ Σ(weights)` over the profession's skills
that were actually measured, and only when at least half of a profession's weight is measured. Each suggestion lists the skills that
contributed, strengths shown, and skills still unmeasured. It is labelled an *exploration match*.

All thresholds and weights are documented in `docs/scoring.md`, and skill and profession weights can be edited by an admin
without changing code.

---

## 9. The report

A student creates it from **My profile → My report**. It has six fixed pages:

1. Cover (identity, report ID, games assessed)
2. Quick summary (games completed, accuracy, response time, progress, streams explored, how to read results)
3. Game-wise performance (one card per **finished** game, with hints and improvement since the previous attempt)
4. Skill analysis and real decisions the student made, marked Correct / Partly / Needs work with learning notes
5. Strengths, developing areas and the top career ideas with reasons and exploration activities
6. Improvement plan, teacher comment, methodology, limitations, and verification (QR code, verification code, data fingerprint)

It is built **only from saved records** (no sample or estimated values), shows nothing for games not finished, and is made
from a stored snapshot, so a lost PDF can be rebuilt exactly. Scanning the QR opens a public page that confirms the report
is genuine and shows **no student information**; a SHA-256 "data fingerprint" detects altered records. Details: `docs/reports.md`.

---

## 10. Security and student privacy

| Area | What is implemented |
|---|---|
| Passwords | bcrypt hashes only; minimum 8 characters with letters and digits |
| Login | JWT tokens that expire after 60 minutes, carry the role, and are revoked on logout; the same error for "unknown ID" and "wrong password" so IDs cannot be discovered |
| Access control | Enforced **on the server** for every request, not only in the website. Students see only themselves; teachers only students in their assigned classes; unauthorised lookups return "not found" |
| School separation | School links on every record; teacher access only through explicit assignment |
| Input safety | Every request validated; ORM parameterised queries; student-typed text printed in reports as plain text, never as markup |
| Abuse limits | Rate limits: 10 logins/min, 20 registrations/hour, 20 reports/hour, 30 verifications/min |
| Secrets | Environment variables only; the setup script generates random 64-hex-character secrets |
| Data minimisation | Only what is needed: name, roll number, class, school, board. No phone, address or photo. Optional date of birth and guardian contact fields exist but are unused |
| Consent | Registration requires a consent confirmation; consent and its time are stored |
| Reports | Stored in a private folder, never as public links, sent only to authorised users with no-cache headers, every create/view/download logged |
| Audit | Sensitive admin actions written to an audit log |
| Fonts | Bundled locally; no third-party font requests from students' browsers |

> **Honest note:** the design follows data-minimisation and consent principles suitable for minors in India, but it has
> **not been reviewed by a lawyer** and is not certified against any data-protection law. Data-retention controls,
> automated database backups and a parent-facing consent flow still need to be built.

---

## 11. API overview (35 endpoints)

| Area | Endpoints |
|---|---|
| Health | `GET /api/health` |
| Authentication | `POST /api/auth/{student,teacher,admin}/login`, `POST /api/auth/logout` |
| Students | `POST /api/students/register`, `GET/PUT /api/students/profile`, `GET /api/students/reports` |
| Games (shared) | `GET /api/games`, `GET /api/games/<id>`, `POST /api/games/<id>/{start,events,hint,complete}` |
| Newsroom Rush (server-authoritative) | `POST /api/games/NEWSROOM_RUSH/{start-round,investigate,late,review}` |
| Analytics | `GET /api/analytics/{student,skills,careers}/<studentId>`, `GET /api/analytics/game/<gameId>` |
| Reports | `POST /api/reports/generate/<studentId>`, `GET /api/reports/<id>`, `GET /api/reports/<id>/download`, `GET /api/reports/verify/<code>` (public) |
| Teachers | `GET /api/teachers/reports` |
| Admin | `POST /api/admin/{schools,teachers,teacher-assignments}`, `POST /api/admin/schools/<code>/divisions`, `GET /api/admin/students`, `GET/PUT /api/admin/scoring-config` |

---

## 12. The student experience

Playful but credible design for teenagers: rounded Nunito headings, soft raised "clay" cards, hand-drawn SVG illustrations for
each stream, and a distinct look for each game (laboratory, pixel RPG, shop, newspaper). Stream colours follow the original
design references (Science blue, Commerce orange, Arts purple).

Accessibility was checked, not assumed: visible keyboard focus, a skip-to-content link, labelled form fields with errors tied to
inputs, a text table behind the radar chart, reduced-motion support, minimum 44-pixel touch targets, contrast measured against the WCAG
4.5:1 rule (two failures were found and fixed), and no horizontal scrolling at phone width on the student pages and games that were checked.

---

## 13. Quality and testing

* **261 automated Python tests and 19 client tests, all passing.**
* Tests read the generated **PDF back page by page** to confirm names, scores, excluded games and verification details.
* Coverage includes: game rules and solvers; extraction of all 80 behaviours with simulated players whose results are known in advance;
  normalisation and safeguards; career matching; every role's permissions; forged events and fake "level complete" claims; public
  verification leaking nothing; markup injection; non-Latin names; seed scripts on fresh and partly filled databases.
* A **parity test** proves the shop simulation gives identical results in Python (server) and JavaScript (browser), to the paisa.
* The setup scripts were tested from the wrong folder and on a clean copy of the project (first install in about 50 seconds).

---

## 14. How it runs

Three commands (Windows PowerShell):

```
setup.ps1   (first time: environment, packages, secrets, database, demo data)
start.ps1   (starts backend on port 5000 and website on port 5173, opens the browser)
stop.ps1
```

`test.ps1` runs every test. The demo seed creates a school (`DYP`), class 10-A, an admin and a teacher. Full steps are in `README.md`.

---

## 15. Honest status: what is and is not finished

**Built and tested**

* Student registration, login, profile, stream and game selection, all four playable games
* Telemetry capture, server-side replay, 20 behaviours per game, scoring engine, cross-game skill profile, career matching
* Skill radar and career explanations on the student profile
* Six-page PDF report with QR verification, storage, history and access control
* Teacher/admin **APIs** for the features listed above; admin-editable scoring weights with audit log
* Documentation of scoring rules and reports

**Not built yet**

* **Teacher dashboard screens** (class lists, student tables, analytics, assignments, class reports)
* **Admin dashboard screens** (school and teacher management, question banks, report templates)
* Game assignments with deadlines, password reset, an account activate/deactivate action, a student-interests questionnaire, notifications screen
* Data-retention controls, automated backups, parent consent flow
* **Deployment**: hosting, HTTPS, a production server (the current server is a development server), a shared rate-limit store for several workers
* **PostgreSQL has not been run against this code yet**

**Known limits of the assessment itself**

* All scoring thresholds, skill weights and profession profiles are **design assumptions**. They have not been validated on real Class 8-10
  students and should be tuned with teachers and real data.
* Some behaviours (planning horizon, deadlock, undo patterns) are indirect indicators, not direct measurements.
* Newsroom Rush has five stories in one edition. A student who replays, or is told the answers, can repeat a perfect result; more
  editions are needed. Its content and answer tags were authored by the development team and should be reviewed by teachers or journalists.
* The shop game reveals its whole 10-day scenario to the browser, so a determined student could read ahead.
* Careers are suggestions only; the report says so on page 5 and page 6.

---

## 16. Questions you may be asked

**Is this a test or an assessment of intelligence?** No. It describes behaviour shown in games and suggests ideas to explore. It does not
measure intelligence or predict careers.

**How accurate are the results?** The *measurements* (what the student did) are exact because they are recorded and re-played. How those
behaviours map to skills and careers rests on documented assumptions that have not been scientifically validated yet. That validation is the main
next step before any high-stakes use.

**Can students cheat?** Not by sending fake results: the server re-plays everything. They could still ask a friend for answers in the
Newsroom game; more content would reduce that.

**Where is the data stored?** In the project's own database (SQLite now, PostgreSQL planned) and a private report folder. Nothing is sent to
third-party services, and fonts are bundled locally.

**Who can see a student's results?** The student, teachers assigned to that student's class, and administrators. Reports are never public;
the public QR page shows no student data.

**Can it handle a whole school or many schools?** The data model is multi-school from the start, and queries are indexed. Today it runs as a
development server on SQLite; a production setup needs PostgreSQL, a production web server, HTTPS and a shared rate-limit store. That work has not been done.

**What happens if scoring rules change?** Raw events are kept, so everyone can be re-scored; new scores get a new version number beside the old ones,
and reports already issued keep the data they were created with.

**Why Flask and React?** Both are widely used, well documented and easy to test; the team can hire for them and the pieces can be deployed independently.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| Telemetry | The recorded stream of a student's actions during a game |
| Behaviour / parameter | One of the 20 measured aspects of play per game (for example "step efficiency") |
| Normalisation | Turning a raw value (seconds, counts, percentages) into a 0-100 score |
| Skill | A grouped ability (for example Planning) built from weighted behaviours |
| Exploration match | How closely a student's skill profile resembles an assumed profession profile; an idea, not a prediction |
| Snapshot | The saved copy of all data a report was made from |
| Data fingerprint | A SHA-256 hash of the snapshot; it changes if the data changes |
| JWT | A signed login token that proves who is calling the API and in which role |
| ORM | A layer that lets code work with database rows as objects and builds safe queries |
| Migration | A versioned change to the database structure |
