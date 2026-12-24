"""Scoring configuration. Every number here is a documented design assumption (docs/scoring.md).

Parameter normalisation rules live here (code, versioned by SCORING_VERSION).
Skill weights and profession weights live in the DATABASE so admins can change them
without a code change; the defaults below only seed that database.
"""
from . import normalize as N

SCORING_VERSION = "v1"
RAW_VERSION = "raw-v1"

# Safeguard: a high score on easy levels must not look like strong ability.
# Parameter scores are capped by the hardest difficulty the student actually completed.
DIFFICULTY_CAP = {"EASY": 70.0, "MEDIUM": 85.0, "HARD": 100.0}

# Safeguard: leaning on hints should not earn full credit for reasoning skills.
# factor = max(HINT_FLOOR, 1 - HINT_PENALTY * hints_per_completed_level)
HINT_PENALTY, HINT_FLOOR = 0.15, 0.40
HINT_SENSITIVE_SKILLS = {"planning", "problem_solving", "logical_reasoning", "analytical_thinking"}

# A skill/profession score needs at least this share of its total weight backed by data.
MIN_EVIDENCE_COVERAGE = 0.5
# A session with no completed level is not scored at all.
MIN_COMPLETED_LEVELS = 1

# ---- Test Tube Color Sorter parameter rules --------------------------------------------
# Each rule: (raw, ctx) -> 0-100 or None. ctx carries difficulty-dependent context:
#   completed, mean_optimal (optimal moves per completed level), total_moves, raw (all raw values)
# kind documents the normalisation family. `informational` parameters are recorded and shown
# but not scored on their own (they feed other rules, or have no agreed good/bad direction).
TTCS = "TEST_TUBE_COLOR_SORTER"


def _share(r):
    """A 0-1 share -> 0-100 score (None stays None)."""
    return None if r is None else N.ratio_pct(r * 100)


TTCS_RULES = {
    "first_move_time": ("time_band", lambda x, c: N.band(x, 0.3, 3, 20, 60)),
    "avg_decision_time": ("time_band", lambda x, c: N.band(x, 0.3, 2, 10, 40)),
    # Difficulty-dependent: streak of clean moves relative to how long a level needs to be.
    "planning_horizon": ("difficulty_dependent", lambda x, c: _share(N.rate(x, c["mean_optimal"]))),
    # Difficulty-dependent: seconds spent per optimal move (longer levels naturally take longer).
    "level_completion_time": ("difficulty_dependent",
                              lambda x, c: N.band(N.rate(x, c["mean_optimal"]), 0.5, 2, 10, 40)),
    "step_efficiency": ("ratio", lambda x, c: N.ratio_pct(x)),
    "total_moves": ("informational", None),
    "optimal_moves": ("informational", None),
    "redundant_moves": ("lower_is_better",
                        lambda x, c: N.lower_is_better(N.rate(x, c["total_moves"]), 0, 0.30)),
    "helper_tube_usage": ("time_band", lambda x, c: N.band(x, 0, 20, 60, 100)),  # moderate use is best
    "board_exploration": ("ratio", lambda x, c: N.ratio_pct(x)),
    "invalid_move_attempts": ("lower_is_better",
                              lambda x, c: N.lower_is_better(
                                  N.rate(x, (c["total_moves"] or 0) + x) if x is not None else None, 0, 0.5)),
    "undo_count": ("informational", None),  # neither good nor bad on its own
    "move_reversal": ("lower_is_better", lambda x, c: N.lower_is_better(N.rate(x, c["total_moves"]), 0, 0.25)),
    "deadlock_rate": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 15)),
    "recovery_time": ("lower_is_better", lambda x, c: N.lower_is_better(x, 5, 60)),
    "error_adaptation": ("ratio", lambda x, c: N.ratio_pct(x)),
    "working_memory": ("ratio", lambda x, c: N.ratio_pct(x)),
    "undo_pattern": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 100)),  # impulsive-undo share
    "persistence": ("ratio", lambda x, c: N.ratio_pct(x)),
    "cognitive_fatigue": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 100)),  # % slow-down
}

# ---- Super Algebrawl parameter rules -----------------------------------------------------
ALG = "SUPER_ALGEBRAWL"

ALG_RULES = {
    "arithmetic_response_time": ("time_band", lambda x, c: N.band(x, 0.3, 1.5, 8, 30)),
    "total_operations": ("informational", None),
    "optimal_equation_path": ("informational", None),
    "operation_efficiency": ("ratio", lambda x, c: N.ratio_pct(x)),
    # Preference for multiplicative / power operations; 40% of steps or more counts as full marks.
    "nonlinear_math_preference": ("higher_is_better", lambda x, c: N.higher_is_better(x, 0, 40)),
    "multi_step_depth": ("higher_is_better", lambda x, c: N.higher_is_better(x, 1, 3)),
    "constraint_violations": ("lower_is_better",
                              lambda x, c: N.lower_is_better(
                                  N.rate(x, (c["total_moves"] or 0) + x) if x is not None else None, 0, 0.4)),
    "undo_count": ("informational", None),
    "strategic_undo_ratio": ("ratio", lambda x, c: N.ratio_pct(x)),
    "target_mismatch_rate": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 70)),
    "error_recovery_time": ("lower_is_better", lambda x, c: N.lower_is_better(x, 10, 120)),
    "avg_calculation_time": ("time_band", lambda x, c: N.band(x, 1, 4, 40, 150)),
    "session_persistence": ("ratio", lambda x, c: N.ratio_pct(x)),
    "numerical_working_memory": ("ratio", lambda x, c: N.ratio_pct(x)),
    "level_completion_time": ("difficulty_dependent",
                              lambda x, c: N.band(N.rate(x, c["mean_optimal"]), 1, 8, 40, 150)),
    "immediate_backtracking": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 50)),
    "strategic_planning_horizon": ("higher_is_better", lambda x, c: N.higher_is_better(x, 1, 3)),
    "adaptive_strategy": ("ratio", lambda x, c: N.ratio_pct(x)),
    "unit_resource_management": ("ratio", lambda x, c: N.ratio_pct(x)),
    "cognitive_fatigue": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 100)),
}

# ---- Bazaar Boss parameter rules ---------------------------------------------------------
BAZ = "BAZAAR_BOSS"

BAZ_RULES = {
    "first_decision_time": ("time_band", lambda x, c: N.band(x, 0.5, 3, 25, 90)),
    "avg_decision_time": ("time_band", lambda x, c: N.band(x, 0.3, 2, 15, 60)),
    "budget_adherence": ("ratio", lambda x, c: N.ratio_pct(x)),
    "profit_margin": ("higher_is_better", lambda x, c: N.higher_is_better(x, 0, 30)),      # 30% margin = full marks
    "cost_efficiency": ("ratio", lambda x, c: N.ratio_pct(x)),
    "stock_accuracy": ("ratio", lambda x, c: N.ratio_pct(x)),
    "stockout_count": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 12)),       # per 10 days (40 product-days)
    "wastage_rate": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 25)),
    "pricing_strategy": ("ratio", lambda x, c: N.ratio_pct(x)),
    "planning_horizon": ("ratio", lambda x, c: N.ratio_pct(x)),
    "loan_usage": ("informational", None),                                                  # borrowing is not good or bad alone
    "risk_taking_index": ("time_band", lambda x, c: N.band(x, 0, 20, 60, 100)),            # moderate risk is best
    "event_response_time": ("time_band", lambda x, c: N.band(x, 0.5, 3, 30, 120)),
    # Never changing prices is not a failure (a fair price can stay fair), so it earns 40; adapting moderately earns
    # up to 100; flip-flopping on almost every price falls back toward 40.
    "strategy_change_rate": ("time_band", lambda x, c: None if x is None else 40 + 0.6 * N.band(x, 0, 15, 60, 100)),
    "loss_recovery": ("ratio", lambda x, c: N.ratio_pct(x)),
    "undo_count": ("informational", None),
    "calculation_accuracy": ("ratio", lambda x, c: N.ratio_pct(x)),
    "information_use": ("ratio", lambda x, c: N.ratio_pct(x)),
    "persistence": ("ratio", lambda x, c: N.ratio_pct(x)),
    "cognitive_fatigue": ("lower_is_better", lambda x, c: N.lower_is_better(x, 0, 100)),
}

# ---- Newsroom Rush parameter rules -------------------------------------------------------
NEWS = "NEWSROOM_RUSH"

NEWS_RULES = {
    "headline_quality": ("ratio", lambda x, c: N.ratio_pct(x)),
    "tone_appropriateness": ("ratio", lambda x, c: N.ratio_pct(x)),
    "story_sequencing": ("ratio", lambda x, c: N.ratio_pct(x)),
    "word_choice_accuracy": ("ratio", lambda x, c: N.ratio_pct(x)),
    "message_clarity": ("ratio", lambda x, c: N.ratio_pct(x)),
    "fake_card_detection": ("ratio", lambda x, c: N.ratio_pct(x)),
    "source_verification_rate": ("ratio", lambda x, c: N.ratio_pct(x)),
    "evidence_use": ("ratio", lambda x, c: N.ratio_pct(x)),
    "perspective_balance": ("ratio", lambda x, c: N.ratio_pct(x)),
    "bias_avoidance": ("ratio", lambda x, c: N.ratio_pct(x)),
    "ethical_choice_score": ("ratio", lambda x, c: N.ratio_pct(x)),
    "empathy_index": ("ratio", lambda x, c: N.ratio_pct(x)),
    "privacy_awareness": ("ratio", lambda x, c: N.ratio_pct(x)),
    "cultural_sensitivity": ("ratio", lambda x, c: N.ratio_pct(x)),
    "responsibility_under_pressure": ("ratio", lambda x, c: N.ratio_pct(x)),
    "first_action_time": ("time_band", lambda x, c: N.band(x, 0.5, 2, 20, 90)),
    "avg_decision_time": ("time_band", lambda x, c: N.band(x, 0.3, 1.5, 12, 45)),
    # % of the round's time still left at publish. Rushing out with almost all the time unused, or running
    # out of time, both lose marks; 15-60% left is full marks.
    "deadline_management": ("time_band", lambda x, c: N.band(x, 0, 15, 60, 95)),
    "revision_count": ("informational", None),      # revising is neither good nor bad on its own
    "creative_variety": ("ratio", lambda x, c: N.ratio_pct(x)),
}

GAME_RULES = {TTCS: TTCS_RULES, ALG: ALG_RULES, BAZ: BAZ_RULES, NEWS: NEWS_RULES}

# Which raw parameters give the "optimal work" and "actions taken" a game's rules are measured against.
CONTEXT_KEYS = {TTCS: {"optimal": "optimal_moves", "actions": "total_moves"},
                ALG: {"optimal": "optimal_equation_path", "actions": "total_operations"},
                BAZ: {"optimal": None, "actions": None},
                NEWS: {"optimal": None, "actions": None}}   # Bazaar Boss has no "optimal move count" to compare with

# ---- Skill catalogue (all streams) and default parameter weights -----------------------
# (skill_key, display name, stream). Skills of games that are not built yet simply have no
# weights and therefore show "Not enough data".
SKILLS = [
    ("logical_reasoning", "Logical Reasoning", "SCIENCE"),
    ("mathematical_reasoning", "Mathematical Reasoning", "SCIENCE"),
    ("planning", "Planning", "SCIENCE"),
    ("problem_solving", "Problem-Solving", "SCIENCE"),
    ("adaptability", "Adaptability", "SCIENCE"),
    ("memory", "Memory", "SCIENCE"),
    ("analytical_thinking", "Analytical Thinking", "SCIENCE"),
    ("financial_planning", "Financial Planning", "COMMERCE"),
    ("budget_management", "Budget Management", "COMMERCE"),
    ("risk_management", "Risk Management", "COMMERCE"),
    ("decision_making", "Decision-Making", "COMMERCE"),
    ("business_strategy", "Business Strategy", "COMMERCE"),
    ("numerical_accuracy", "Numerical Accuracy", "COMMERCE"),
    ("communication", "Communication", "ARTS"),
    ("critical_thinking", "Critical Thinking", "ARTS"),
    ("research", "Research", "ARTS"),
    ("creativity", "Creativity", "ARTS"),
    ("social_awareness", "Social Awareness", "ARTS"),
    ("ethical_reasoning", "Ethical Reasoning", "ARTS"),
    ("time_management", "Time Management", "ARTS"),
]

# "<GAME>.<parameter>" -> weight. Rationale for each group is in docs/scoring.md.
DEFAULT_SKILL_WEIGHTS = {
    "planning": {"planning_horizon": 3, "step_efficiency": 2, "first_move_time": 1, "avg_decision_time": 1},
    "problem_solving": {"step_efficiency": 3, "redundant_moves": 2, "helper_tube_usage": 1,
                        "board_exploration": 1, "level_completion_time": 1},
    "logical_reasoning": {"step_efficiency": 2, "invalid_move_attempts": 3, "move_reversal": 1, "redundant_moves": 1},
    "adaptability": {"error_adaptation": 3, "recovery_time": 2, "deadlock_rate": 2, "persistence": 1,
                     "undo_pattern": 1, "cognitive_fatigue": 1},
    "memory": {"working_memory": 4, "invalid_move_attempts": 1},
    "analytical_thinking": {"planning_horizon": 2, "step_efficiency": 2, "avg_decision_time": 1,
                            "board_exploration": 1, "move_reversal": 1},
}


ALG_SKILL_WEIGHTS = {
    "mathematical_reasoning": {"operation_efficiency": 3, "target_mismatch_rate": 2, "multi_step_depth": 2,
                               "nonlinear_math_preference": 1, "arithmetic_response_time": 1, "constraint_violations": 1},
    "logical_reasoning": {"constraint_violations": 2, "operation_efficiency": 2, "target_mismatch_rate": 1,
                          "adaptive_strategy": 1},
    "problem_solving": {"operation_efficiency": 2, "unit_resource_management": 2, "multi_step_depth": 1,
                        "strategic_planning_horizon": 1},
    "planning": {"strategic_planning_horizon": 3, "immediate_backtracking": 1, "avg_calculation_time": 1},
    "adaptability": {"adaptive_strategy": 3, "error_recovery_time": 2, "session_persistence": 1, "cognitive_fatigue": 1},
    "memory": {"numerical_working_memory": 4},
    "analytical_thinking": {"multi_step_depth": 2, "operation_efficiency": 1, "avg_calculation_time": 1,
                            "strategic_planning_horizon": 1},
    "numerical_accuracy": {"target_mismatch_rate": 3, "constraint_violations": 2, "operation_efficiency": 2},
}
BAZ_SKILL_WEIGHTS = {
    "financial_planning": {"profit_margin": 2, "cost_efficiency": 2, "planning_horizon": 2, "stock_accuracy": 2,
                           "stockout_count": 1},
    "budget_management": {"budget_adherence": 3, "cost_efficiency": 2, "wastage_rate": 2, "profit_margin": 1},
    "risk_management": {"risk_taking_index": 3, "loss_recovery": 2, "budget_adherence": 1},
    "decision_making": {"pricing_strategy": 3, "information_use": 2, "first_decision_time": 1,
                        "avg_decision_time": 1, "event_response_time": 1},
    "business_strategy": {"profit_margin": 2, "pricing_strategy": 2, "stock_accuracy": 1,
                          "strategy_change_rate": 1, "planning_horizon": 1},
    "numerical_accuracy": {"calculation_accuracy": 4, "stock_accuracy": 1, "cost_efficiency": 1},
    "adaptability": {"loss_recovery": 3, "event_response_time": 1, "strategy_change_rate": 1,
                     "persistence": 1, "cognitive_fatigue": 1},
    "analytical_thinking": {"pricing_strategy": 2, "stock_accuracy": 1, "information_use": 1},
}
NEWS_SKILL_WEIGHTS = {
    "communication": {"headline_quality": 2, "word_choice_accuracy": 2, "message_clarity": 2, "story_sequencing": 2,
                      "tone_appropriateness": 1},
    "critical_thinking": {"fake_card_detection": 3, "bias_avoidance": 2, "evidence_use": 2,
                          "source_verification_rate": 2, "perspective_balance": 1},
    "research": {"source_verification_rate": 3, "evidence_use": 2, "perspective_balance": 2, "first_action_time": 1},
    "creativity": {"creative_variety": 3, "headline_quality": 2, "word_choice_accuracy": 1},
    "social_awareness": {"empathy_index": 3, "cultural_sensitivity": 3, "privacy_awareness": 2, "perspective_balance": 1},
    "ethical_reasoning": {"ethical_choice_score": 3, "privacy_awareness": 2, "responsibility_under_pressure": 2,
                          "bias_avoidance": 1},
    "time_management": {"deadline_management": 3, "avg_decision_time": 1, "first_action_time": 1},
}
DEFAULT_SKILL_WEIGHTS_BY_GAME = {TTCS: DEFAULT_SKILL_WEIGHTS, ALG: ALG_SKILL_WEIGHTS, BAZ: BAZ_SKILL_WEIGHTS, NEWS: NEWS_SKILL_WEIGHTS}
