"""Idempotent seeding of skill categories (with default weights) and professions.
Existing rows are left untouched so admin edits are never overwritten by a re-seed."""
from ..career_matching.profiles import parse_profiles
from ..extensions import db
from ..models import Profession, ProfessionSkillWeight, SkillCategory
from ..scoring.config import DEFAULT_SKILL_WEIGHTS_BY_GAME, SKILLS


def seed_scoring():
    for key, name, stream in SKILLS:
        if SkillCategory.query.filter_by(skill_key=key).first():
            continue
        db.session.add(SkillCategory(skill_key=key, name=name, stream=stream, parameter_weights={}))
    db.session.flush()
    # Add each game's default weights to a skill only if that skill has no weights for the game yet,
    # so a game added later gets its defaults while admin edits are never overwritten.
    for cat in SkillCategory.query:
        merged = dict(cat.parameter_weights or {})
        for game, table in DEFAULT_SKILL_WEIGHTS_BY_GAME.items():
            if any(k.startswith(f"{game}.") for k in merged):
                continue
            merged.update({f"{game}.{p}": w for p, w in table.get(cat.skill_key, {}).items()})
        if merged != cat.parameter_weights:
            cat.parameter_weights = merged
    skill_ids = {c.skill_key: c.id for c in SkillCategory.query}
    for name, field, weights in parse_profiles():
        if Profession.query.filter_by(name=name).first():
            continue
        prof = Profession(name=name, field=field)
        db.session.add(prof)
        db.session.flush()
        for skill, w in weights.items():
            db.session.add(ProfessionSkillWeight(profession_id=prof.id, skill_id=skill_ids[skill], weight=w))
    db.session.commit()
