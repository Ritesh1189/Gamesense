# GameSense

Game-based skill discovery and career exploration for students in Classes 8-10.
Stack: React + Tailwind (frontend), Flask + SQLAlchemy + JWT (backend), PostgreSQL.

## Status (honest)

| Phase | Area | State |
|---|---|---|
| 1 | Foundation: folders, Flask app, React app, env config | Done |
| 2 | Schools, School/Student/Teacher IDs, login (3 roles), RBAC, logout, audit log | Done and tested  |
| 2 | Password reset, account (de)activation endpoints | **Not built** (login already rejects deactivated accounts) |
| 3 | Student login, registration, welcome dashboard, stream pages, profile | Basic version works; profile shows stored details only |
| 4 | Test Tube Color Sorter (Science) | Done: playable, 10 levels, hints, undo, timer, sound, progress saving |
| 4 | Super Algebrawl (Science) | Done: pixel-art battles, 9 levels, bosses, undo, memory checks, saved progress |
| 4 | Bazaar Boss (Commerce) | Done: 10-day shop, 3 scenarios, deterministic demand formula, loans, events, daily reports |
| 4 | Newsroom Rush (Arts) | Done: 5 rounds, source checks, drafts, late tip, front-page publication, server-graded |
| 5 | Telemetry: sessions, event ingestion, raw 20-parameter extraction for Test Tube Color Sorter | Done and tested |
| 5 | 20-parameter extraction for Super Algebrawl | Done and tested |
| 5 | 20-parameter extraction for Bazaar Boss | Done and tested |
| 5 | 20-parameter extraction for Newsroom Rush | Done and tested (all four games now have it) |
| 6 | Normalisation (0-100), skill scores, profession matching, admin-editable weights | Done for all four games, combined into one profile across Science, Commerce and Arts; see `docs/scoring.md` |
| 7 | Teacher dashboard UI | **Not built** (placeholder page; the teacher API for students, analytics and reports works) |
| 8 | Six-page PDF assessment report: create, store, download, verify (QR) | Done and tested; see `docs/reports.md` |
| 9 | Admin dashboard UI | **Not built** (placeholder page; the admin API works) |
| 10 | Deployment, security review | **Not done** |

All 25 tables from the spec exist as models and in `backend/migrations/` (plus `token_blocklist` for logout).

## Design decisions

- **Student IDs are `DYP-STU-0001`**, not name/class based. Your handwritten note suggested
  `DYP-01-C-10-Ritesh`; the master prompt forbids that because class and division change. Roll number
  is unique per division instead.
- District/taluka/city/state are stored on the **school**, and a student inherits them at registration.
- Registration needs a school-issued **class invitation code** (or the ID of a teacher assigned to that class)
  plus a consent tick; consent time is stored.
- Login errors are identical for unknown ID and wrong password (no account enumeration).

## Run the application (Windows)

**Needed once:** Python 3.11+ (tick "Add Python to PATH" when installing) and Node.js 18+. PostgreSQL is optional.

> **Important:** every command below can be run from **any** folder, because each one contains its full path.
> If you run `npm install`, `npm run dev` or `pytest` straight from `C:\Gamesense` it will fail
> (`ENOENT ... package.json`, or "module 'backend' could not be loaded"). That is the most common mistake.

### Easy way (recommended): three commands

**1. First time only: set everything up** (about a minute; safe to run again)

```powershell
powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\setup.ps1
```

It creates the Python environment, installs packages, writes `backend\.env` with fresh random secrets, creates the
database and demo data, and installs the website packages. At the end it prints the demo logins and the **class
invitation code** you need to register a student.

**2. Start the website** (starts the backend and the website, waits until both work, opens your browser)

```powershell
powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\start.ps1
```

Two PowerShell windows open ("GameSense backend" and "GameSense website"). Leave them open while you use the site.
The website is at <http://localhost:5173>. If something is already running on a port, it is reused.

**3. Stop it**

```powershell
powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\stop.ps1
```

**Run all the tests** (the Python part takes about five minutes):

```powershell
powershell -ExecutionPolicy Bypass -File C:\Gamesense\GameSense\test.ps1
```

### Signing in

| Who | How |
|---|---|
| Student | Click **Create your student account** and use school code `DYP`, class `10`, division `A` and the invitation code printed by setup. You receive an ID like `DYP-STU-0001`; sign in with it. |
| Teacher | `DYP-TEA-001` / `Teacher12345` (the teacher dashboard is a placeholder for now) |
| Admin | `admin` / `Admin12345` (the admin screens are placeholders; the admin API works) |

As a student: pick a stream, play the games, and open **My profile** to see skills and career ideas. Skills appear after you
**finish** a session (finish all levels, or use "Finish for now").

### Manual way (same thing, one line per step)

Run these in order. Each line starts in the right folder by itself.

```powershell
python -m venv C:\Gamesense\GameSense\backend\.venv
```
(If it says "Unable to copy ... venvlauncher.exe", the environment already exists: skip this line.)

```powershell
C:\Gamesense\GameSense\backend\.venv\Scripts\python.exe -m pip install -r C:\Gamesense\GameSense\backend\requirements.txt
```
```powershell
Copy-Item -LiteralPath C:\Gamesense\GameSense\.env.example -Destination C:\Gamesense\GameSense\backend\.env -ErrorAction SilentlyContinue
```
Then open `backend\.env` and replace `change-me` and `change-me-too` with long random values. Get one with:
```powershell
C:\Gamesense\GameSense\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```
Create the database and demo data:
```powershell
Set-Location C:\Gamesense\GameSense\backend; $env:FLASK_APP = "run.py"; .\.venv\Scripts\python.exe -m flask db upgrade; .\.venv\Scripts\python.exe scripts\seed_dev.py
```
Start the backend (leave this window open), then check <http://127.0.0.1:5000/api/health>:
```powershell
Set-Location C:\Gamesense\GameSense\backend; .\.venv\Scripts\python.exe run.py
```
In a **second** window install and start the website:
```powershell
Set-Location C:\Gamesense\GameSense\frontend; npm install
```
```powershell
Set-Location C:\Gamesense\GameSense\frontend; npm run dev
```
Open <http://localhost:5173>. Tests, manually:
```powershell
Set-Location C:\Gamesense\GameSense; .\backend\.venv\Scripts\python.exe -m pytest tests
```
```powershell
Set-Location C:\Gamesense\GameSense; node --test "tests/frontend/*.test.mjs"
```
Expected: 261 Python tests and 19 client tests pass.

### Optional: PostgreSQL instead of SQLite

By default a local SQLite file is used. To use PostgreSQL, create the database, then uncomment and edit `DATABASE_URL` in
`backend\.env`, and re-run the "create the database" step.

```powershell
psql -U postgres -c "CREATE USER gamesense WITH PASSWORD 'choose-a-password';"
```
```powershell
psql -U postgres -c "CREATE DATABASE gamesense OWNER gamesense;"
```
```
DATABASE_URL=postgresql+psycopg2://gamesense:choose-a-password@localhost:5432/gamesense
```

> PostgreSQL has not been run against this code yet (tests and demos used SQLite). Try it on a copy first.

### Build the website for production

```powershell
Set-Location C:\Gamesense\GameSense\frontend; npm run build
```

Deployment (hosting, HTTPS, PostgreSQL backups) is not set up yet.

### Starting over

Run `stop.ps1`, delete `backend\instance\gamesense_dev.db` (or the `.db` file in `backend`), then run `setup.ps1` again.

### Troubleshooting

| What you see | Cause and fix |
|---|---|
| `npm error ... ENOENT ... C:\Gamesense\package.json` | You ran npm in the wrong folder. Use the scripts, or the lines above that start with `Set-Location`. |
| `The module 'backend' could not be loaded` | The path needs `.\` in front and you must be in `C:\Gamesense\GameSense`. Use `test.ps1`. |
| `Unable to copy ... venvlauncher.exe` | Harmless: the Python environment already exists. |
| `running scripts is disabled on this system` | Start the script exactly as shown, with `-ExecutionPolicy Bypass`. |
| Website page is blank or says it cannot reach the server | The backend is not running. Use `start.ps1`, then open <http://127.0.0.1:5000/api/health>. |
| `localhost refused to connect` on port 5173 | The website is not running. Use `start.ps1`. |
| Port 5000 or 5173 already in use | `start.ps1` reuses what is running. To free the ports, run `stop.ps1`. |
| Sent back to the login page | Logins last one hour. Sign in again. |
| `Too many attempts` at login | Logins are limited to 10 per minute per computer. Wait a minute. |
| Registration says invalid invitation | Use the class 10-A code printed by `setup.ps1` (run it again to see it). |
| A skill shows "Not enough data yet" | Play and finish more of that game (or the other games that feed it). |

## Assessment report (PDF)

A student opens **My profile > My report > Create my report (PDF)**. The six-page report (cover, summary, game-wise performance, skill
analysis and question review, strengths and careers, improvement plan and verification) is built only from finished games and saved records.
Teachers can create reports for their own students through the API. Details, rules and the verification page: `docs/reports.md`.

## Test Tube Color Sorter

- Rules, reference solver (breadth-first, provably shortest) and level generator: `backend/app/game_engine/tube_sorter.py`.
  The client has a mirror in `frontend/src/games/Science/TestTubeColorSorter/logic.js`; the server never trusts it.
- 10 levels (3 easy, 3 medium, 4 hard), generated from fixed seeds. Optimal move counts are computed by
  the solver and kept server-side. Seed with `flask seed-games`.
- Completion rule is the spec's: every non-empty tube holds one colour (a colour may be split across tubes).
- Events: `LEVEL_START, POUR, INVALID_MOVE, UNDO, RESTART, HINT_USED, LEVEL_COMPLETE, MEMORY_PROBE`.
- `POST /api/games/<key>/complete` replays the stored events through the real rules and writes 20 raw
  parameters (`backend/app/analytics/tube_params.py`). Illegal pours and fake completions are ignored and counted.
- Parameters with too little evidence are stored as `sufficient_data = false` ("Not enough data").
- Definitions and thresholds are written at the top of `tube_params.py`. Planning horizon, deadlock rate and
  undo pattern are **behavioural proxies**, not direct measures. Working memory comes from a controlled
  memory-check task shown after every second level.
- Hint use lowers reasoning-skill scores, and easy-only play is capped (see `docs/scoring.md`).

## Super Algebrawl

- Rules, validation and exhaustive solver: `backend/app/game_engine/algebrawl.py`. Client mirror: `frontend/src/games/Science/SuperAlgebrawl/logic.js`.
- Sprites are drawn from 12x12 character grids (`sprites.js`), so there are no image assets.
- Events: `LEVEL_START, BATTLE_START, START_UNIT, EQUATION_STEP, INVALID_STEP, UNDO, ATTACK, RESTART, LEVEL_COMPLETE, MEMORY_PROBE`.
  Each game only accepts its own event types (`backend/app/services/game_registry.py`).
- The server replays every attack through the real rules and rebuilds the student's partial equation from the events, so forged
  attacks or victory claims are ignored and counted.

## Bazaar Boss

- Simulation and scenario generator: `backend/app/game_engine/bazaar.py` (formula documented at the top and in `docs/scoring.md`).
  Client mirror: `frontend/src/games/Commerce/BazaarBoss/logic.js`.
- The two copies are tied together by `tests/fixtures/bazaar_parity.json`: Python generates a varied 10-day script with the expected
  result for every day; `tests/frontend/bazaar_parity.test.mjs` replays it through the JS and must match exactly.
  After a deliberate rule change run `UPDATE_PARITY_FIXTURE=1 pytest tests/game_logic/test_bazaar_parity.py`.
- The server replays every BUY / SET_PRICE / loan / END_DAY through the real simulator, so cash, sales and profit are never taken from the client.

## Newsroom Rush

- Content, tags and the deterministic evaluator: `backend/app/game_engine/newsroom.py`. Server-authoritative actions: `backend/app/routes/newsroom.py`
  (`start-round`, `investigate`, `late`, `review`). The browser never receives the answer tags.
- Round timing, source checks, the late tip and publishing are recorded by the server; `ROUND_START`, `INVESTIGATE`, `LATE_CARD_SHOWN`,
  `DRAFT_SUBMIT` and `PUBLISH` cannot be sent by the browser.
- All stories are fictional. Teachers should review them (and the tags) before classroom use.

## Tests

```powershell
backend\.venv\Scripts\python -m pytest tests
```

Client-side game rules: `node --test "tests/frontend/*.test.mjs"`

## API implemented so far

`POST /api/auth/{student,teacher,admin}/login`, `POST /api/auth/logout`,
`POST /api/students/register`, `GET|PUT /api/students/profile`,
`POST /api/admin/schools`, `POST /api/admin/schools/<code>/divisions`, `POST /api/admin/teachers`,
`POST /api/admin/teacher-assignments`, `GET /api/admin/students`,
`GET /api/analytics/{student,skills,careers}/<studentId>`, `GET /api/analytics/game/<key>`,
`GET|PUT /api/admin/scoring-config`, `GET /api/games`, `GET /api/games/<key>`, `POST /api/games/<key>/start|events|hint|complete`.
