# GameSense scoring and career matching (version `v1`)

**Everything here is a design assumption, not a validated psychometric instrument.** Thresholds,
weights and profession profiles were chosen to be reasonable and explainable, and are meant to be
reviewed and tuned with teachers and real data. Career output is exploratory.

## Pipeline

```
gameplay_events (raw, never edited)
  -> parameters, raw values        app/analytics/tube_params.py     stored as scoring_version "raw-v1"
  -> parameters, 0-100             app/scoring/config.py + normalize.py   stored as "v1"
  -> skill scores                  weighted average, weights in skill_categories (DB)
  -> profession matches            weights in profession_skill_weights (DB)
```

Because raw events and raw parameters are kept, any rule below can change and every student can be
re-scored (`flask rescore-all`, or `PUT /api/admin/scoring-config` with `"rescore": true`).
A new rule set should get a new `SCORING_VERSION`.

Scoring runs automatically when a game session is completed, using each game's **most recent
finished session that completed at least one level**.

## Step 1: normalising a parameter (0-100)

| Kind | Meaning | Used for |
|---|---|---|
| `ratio` | Already a percentage, clamped to 0-100 | step efficiency, board exploration, error adaptation, working memory, persistence |
| `lower_is_better` | Linear: best value -> 100, worst -> 0 | redundant moves, invalid moves, reversals, deadlock rate, recovery time, undo pattern, fatigue |
| `time_band` | Full marks inside a band, falling to 0 when too fast (impulsive) **or** too slow | first move time, decision time, helper-tube usage |
| `difficulty_dependent` | Divided by what the levels actually required | planning horizon, level completion time |
| `informational` | Recorded and shown, not scored alone | total moves, optimal moves, undo count |

Faster is **not** assumed better: time parameters use bands.
Counts are converted to per-move rates first, so long levels are not punished for having more moves.

Test Tube Color Sorter rules (the `x` is the raw value; `mean_optimal` = optimal moves per completed level):

| Parameter | Rule |
|---|---|
| first_move_time (s) | band: 0 at 0.3s, 100 from 3s to 20s, 0 at 60s |
| avg_decision_time (s) | band: 0 at 0.3s, 100 from 2s to 10s, 0 at 40s |
| planning_horizon | clean-move streak / mean_optimal x 100, capped at 100 |
| level_completion_time | seconds per optimal move, band: 0 at 0.5, 100 from 2 to 10, 0 at 40 |
| step_efficiency | as is (already optimal / actual x 100) |
| redundant_moves | per move: 0% -> 100, 30% or more -> 0 |
| helper_tube_usage (%) | band: 0 at 0%, 100 from 20% to 60%, 0 at 100% |
| board_exploration | as is |
| invalid_move_attempts | invalid / (moves + invalid): 0% -> 100, 50% or more -> 0 |
| move_reversal | per move: 0% -> 100, 25% or more -> 0 |
| deadlock_rate (stuck episodes per 100 actions) | 0 -> 100, 15 or more -> 0 |
| recovery_time (s) | 5s or less -> 100, 60s or more -> 0 |
| error_adaptation, working_memory, persistence | as is |
| undo_pattern (% of undos within 3s of the pour) | 0% -> 100, 100% -> 0 (assumption: reflective undo is preferable) |
| cognitive_fatigue (% slow-down, same difficulty, first vs last level) | 0% or faster -> 100, 100% slower -> 0 |

### Safeguards

* **No data, no score.** A value that could not be computed is `None` and shown as "Not enough data".
  Minimum evidence for each parameter is defined in `tube_params.py` (e.g. working memory needs 3 memory checks).
* **Incomplete games.** A session with no completed level is not scored at all.
* **Difficulty cap.** Parameter scores are capped by the hardest difficulty completed:
  easy-only 70, medium 85, hard 100. A perfect easy game cannot look like top ability.
* **Hints.** Reasoning skills (planning, problem-solving, logical reasoning, analytical thinking) are multiplied by
  `max(0.40, 1 - 0.15 x hints per completed level)`. Adaptability and memory are not affected.
* **Pauses and technical delays.** The client excludes time the tab was hidden; the server ignores any
  single response time over 120s.
* **Tampering.** Moves are replayed through the real rules on the server; illegal moves and fake completions are ignored.

## Super Algebrawl (added after Test Tube Color Sorter)

How the game works (rules in `backend/app/game_engine/algebrawl.py`): each enemy has a target number and the student has a
squad (Boar King, Mice, Hedgehogs) with numbers. An attack is a left-to-right chain such as `6 x 4 = 24` or `(6 x 4) - 3`.
Each unit is used at most once per attack. Numbers stay whole and non-negative: no division by zero, no inexact division,
no going below zero, nothing above 100,000. Result equal to target defeats the enemy, lower fails (no penalty), higher causes
**corruption** (the Boar King loses 1 of 3 hearts; at 0 the level restarts). 9 levels (3 easy, 3 medium, 3 hard); operations
unlock with difficulty (easy + - x, medium adds /, hard adds x squared); every third level ends with a two-phase boss.
Every battle is generated from a fixed seed and its shortest solution is found by an exhaustive solver, so "optimal" is exact.

Parameter definitions are at the top of `backend/app/analytics/algebrawl_params.py`. Normalisation rules:

| Parameter | Rule |
|---|---|
| arithmetic_response_time (s per step) | band: 0 at 0.3s, 100 from 1.5s to 8s, 0 at 30s |
| operation_efficiency, strategic_undo_ratio, session_persistence, numerical_working_memory, adaptive_strategy, unit_resource_management | as is (already 0-100) |
| nonlinear_math_preference (% of steps that are x, / or squaring) | 0% -> 0, 40% or more -> 100 (assumption) |
| multi_step_depth, strategic_planning_horizon | 1 step -> 0, 3 or more -> 100 |
| constraint_violations | rejected steps / (steps + rejected): 0 -> 100, 40% or more -> 0 |
| target_mismatch_rate (% attacks not on target) | 0% -> 100, 70% or more -> 0 |
| error_recovery_time (s) | 10s or less -> 100, 120s or more -> 0 |
| avg_calculation_time (s per attack) | band: 0 at 1s, 100 from 4s to 40s, 0 at 150s |
| level_completion_time | seconds per optimal step, band: 0 at 1, 100 from 8 to 40, 0 at 150 |
| immediate_backtracking (% of steps/start picks undone within 2s) | 0% -> 100, 50% or more -> 0 |
| cognitive_fatigue | 0% or faster -> 100, 100% slower -> 0 |
| total_operations, optimal_equation_path, undo_count | informational |

Skill weights for Algebrawl parameters (stored with the other weights, editable by an admin):

| Skill | Parameter weights |
|---|---|
| Mathematical Reasoning (new) | operation_efficiency 3, target_mismatch_rate 2, multi_step_depth 2, nonlinear_math_preference 1, arithmetic_response_time 1, constraint_violations 1 |
| Logical Reasoning | constraint_violations 2, operation_efficiency 2, target_mismatch_rate 1, adaptive_strategy 1 |
| Problem-Solving | operation_efficiency 2, unit_resource_management 2, multi_step_depth 1, strategic_planning_horizon 1 |
| Planning | strategic_planning_horizon 3, immediate_backtracking 1, avg_calculation_time 1 |
| Adaptability | adaptive_strategy 3, error_recovery_time 2, session_persistence 1, cognitive_fatigue 1 |
| Memory | numerical_working_memory 4 (controlled "what was the target / the King's number?" check after every second level) |
| Analytical Thinking | multi_step_depth 2, operation_efficiency 1, avg_calculation_time 1, strategic_planning_horizon 1 |
| Numerical Accuracy (a Commerce skill) | target_mismatch_rate 3, constraint_violations 2, operation_efficiency 2 |

**Combining games.** A skill that both games feed uses the weights of every game the student has played. The 50% evidence rule is
measured only against the games they have played, so playing one game never penalises a skill the other game also feeds.
The hint penalty applies only to Test Tube Color Sorter (Algebrawl has no hints). The difficulty cap uses the hardest difficulty
completed in each game.

Algebrawl-specific limits: strategic undo, immediate backtracking and unit resource management are behavioural proxies;
attempts on easy levels are short (the first level has only 2 steps), so fatigue needs 3 completed levels of one difficulty with 3+ steps
and usually appears only from the medium levels.

## Bazaar Boss (Commerce)

**The deterministic demand and sales formula** (implemented identically in `backend/app/game_engine/bazaar.py` and
`frontend/src/games/Commerce/BazaarBoss/logic.js`; a shared fixture proves they agree to the paisa):

```
price_eff = price * (100 - discount) / 100
F = clamp(1 + elasticity * (market_price - price_eff) / market_price, 0, 2.5)
E = product of today's event multipliers that apply to the product
demand = floor(base_demand * trend * E * F + 0.5)
sold = min(demand, stock);  anything above stock is a stock-out;  revenue = sold * price_eff
```

There is no randomness while playing. The 10-day market (supplier prices, market prices, trends, events) is generated once from a
fixed seed per scenario (easy, medium, hard), so every student faces the same market. Money is whole paise. Stock is first-in-first-out;
milk spoils after one night and biscuits after four. Each day: sell, pay Rs 300 rent, pay 2% interest on any loan, then throw out
spoiled stock. Cash below zero means the shop is bankrupt. After day 10 the loan is repaid and unsold stock counts at 50% of cost.
Starting cash Rs 10,000; loans up to Rs 5,000 in Rs 500 steps. Events: festival rush (x1.5 demand, forecast the day before),
rainy day (x0.75, forecast), rival shop (x0.9 demand and 5% lower market prices, no warning), supplier price increase (+25% for one
supplier), sudden demand for one product (x1.8), customers asking for discounts (x0.85 unless a discount of 10% or more, then x1.10).
Events are visible only in the **market report**, which the student must open on purpose; this is what "information use" measures.

Parameter definitions are at the top of `backend/app/analytics/bazaar_params.py`. Normalisation rules:

| Parameter | Rule |
|---|---|
| first_decision_time / event_response_time (s) | band: 0 at 0.5s, 100 from 3s to 25-30s, 0 at 90-120s |
| avg_decision_time (s) | band: 0 at 0.3s, 100 from 2s to 15s, 0 at 60s |
| budget_adherence, cost_efficiency, stock_accuracy, pricing_strategy, planning_horizon, loss_recovery, calculation_accuracy, information_use, persistence | as is (already 0-100) |
| profit_margin (%) | 0% -> 0, 30% or more -> 100 |
| stockout_count (per 10 days, of 40 product-days) | 0 -> 100, 12 or more -> 0 |
| wastage_rate (%) | 0% -> 100, 25% or more -> 0 |
| risk_taking_index | band: 0 at 0, 100 from 20 to 60, 0 at 100 (moderate risk is best) |
| strategy_change_rate (% of prices moved 5%+) | never changing = 40; moderate change (15-60%) = 100; changing nearly everything falls back to 40 |
| cognitive_fatigue | 0% or faster -> 100, 100% slower -> 0 |
| loan_usage, undo_count | informational |

| Skill | Parameter weights (Bazaar Boss) |
|---|---|
| Financial Planning | profit_margin 2, cost_efficiency 2, planning_horizon 2, stock_accuracy 2, stockout_count 1 |
| Budget Management | budget_adherence 3, cost_efficiency 2, wastage_rate 2, profit_margin 1 |
| Risk Management | risk_taking_index 3, loss_recovery 2, budget_adherence 1 |
| Decision-Making | pricing_strategy 3, information_use 2, first_decision_time 1, avg_decision_time 1, event_response_time 1 |
| Business Strategy | profit_margin 2, pricing_strategy 2, stock_accuracy 1, strategy_change_rate 1, planning_horizon 1 |
| Numerical Accuracy | calculation_accuracy 4, stock_accuracy 1, cost_efficiency 1 (shared with Super Algebrawl) |
| Adaptability | loss_recovery 3, event_response_time 1, strategy_change_rate 1, persistence 1, cognitive_fatigue 1 |
| Analytical Thinking | pricing_strategy 2, stock_accuracy 1, information_use 1 |

Limits specific to this game: planning horizon, risk-taking index and pricing strategy are behavioural proxies; loss recovery needs a loss-making
day (a careful shopkeeper never gets one and so shows "Not enough data"); calculation accuracy needs 3 profit-forecast checks (the checks appear
on days 2, 4, 6, 8, 10); the whole scenario, including future days, is sent to the browser, so a student could read ahead with developer tools.
Profit is also reduced by the economics of the scenario, not only by skill, so compare students on the same scenario only.

## Newsroom Rush (Arts)

**How a round works.** Five fictional stories (school policy change, festival dispute, heritage damage, community development,
environment), ramping from easy to hard, each with a deadline (4, 4, 5, 5 and 6 minutes). The student gets 8 information cards
(2 verified facts, 2 on-record quotes from opposing sides, 1 verified photo, 1 rumour, 1 biased opinion, 1 fake message), 4 headlines,
3 opening sentences and one ethical decision. They can **check a source** (which reveals where the card really came from), **use** or
**reject** each card, order the story, ask the editor for **notes on a draft** and revise, then **publish**. In rounds 2-5 a tempting
**late tip** (an unverified rumour) is released halfway through the round.

**Everything is judged from predefined tags** written in `backend/app/game_engine/newsroom.py` (verdict, credibility, perspective, order,
headline accuracy and tone, opening-sentence precision, ethics / empathy / privacy / cultural scores). There is no free-text grading and
no randomness, so the same submission always gets the same result.

**The server is authoritative.** The browser never receives the tags, the source-check wording or the late tip up front. The server
starts each round's clock (starting twice never resets it), reveals a source check only when asked, releases the late tip only after half
the round's time has passed on the server's clock, gives draft notes ("the editor's notes" point at problems but never name the right card
or option), and records the draft / publish events with server-measured elapsed time. The browser cannot send those event types.
The analytics recompute every judgement from the published submission, and only the first publish of a round counts.

Parameter definitions are at the top of `backend/app/analytics/newsroom_params.py`. Key formulas:

* headline quality = 0.5 x accuracy (accurate 100 / overstated 40 / misleading 0) + 0.3 x tone (neutral 100 / sensational 30 / one-sided 20) + 0.2 x clarity.
* evidence use = F1 of precision (published cards that are safe to publish) and recall (required facts and quotes published).
* perspective balance = share of the two sides represented by published quotes. Bias avoidance = biased cards left out.
* fake-card detection = fake cards the student **explicitly rejected** (ignoring a card is not detecting it).
* source verification = published cards the student had checked **before** first using them.
* story sequencing = share of published verified cards in the right relative order.
* ethical choice / empathy: tag scores of the chosen option (100 best, 50 middling, 0 harmful). Privacy awareness is scored only on rounds 1, 3 and 5,
  cultural sensitivity only on rounds 2 and 5, where those are actually at stake.
* responsibility under pressure = of the rounds where the late tip really appeared, the share where it was **not** published (needs 2 such rounds).
* deadline management = % of the round's time left at publish; 0 if the server marked it late.
* revision count = average changes between drafts and the final version. Creative variety = distinct styles among accurate headlines chosen / min(4, rounds).

Normalisation: every judgement parameter is already a 0-100 value and is used as is; first action time is a band (0 at 0.5s, 100 from 2s to 20s, 0 at 90s);
average decision time is a band (0 at 0.3s, 100 from 1.5s to 12s, 0 at 45s); deadline management is a band (0 at 0% left, 100 from 15% to 60% left,
0 at 95%+ left, so rushing out almost instantly loses marks too); revision count is informational. The edition counts as HARD for the difficulty cap
because it contains hard rounds, and it only counts once all five rounds are published.

| Skill | Parameter weights (Newsroom Rush) |
|---|---|
| Communication | headline_quality 2, word_choice_accuracy 2, message_clarity 2, story_sequencing 2, tone_appropriateness 1 |
| Critical Thinking | fake_card_detection 3, bias_avoidance 2, evidence_use 2, source_verification_rate 2, perspective_balance 1 |
| Research | source_verification_rate 3, evidence_use 2, perspective_balance 2, first_action_time 1 |
| Creativity | creative_variety 3, headline_quality 2, word_choice_accuracy 1 |
| Social Awareness | empathy_index 3, cultural_sensitivity 3, privacy_awareness 2, perspective_balance 1 |
| Ethical Reasoning | ethical_choice_score 3, privacy_awareness 2, responsibility_under_pressure 2, bias_avoidance 1 |
| Time Management | deadline_management 3, avg_decision_time 1, first_action_time 1 |

Limits specific to this game:

* **Only five stories and one edition.** A student who plays again, or hears the answers from a classmate, can repeat a perfect result. More editions
  (and shuffled card text) are needed before results are comparable across repeat plays.
* **Checking sources is free.** A student can check every card, so a high source-verification rate shows willingness more than judgement.
* **Responsibility under pressure often shows "Not enough data".** The tip only appears if the student is still working after half the time, and 2 such
  rounds are needed. A fast, careful student is never tested on it.
* **Creative variety is a proxy.** It counts headline styles among accurate headlines; it does not judge real creativity.
* The tags and weights are my authoring and design assumptions, not validated by teachers or journalists. Teachers should review every story and its tags.

## Step 2: skill scores

`skill = sum(weight x parameter score) / sum(weights of parameters that have data)`.
A skill is only shown when parameters carrying **at least 50%** of its total weight have data; otherwise
"Not enough data". Weights below are stored in `skill_categories.parameter_weights` and are editable by an admin.

| Skill | Parameter weights (Test Tube Color Sorter) | Why |
|---|---|---|
| Planning | planning_horizon 3, step_efficiency 2, first_move_time 1, avg_decision_time 1 | thinking ahead shows as long clean streaks and few wasted moves |
| Problem-Solving | step_efficiency 3, redundant_moves 2, helper_tube_usage 1, board_exploration 1, level_completion_time 1 | solving with few moves, using empty tubes sensibly |
| Logical Reasoning | invalid_move_attempts 3, step_efficiency 2, move_reversal 1, redundant_moves 1 | understanding the pouring rules |
| Adaptability | error_adaptation 3, recovery_time 2, deadlock_rate 2, persistence 1, undo_pattern 1, cognitive_fatigue 1 | changing approach after mistakes |
| Memory | working_memory 4, invalid_move_attempts 1 | controlled memory-check task |
| Analytical Thinking | planning_horizon 2, step_efficiency 2, avg_decision_time 1, board_exploration 1, move_reversal 1 | |
| Mathematical Reasoning and all Commerce/Arts skills | none yet | no built game measures them |

## Step 3: profession matching

`match = sum(weight x skill score) / sum(weights)` over the profession's skills that were measured.
A profession is only suggested when measured skills carry at least 50% of its weight. The top 5 are shown.
Profiles are in `app/career_matching/profiles.py` (seed) and `professions` / `profession_skill_weights` (live).

Every suggestion includes: contributing skills with their scores, demonstrated strengths (score of 70+),
evidence coverage, and skills still to explore (with which stream can add evidence).

It is called an **exploration match**. It is not an aptitude score, does not predict success, and must not be used to
rank students or limit subject choice. Student-stated interests are listed beside it; a dedicated interests
questionnaire is not built yet.

## Changing weights without code

`GET /api/admin/scoring-config` shows current weights. `PUT /api/admin/scoring-config`:

```json
{"skills": {"planning": {"TEST_TUBE_COLOR_SORTER.step_efficiency": 5}},
 "professions": {"Software Engineer": {"planning": 4, "problem_solving": 1}},
 "rescore": true}
```

Provided skills/professions have their weight maps **replaced**. Keys are validated, informational
parameters are rejected, weights must be in (0, 100], and each change is written to `audit_logs`.

## Known limitations

* Only one game is measurable, so no Commerce or Arts skill exists yet and cross-stream matching is not exercised.
* With a single game, several skills share the same underlying parameters (notably step efficiency), so skill scores move together
  and profession matches are close together.
* Planning horizon, deadlock rate and undo pattern are behavioural proxies.
* Thresholds come from reasoning, not from data on Class 8-10 students. Collect real play data and recalibrate.
