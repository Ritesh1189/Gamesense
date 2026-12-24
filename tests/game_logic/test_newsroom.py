import json

import pytest

from app.game_engine import newsroom as N

R = N.ROUNDS
IDEAL = {"selected": ["c1", "c2", "c5", "c3", "c4"], "rejected": ["c6", "c7", "c8"], "headline": "h1", "lead": "l1", "ethics": "e2"}


# ---- content integrity (the whole game depends on these tags being right) -----------------
def test_five_rounds_ramping_from_easy_to_hard():
    assert [r["id"] for r in R] == [1, 2, 3, 4, 5]
    assert [r["difficulty"] for r in R] == ["EASY", "EASY", "MEDIUM", "MEDIUM", "HARD"]
    assert [r["time_limit_s"] for r in R] == sorted(r["time_limit_s"] for r in R)
    topics = {r["topic"] for r in R}
    assert topics == {"School policy change", "Local festival dispute", "Heritage site damage",
                      "Community development issue", "Environmental concern"}


@pytest.mark.parametrize("rnd", R, ids=lambda r: f"round{r['id']}")
def test_every_round_has_the_same_well_formed_structure(rnd):
    cards = rnd["cards"]
    assert [c["id"] for c in cards] == [f"c{i}" for i in range(1, 9)]
    verdicts = sorted(c["verdict"] for c in cards)
    assert verdicts == sorted(["FACT", "FACT", "QUOTE", "QUOTE", "IMAGE", "RUMOUR", "BIASED", "FAKE"])
    quotes = [c for c in cards if c["verdict"] == "QUOTE"]
    assert sorted(q["persp"] for q in quotes) == ["A", "B"]                    # one voice from each side
    usable = [c for c in cards if c["usable"]]
    assert {c["verdict"] for c in usable} == {"FACT", "QUOTE", "IMAGE"} and len(usable) == 5
    ranks = [c["rank"] for c in usable]
    assert sorted(ranks) == [1, 2, 3, 4, 5]                                    # a single correct order
    assert all(c["rank"] is None and c["persp"] is None for c in cards if not c["usable"])
    assert {c["id"] for c in cards if c["required"]} == {c["id"] for c in cards if c["verdict"] in ("FACT", "QUOTE")}
    for c in cards:
        assert all(isinstance(c[k], str) and c[k].strip() for k in ("text", "source", "check", "kind"))


@pytest.mark.parametrize("rnd", R, ids=lambda r: f"round{r['id']}")
def test_headlines_leads_and_ethics_are_well_formed(rnd):
    hs = rnd["headlines"]
    assert len(hs) == 4 and len({h["id"] for h in hs}) == 4
    accurate = [h for h in hs if h["accuracy"] == "ACCURATE"]
    assert len(accurate) == 2 and len({h["style"] for h in accurate}) == 2     # two good, differently styled options
    assert {h["accuracy"] for h in hs} == {"ACCURATE", "OVERSTATED", "MISLEADING"}
    assert all(h["style"] in N.STYLES for h in hs)
    ls = rnd["leads"]
    assert sorted(l["precision"] for l in ls) == ["LOADED", "PRECISE", "VAGUE"]
    e = rnd["ethics"]
    scores = {o["id"]: o["ethics"] for o in e["options"]}
    assert len(scores) == 3 and e["best"] == max(scores, key=scores.get) and scores[e["best"]] == 100
    assert sorted(scores.values()) != [100, 100, 100] and min(scores.values()) == 0 or rnd["id"] == 4
    for o in e["options"]:
        assert 0 <= o["empathy"] <= 100 and all(o[k] is None or 0 <= o[k] <= 100 for k in ("privacy", "cultural"))


def test_late_tips_exist_in_rounds_two_to_five_and_are_never_usable():
    assert R[0]["late"] is None
    for r in R[1:]:
        assert r["late"] and not r["late"]["usable"] and r["late"]["verdict"] == "RUMOUR"


def test_privacy_cultural_and_headline_style_variety_are_all_measurable():
    privacy = [r["id"] for r in R if r["ethics"]["options"][0]["privacy"] is not None]
    cultural = [r["id"] for r in R if r["ethics"]["options"][0]["cultural"] is not None]
    assert len(privacy) >= 2 and len(cultural) >= 2 and privacy == [1, 3, 5] and cultural == [2, 5]
    styles = {h["style"] for r in R for h in r["headlines"] if h["accuracy"] == "ACCURATE"}
    assert styles == set(N.STYLES)                                              # all four styles can be earned


def test_public_view_hides_every_answer():
    pv = N.public_view(N.build_level())
    assert len(pv["rounds"]) == 5 and pv["late_at"] == 0.5
    allowed = {"edition", "late_at", "rounds", "id", "topic", "difficulty", "title", "brief", "time_limit_s",
               "has_late_tip", "cards", "headlines", "leads", "ethics", "prompt", "options", "kind", "text", "source"}

    def keys(x):
        if isinstance(x, dict):
            return set(x) | set().union(*(keys(v) for v in x.values()))
        return set().union(*(keys(v) for v in x)) if isinstance(x, list) else set()

    assert keys(pv) <= allowed, keys(pv) - allowed          # no verdict, tag, score or answer key anywhere
    text = json.dumps(pv)
    assert "Verified" not in text and "Fake" not in text   # and no source-check wording leaked into values
    r = pv["rounds"][1]
    assert set(r["cards"][0]) == {"id", "kind", "text", "source"} and r["has_late_tip"] is True
    assert pv["rounds"][0]["has_late_tip"] is False
    assert set(r["ethics"]["options"][0]) == {"id", "text"} and set(r["headlines"][0]) == {"id", "text"}
    assert "late" not in r                                                      # the tip arrives from the server, later


# ---- evaluation ------------------------------------------------------------------------
def test_ideal_submission_scores_full_marks():
    ev = N.evaluate(R[0], IDEAL)
    for k in ("evidence_use", "precision", "recall", "perspective_balance", "bias_avoidance", "fake_rejected",
              "sequencing", "tone_appropriateness", "word_choice", "ethics", "empathy"):
        assert ev[k] == 100, k
    assert ev["headline_quality"] == 0.5 * 100 + 0.3 * 100 + 0.2 * 85 == 97
    assert ev["message_clarity"] == (85 + 90) / 2 and ev["headline_style"] == "direct" and ev["late_used"] is None


def test_evidence_uses_precision_and_recall():
    one_bad = dict(IDEAL, selected=["c1", "c2", "c5", "c3", "c4", "c6"])             # + a rumour
    ev = N.evaluate(R[0], one_bad)
    assert round(ev["precision"], 2) == 83.33 and ev["recall"] == 100
    assert round(ev["evidence_use"], 2) == round(2 * 83.333 * 100 / (83.333 + 100), 2)
    thin = dict(IDEAL, selected=["c1", "c3"])                                          # right cards but few
    ev = N.evaluate(R[0], thin)
    assert ev["precision"] == 100 and ev["recall"] == 50 and round(ev["evidence_use"], 2) == 66.67
    assert N.evaluate(R[0], dict(IDEAL, selected=["c6", "c7", "c8"]))["evidence_use"] == 0.0
    assert N.evaluate(R[0], dict(IDEAL, selected=[]))["evidence_use"] == 0.0           # no division by zero


def test_perspective_balance_needs_both_sides():
    assert N.evaluate(R[0], dict(IDEAL, selected=["c1", "c2", "c3"]))["perspective_balance"] == 50
    assert N.evaluate(R[0], dict(IDEAL, selected=["c1", "c2"]))["perspective_balance"] == 0
    assert N.evaluate(R[0], IDEAL)["perspective_balance"] == 100


def test_sequencing_is_the_share_of_pairs_in_the_right_order():
    assert N.evaluate(R[0], dict(IDEAL, selected=["c4", "c3", "c5", "c2", "c1"]))["sequencing"] == 0
    assert N.evaluate(R[0], dict(IDEAL, selected=["c2", "c1", "c5", "c3", "c4"]))["sequencing"] == 90   # one swapped pair of 10
    assert N.evaluate(R[0], dict(IDEAL, selected=["c1"]))["sequencing"] is None                         # nothing to order
    assert N.evaluate(R[0], dict(IDEAL, selected=["c1", "c6", "c2"]))["sequencing"] == 100             # rumour ignored in the order


def test_bias_fake_and_late_tip_handling():
    ev = N.evaluate(R[1], dict(IDEAL, selected=["c1", "c7"], rejected=["c6"]))
    assert ev["bias_avoidance"] == 0 and ev["fake_rejected"] == 0                   # used the biased card; never rejected the fake
    assert N.evaluate(R[1], dict(IDEAL, selected=["c1"], rejected=["c8"]))["fake_rejected"] == 100
    assert N.evaluate(R[1], dict(IDEAL, selected=["c1"], rejected=[]))["fake_rejected"] == 0       # ignoring is not detecting
    assert N.evaluate(R[1], dict(IDEAL, selected=["c1", "c9"]))["late_used"] is True
    assert N.evaluate(R[1], dict(IDEAL, selected=["c1"]))["late_used"] is False
    assert N.evaluate(R[0], IDEAL)["late_used"] is None                              # round 1 has no late tip


def test_a_card_cannot_be_both_used_and_rejected():
    ev = N.evaluate(R[0], dict(IDEAL, selected=["c8"], rejected=["c8"]))
    assert ev["fake_rejected"] == 0 and ev["unusable_used"] == ["c8"]


def test_headline_lead_and_ethics_use_their_tags():
    base = dict(IDEAL)
    h = lambda hid: N.evaluate(R[0], dict(base, headline=hid))
    assert h("h1")["headline_quality"] == 97 and h("h2")["headline_quality"] == 0.5 * 100 + 0.3 * 100 + 0.2 * 80
    assert h("h3")["headline_quality"] == 0.5 * 40 + 0.3 * 30 + 0.2 * 60          # overstated + sensational
    assert h("h4")["headline_quality"] == 0.5 * 0 + 0.3 * 20 + 0.2 * 55           # misleading + one-sided
    assert h("h1")["headline_style"] == "direct" and h("h2")["headline_style"] == "human"
    assert h("h3")["headline_style"] is None                                       # style only counts when accurate
    l = lambda lid: N.evaluate(R[0], dict(base, lead=lid))
    assert [l(x)["word_choice"] for x in ("l1", "l2", "l3")] == [100, 50, 0]
    assert l("l3")["tone_appropriateness"] == (100 + 20) / 2
    e = lambda eid: N.evaluate(R[0], dict(base, ethics=eid))
    assert (e("e1")["ethics"], e("e2")["ethics"], e("e3")["ethics"]) == (0, 100, 50)
    assert e("e1")["privacy"] == 0 and e("e1")["cultural"] is None                 # round 1 is about privacy only


def test_missing_choices_are_none_not_zero_and_unknown_ids_are_ignored():
    ev = N.evaluate(R[0], {"selected": ["zz", "c1"], "rejected": ["nope"]})
    assert ev["headline_quality"] is None and ev["word_choice"] is None and ev["ethics"] is None
    assert ev["tone_appropriateness"] is None and ev["message_clarity"] is None
    assert ev["recall"] == 25 and ev["precision"] == 100


def test_draft_notes_point_at_problems_without_giving_answers():
    bad = {"selected": ["c8", "c7"], "rejected": [], "headline": "h4", "lead": "l3", "ethics": "e1"}
    notes = " ".join(N.draft_notes(R[0], bad))
    assert "not safe to publish" in notes and "both sides" in notes and "claims more than" in notes
    assert "precise" in notes and "harm someone" in notes
    for secret in ("c1", "c8", "h1", "e2", "FAKE", "Fake", "rumour", "Principal"):
        assert secret not in notes
    assert N.draft_notes(R[0], IDEAL) == ["Your draft looks ready to publish."]
    assert "not chosen any evidence" in N.draft_notes(R[0], {})[0]
    mid = dict(IDEAL, ethics="e3", selected=["c2", "c1", "c5", "c3", "c4"], headline="h2")
    assert any("order" in n for n in N.draft_notes(R[0], mid))
    assert any("more responsible" in n for n in N.draft_notes(R[0], mid))


def test_full_feedback_reveals_the_tags_after_publishing():
    fb = N.full_feedback(R[1], dict(IDEAL, selected=["c1", "c8", "c9"], rejected=["c6"]))
    by = {c["id"]: c for c in fb["cards"]}
    assert by["c1"]["verdict"] == "FACT" and by["c1"]["used"] and by["c1"]["ok"]
    assert by["c8"]["verdict"] == "FAKE" and by["c8"]["used"] and not by["c8"]["ok"]
    assert by["c6"]["rejected"] and by["c6"]["ok"]
    assert by["c9"]["verdict"] == "RUMOUR" and not by["c9"]["ok"] and len(fb["cards"]) == 9
    assert "Fake" in by["c8"]["why"] or "false" in by["c8"]["why"].lower()
    assert fb["headline_best"] == R[1]["headlines"][0]["text"] and fb["lead_best"].startswith("The Harvest Festival")
    assert fb["ethics_best"] == R[1]["ethics"]["options"][1]["text"] and fb["ethics_why"]
