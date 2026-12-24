"""Rule-based profession matching (pure functions, no DB).

Match = sum(weight * skill_score) / sum(weight), over the profession's skills that the student
has actually been measured on. A profession is only suggested when the measured skills cover at
least MIN_EVIDENCE_COVERAGE of its total weight, so a student is never matched on a handful of
skills while most of the profile is unknown.

This is an "exploration match": similarity between a game-derived skill profile and an assumed
profession profile. It is NOT an aptitude score or a prediction of career success.
"""
from ..scoring.config import MIN_EVIDENCE_COVERAGE

STRONG = 70.0  # skill score from which we call it a demonstrated strength

# Which stream's game can add evidence for a skill we have not measured yet.
EXPLORE_HINT = {"SCIENCE": "Science games", "COMMERCE": "the Commerce game", "ARTS": "the Arts game"}


def match_professions(skill_scores, professions, skill_streams, limit=5):
    """
    skill_scores:  {skill_key: score 0-100 or None}
    professions:   [{"name", "field", "weights": {skill_key: weight}}]
    skill_streams: {skill_key: stream}
    Returns up to `limit` dicts sorted by match score, each with a full explanation.
    """
    measured = {k: v for k, v in skill_scores.items() if v is not None}
    out = []
    for p in professions:
        total_w = sum(p["weights"].values())
        used = {k: w for k, w in p["weights"].items() if k in measured}
        used_w = sum(used.values())
        if not total_w or used_w / total_w < MIN_EVIDENCE_COVERAGE:
            continue
        score = sum(w * measured[k] for k, w in used.items()) / used_w
        contributions = sorted(
            ({"skill": k, "score": round(measured[k], 1), "weight": w,
              "contribution": round(w * measured[k] / used_w, 1)} for k, w in used.items()),
            key=lambda c: -c["contribution"])
        missing = [k for k in p["weights"] if k not in measured]
        out.append({
            "profession": p["name"], "field": p["field"], "match_score": round(score, 1),
            "evidence_coverage": round(used_w / total_w * 100),
            "contributing_skills": contributions,
            "strengths": [c["skill"] for c in contributions if c["score"] >= STRONG],
            "to_explore": [{"skill": k, "how": f"Play {EXPLORE_HINT.get(skill_streams.get(k), 'more games')} to add evidence"}
                           for k in missing],
        })
    out.sort(key=lambda r: (-r["match_score"], r["profession"]))
    return out[:limit]
