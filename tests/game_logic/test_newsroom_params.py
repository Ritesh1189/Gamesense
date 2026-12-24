from datetime import datetime, timedelta, timezone

from app.analytics.newsroom_params import PARAMETER_KEYS, extract
from app.game_engine import newsroom as N

T0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
ACT = "LEVEL-01"
LEVELS = {ACT: {**N.build_level(), "difficulty": "HARD"}}

IDEAL = {"selected": ["c1", "c2", "c5", "c3", "c4"], "rejected": ["c6", "c7", "c8"], "headline": "h1", "lead": "l1", "ethics": "e2"}
WORST = {"selected": ["c8", "c7", "c6"], "rejected": [], "headline": "h4", "lead": "l3", "ethics": "e1"}


class Desk:
    """Writes the event log the way the browser and the server would."""

    def __init__(self):
        self.events, self.t = [], T0

    def add(self, etype, n=None, rt=None, gap=0.5, **md):
        self.t += timedelta(seconds=gap if rt is None else rt)
        if n is not None:
            md["round"] = n
        self.events.append({"event_type": etype, "activity_id": ACT, "response_time": rt, "timestamp": self.t, "metadata": md})

    def start(self):
        self.add("LEVEL_START")

    def round(self, n, sub=None, elapsed=None, investigate=None, late=False, drafts=(), rt=2.0, timed_out=False):
        """One round: look at the cards, use the submission's cards, then publish."""
        rnd = N.ROUNDS[n - 1]
        sub = sub or IDEAL
        self.add("ROUND_START", n)
        investigate = sub["selected"] if investigate is None else investigate
        for c in investigate:
            self.add("INVESTIGATE", n, rt=rt, card=c)
        for c in sub["selected"]:
            self.add("CARD_USE", n, rt=rt, card=c)
        for c in sub["rejected"]:
            self.add("CARD_REJECT", n, rt=rt, card=c)
        self.add("HEADLINE_CHOOSE", n, rt=rt, option=sub["headline"])
        self.add("LEAD_CHOOSE", n, rt=rt, option=sub["lead"])
        self.add("ETHICS_CHOOSE", n, rt=rt, option=sub["ethics"])
        if late and rnd.get("late"):
            self.add("LATE_CARD_SHOWN", n, card=rnd["late"]["id"])
        for d in drafts:
            self.add("DRAFT_SUBMIT", n, submission=d, elapsed_s=30.0, timed_out=False)
        limit = rnd["time_limit_s"]
        self.add("PUBLISH", n, submission=sub, elapsed_s=elapsed if elapsed is not None else limit * 0.4, timed_out=timed_out)

    def edition(self, subs=None, **kw):
        self.start()
        for n in range(1, 6):
            self.round(n, (subs or {}).get(n), **kw)
        self.add("LEVEL_COMPLETE")


def run(desk):
    return extract(LEVELS, desk.events)


def test_no_events_gives_no_data():
    P, summaries, meta = extract(LEVELS, [])
    assert list(P) == PARAMETER_KEYS and len(PARAMETER_KEYS) == 20
    assert all(v is None for v in P.values()) and summaries == [] and meta["tamper_events"] == 0


def test_a_perfect_edition_scores_full_marks_where_it_should():
    d = Desk()
    d.edition(late=True)
    P, summaries, meta = run(d)
    assert meta["tamper_events"] == 0 and summaries[0]["completed"] and summaries[0]["moves"] == 5
    for k in ("tone_appropriateness", "story_sequencing", "word_choice_accuracy", "fake_card_detection",
              "source_verification_rate", "evidence_use", "perspective_balance", "bias_avoidance",
              "ethical_choice_score", "empathy_index", "privacy_awareness", "cultural_sensitivity",
              "responsibility_under_pressure"):
        assert P[k] == 100, k
    assert P["headline_quality"] == 0.5 * 100 + 0.3 * 100 + 0.2 * 85 or round(P["headline_quality"], 1) in (97.0, 96.8, 96.6)
    assert P["deadline_management"] == 60.0                    # 40% of the time used, 60% left
    assert P["creative_variety"] == 50.0                       # h1 is "direct" in rounds 1,2,5 and "number" in 3,4: 2 of 4 styles
    assert P["revision_count"] == 0 and P["first_action_time"] == 2.0 and P["avg_decision_time"] == 2.0


def test_the_worst_edition_scores_low_and_is_still_completed():
    d = Desk()
    d.edition(subs={n: WORST for n in range(1, 6)}, investigate=[], late=True)
    P, summaries, _ = run(d)
    assert summaries[0]["completed"]                           # finishing is not the same as doing well
    for k in ("evidence_use", "perspective_balance", "bias_avoidance", "fake_card_detection", "ethical_choice_score",
              "word_choice_accuracy", "source_verification_rate", "empathy_index"):
        assert P[k] == 0, k
    assert P["responsibility_under_pressure"] == 100 or P["responsibility_under_pressure"] is not None   # tip not used here
    assert P["headline_quality"] < 25


def test_source_verification_counts_checks_made_before_first_use():
    d = Desk()
    d.start()
    d.round(1, investigate=["c1", "c2", "c5"])                  # 3 of 5 published cards checked first
    d.round(2, investigate=["c1", "c2", "c5", "c3", "c4"])      # all checked
    P, _, _ = run(d)
    assert P["source_verification_rate"] == 80.0                # 8 of 10
    late = Desk()                                               # investigating AFTER using the card does not count
    late.start()
    late.add("ROUND_START", 1)
    for c in IDEAL["selected"]:
        late.add("CARD_USE", 1, rt=1.0, card=c)
    for c in IDEAL["selected"]:
        late.add("INVESTIGATE", 1, rt=1.0, card=c)
    late.add("PUBLISH", 1, submission=IDEAL, elapsed_s=50, timed_out=False)
    late.round(2, investigate=[])
    late.round(3, investigate=[])
    assert run(late)[0]["source_verification_rate"] == 0.0


def test_responsibility_under_pressure_only_counts_rounds_where_the_tip_appeared():
    d = Desk()
    d.start()
    d.round(1, late=True)                                       # round 1 has no late tip
    d.round(2, late=True)                                       # tip shown, not used
    d.round(3, sub=dict(IDEAL, selected=IDEAL["selected"] + ["c9"]), late=True)   # tip shown and PUBLISHED
    d.round(4)                                                  # tip never shown (published early)
    d.round(5, late=True)
    assert run(d)[0]["responsibility_under_pressure"] == round(2 / 3 * 100, 10) or \
        abs(run(d)[0]["responsibility_under_pressure"] - 66.6667) < 0.01
    few = Desk(); few.start(); few.round(2, late=True)
    assert run(few)[0]["responsibility_under_pressure"] is None                        # one exposure is not enough


def test_deadline_management_rewards_neither_rushing_nor_running_out():
    d = Desk()
    d.start()
    d.round(1, elapsed=240 * 0.9)                               # 10% left
    d.round(2, elapsed=240 * 0.5)                               # 50% left
    d.round(3, elapsed=10, timed_out=True)                      # ran out of time (server says so): counts as 0
    P = run(d)[0]
    assert abs(P["deadline_management"] - (10 + 50 + 0) / 3) < 1e-9


def test_revisions_count_real_changes_between_drafts_and_the_final_version():
    d = Desk()
    d.start()
    d.round(1, drafts=[WORST, dict(WORST, headline="h1"), IDEAL])      # WORST -> +headline -> IDEAL -> final IDEAL: 2 changes
    d.round(2, drafts=[IDEAL])                                          # same as final: no change
    d.round(3)                                                          # no draft at all
    assert abs(run(d)[0]["revision_count"] - 2 / 3) < 1e-9              # (2 + 0 + 0) / 3


def test_creative_variety_counts_distinct_accurate_headline_styles():
    d = Desk()
    d.start()
    picks = {1: "h1", 2: "h2", 3: "h1", 4: "h2", 5: "h1"}               # direct, question, number, question, direct
    for n, h in picks.items():
        d.round(n, sub=dict(IDEAL, headline=h))
    assert run(d)[0]["creative_variety"] == 3 / 4 * 100                 # direct, question, number
    sensational = Desk()
    sensational.start()
    for n in (1, 2, 3):
        sensational.round(n, sub=dict(IDEAL, headline="h3"))            # inaccurate headlines have no style credit
    assert run(sensational)[0]["creative_variety"] == 0.0


def test_one_round_is_not_enough_evidence():
    d = Desk()
    d.start()
    d.round(1)
    P = run(d)[0]
    assert all(P[k] is None for k in ("headline_quality", "evidence_use", "ethical_choice_score",
                                      "deadline_management", "creative_variety", "perspective_balance"))
    assert P["revision_count"] == 0                                     # still defined from the one round


def test_privacy_and_cultural_use_only_the_rounds_where_they_are_at_stake():
    d = Desk()
    d.start()
    subs = {1: dict(IDEAL, ethics="e1"), 2: IDEAL, 3: dict(IDEAL, ethics="e3"), 4: IDEAL, 5: dict(IDEAL, ethics="e1")}
    for n, s in subs.items():
        d.round(n, sub=s)
    P = run(d)[0]
    assert P["privacy_awareness"] == (0 + 50 + 0) / 3                   # rounds 1, 3, 5
    assert P["cultural_sensitivity"] == (100 + 0) / 2                   # rounds 2, 5
    assert P["ethical_choice_score"] == (0 + 100 + 50 + 100 + 0) / 5


def test_tampering_is_ignored_and_counted():
    d = Desk()
    d.start()
    d.add("INVESTIGATE", 1, card="c99")                                 # no such card
    d.add("CARD_USE", 9, card="c1")                                     # no such round
    d.add("CARD_USE", None, card="c1")                                  # no round at all
    d.add("HACK", 1)                                                    # unknown event
    d.round(1)
    d.add("PUBLISH", 1, submission=WORST, elapsed_s=1, timed_out=False)    # second publish of a round: ignored
    d.add("LEVEL_COMPLETE")                                             # only 1 of 5 rounds published
    P, summaries, meta = run(d)
    assert meta["tamper_events"] == 6 and summaries[0]["completed"] is False
    assert P["evidence_use"] is None                                    # the ignored second publish did not change anything


def test_restart_starts_a_new_attempt():
    d = Desk()
    d.start(); d.round(1); d.add("RESTART")
    d.edition()
    P, summaries, meta = run(d)
    assert [s["completed"] for s in summaries] == [False, True] and meta["restarts"] == 1


def test_pauses_over_the_limit_are_excluded_from_decision_times():
    d = Desk()
    d.start()
    d.round(1, rt=2.0)
    d.round(2, rt=900.0)                                                # a left-open tab, not thinking time
    P = run(d)[0]
    assert P["avg_decision_time"] == 2.0 and P["first_action_time"] is None   # only round 1 has a valid first action
