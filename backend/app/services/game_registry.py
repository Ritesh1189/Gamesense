"""Per-game plumbing for the shared telemetry API: which events a game may send, how its
sessions are analysed, and what level data the browser may see. Adding a game = one entry here."""
from ..analytics import algebrawl_params, bazaar_params, newsroom_params, tube_params

TTCS = "TEST_TUBE_COLOR_SORTER"
ALG = "SUPER_ALGEBRAWL"
BAZAAR = "BAZAAR_BOSS"
NEWSROOM = "NEWSROOM_RUSH"


def _public_tube_level(level):
    return {"tubes": level.config["tubes"], "capacity": level.config["capacity"]}


def _public_alg_level(level):
    """Everything the player sees. Optimal solutions stay on the server."""
    c = level.config
    return {"allowed_ops": c["allowed_ops"], "king_hp": c["king_hp"],
            "waves": [{"boss": w["boss"], "phases": [{"squad": p["squad"], "target": p["target"]} for p in w["phases"]]}
                      for w in c["waves"]]}


def _public_bazaar_level(level):
    """The market the student plays in. (The whole 10-day scenario is deterministic and shared by all
    students; nothing here reveals a 'best' strategy.)"""
    return dict(level.config)


def _public_newsroom_level(level):
    from ..game_engine import newsroom
    return newsroom.public_view(level.config)


REGISTRY = {
    TTCS: {
        "events": {"LEVEL_START", "POUR", "INVALID_MOVE", "UNDO", "RESTART", "HINT_USED", "LEVEL_COMPLETE", "MEMORY_PROBE"},
        "extract": tube_params.extract,
        "keys": tube_params.PARAMETER_KEYS,
        "public_level": _public_tube_level,
    },
    ALG: {
        "events": {"LEVEL_START", "BATTLE_START", "START_UNIT", "EQUATION_STEP", "INVALID_STEP", "UNDO",
                   "ATTACK", "RESTART", "HINT_USED", "LEVEL_COMPLETE", "MEMORY_PROBE"},
        "extract": algebrawl_params.extract,
        "keys": algebrawl_params.PARAMETER_KEYS,
        "public_level": _public_alg_level,
    },
    BAZAAR: {
        "events": {"LEVEL_START", "DAY_START", "MARKET_VIEW", "BUY", "UNDO_BUY", "SET_PRICE", "TAKE_LOAN",
                   "REPAY_LOAN", "CALC_CHECK", "END_DAY", "RESTART", "LEVEL_COMPLETE"},
        "extract": bazaar_params.extract,
        "keys": bazaar_params.PARAMETER_KEYS,
        "public_level": _public_bazaar_level,
    },
    NEWSROOM: {
        # ROUND_START, INVESTIGATE, LATE_CARD_SHOWN, DRAFT_SUBMIT and PUBLISH are written by the server
        # (routes/newsroom.py) and can never be sent by the browser.
        "events": {"LEVEL_START", "CARD_USE", "CARD_REJECT", "CARD_CLEAR", "HEADLINE_CHOOSE", "LEAD_CHOOSE",
                   "ORDER_CHANGE", "ETHICS_CHOOSE", "RESTART", "LEVEL_COMPLETE"},
        "extract": newsroom_params.extract,
        "keys": newsroom_params.PARAMETER_KEYS,
        "public_level": _public_newsroom_level,
    },
}
