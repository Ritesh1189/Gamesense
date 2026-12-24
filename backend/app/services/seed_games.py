"""Idempotent seeding of the game catalogue and Test Tube Color Sorter levels.

Levels are generated deterministically (fixed seeds) and their optimal solution length is
computed by the reference solver, then stored in game_levels.config so the analytics never
has to trust the client.
"""
from ..extensions import db
from ..game_engine import algebrawl, bazaar, newsroom
from ..game_engine.tube_sorter import CAPACITY, generate_level
from ..models import Game, GameLevel

TTCS = "TEST_TUBE_COLOR_SORTER"

GAMES = [
    (TTCS, "Test Tube Color Sorter", "SCIENCE", "Sort the laboratory liquids so every tube holds one colour.", True),
    ("SUPER_ALGEBRAWL", "Super Algebrawl", "SCIENCE", "Reach each enemy's target number with maths cards.", True),
    ("BAZAAR_BOSS", "Bazaar Boss: Run Your Shop", "COMMERCE", "Run a shop for 10 days and finish with the best profit.", True),
    ("NEWSROOM_RUSH", "Newsroom Rush: Editor for a Day", "ARTS", "Verify facts and publish a fair news story.", True),
]

# (difficulty, colours, empty tubes). Order = progression.
TTCS_LEVELS = [
    ("EASY", 3, 2), ("EASY", 3, 2), ("EASY", 4, 2),
    ("MEDIUM", 5, 2), ("MEDIUM", 5, 1), ("MEDIUM", 6, 2),
    ("HARD", 6, 1), ("HARD", 7, 2), ("HARD", 7, 1), ("HARD", 8, 2),
]


def seed_games():
    for key, name, stream, desc, active in GAMES:
        g = Game.query.filter_by(game_key=key).first()
        if not g:
            db.session.add(Game(game_key=key, name=name, stream=stream, description=desc, is_active=active))
        elif active and not g.is_active:
            g.is_active = True  # a game that has been built is switched on by re-seeding
    db.session.flush()

    game = Game.query.filter_by(game_key=TTCS).one()
    for n, (diff, colours, empty) in enumerate(TTCS_LEVELS, start=1):
        key = f"LEVEL-{n:02d}"
        if GameLevel.query.filter_by(game_id=game.id, level_key=key).first():
            continue
        tubes, optimal = generate_level(colours, empty, seed=1000 + n)
        db.session.add(GameLevel(game_id=game.id, level_key=key, difficulty=diff, config={
            "tubes": tubes, "capacity": CAPACITY, "colours": colours,
            "optimal_moves": optimal, "optimal_exact": True,
        }))
    db.session.commit()

    alg = Game.query.filter_by(game_key="SUPER_ALGEBRAWL").one()
    for n in range(1, len(algebrawl.LEVEL_PLANS) + 1):
        key = f"LEVEL-{n:02d}"
        if GameLevel.query.filter_by(game_id=alg.id, level_key=key).first():
            continue
        cfg = algebrawl.generate_level(n)
        db.session.add(GameLevel(game_id=alg.id, level_key=key, difficulty=cfg.pop("difficulty"), config=cfg))
    db.session.commit()

    shop = Game.query.filter_by(game_key="BAZAAR_BOSS").one()
    for n in range(1, len(bazaar.SCENARIOS) + 1):
        key = f"LEVEL-{n:02d}"
        if GameLevel.query.filter_by(game_id=shop.id, level_key=key).first():
            continue
        cfg = bazaar.generate_scenario(n)
        db.session.add(GameLevel(game_id=shop.id, level_key=key, difficulty=cfg.pop("difficulty"), config=cfg))
    db.session.commit()

    paper = Game.query.filter_by(game_key="NEWSROOM_RUSH").one()
    if not GameLevel.query.filter_by(game_id=paper.id, level_key="LEVEL-01").first():
        # One edition of five rounds ramping from easy to hard. It counts as HARD because it includes hard
        # rounds, and an edition only counts once all five rounds are published.
        db.session.add(GameLevel(game_id=paper.id, level_key="LEVEL-01", difficulty="HARD", config=newsroom.build_level()))
    db.session.commit()
