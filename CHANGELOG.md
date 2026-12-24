# GameSense changelog

All changes to the project are recorded here, newest first. Everything lives inside this folder.

## 2026-12-25 - Confirm password on both registration forms

- New `frontend/src/components/PasswordPair.jsx`: "Password" and "Confirm password" boxes, each with its own show/hide eye,
  and a live "Passwords match" / "do not match" message. Used by `Register.jsx` (students) and `TeacherRegister.jsx`.
- The create button stays disabled until both boxes match; the confirm value is never sent to the server.

## 2026-12-25 - Teacher dashboard, student progress view and teacher registration

**Added**
- Teacher self-registration at `/teacher/register`. It needs the school code. (A school staff code was built first, then removed at the
  user's request.) Optional class invitation codes join classes at sign-up.
- Teacher dashboard (`/teacher/dashboard`): class totals, searchable/filterable student table (games played,
  finished, strongest skill, hints, last active), and "add a class" by invitation code.
- Student detail page (`/teacher/students/<id>`): profile, per-game scores, all skills, career ideas and interests,
  play history (status, minutes, hints) and PDF reports (create / download).
- Backend `backend/app/routes/teachers.py`: `POST /api/teachers/register`, `GET /api/teachers/classes`,
  `POST /api/teachers/classes/join`, `GET /api/teachers/overview`, `GET /api/teachers/students/<id>`.
  A teacher only sees students in classes they teach (others answer 404).
- "New teacher?" link on the teacher login tab.
- `tests/backend/test_teachers_api.py`: 3 tests.

## 2026-12-25 - Super Algebrawl: "some levels are not solvable"

**Finding.** All 9 levels (20 battles) are solvable. This was checked with an independent solver using the
browser's own rules, and a bot then played every level through the real UI. The real defect was that the
game calculates strictly left to right, but the equation panel showed a flat sum such as
`4 + 4 + 6 x 7 = 98`. Under school (BODMAS) rules that sum is 46, so a correct answer looked impossible.
Hard levels also had no hint.

**Changes**
- `frontend/src/games/Science/SuperAlgebrawl/AlgebrawlGame.jsx`: the equation is now a running-total
  tape (`4 -> + 4 = 8 -> + 6 = 14 -> x 7 = 98`) with a note that each card works on the running total, not BODMAS.
  Added a **Hint** button; the hinted card and unit glow.
- `backend/app/game_engine/algebrawl.py`: new `next_hint()` (shortest way on from the student's current
  chain; says "undo and restart" when the chain is a dead end). Reveals one step only, never the whole answer.
- `backend/app/routes/games.py`: `POST /api/games/SUPER_ALGEBRAWL/hint` (server-side, uses the stored levels).
- `backend/app/services/game_registry.py`: `HINT_USED` is now an accepted Algebrawl event. The existing
  scoring engine already lowers the reasoning scores for each hint, so hints are not free.
- `tests/backend/test_algebrawl_api.py`: 3 new tests (hints reach the optimal solution on every battle,
  dead-end/invalid chains, endpoint and event logging).
