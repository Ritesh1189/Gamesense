"""Fixed wording used by the report: labels, formatting, improvement tips, career exploration ideas, methodology.

Everything student-specific in a report comes from saved gameplay records. The text here is general guidance
(what a skill means, what to practise, what to try next); it is never presented as a measured result.
"""
TTCS, ALG, BAZ, NEWS = "TEST_TUBE_COLOR_SORTER", "SUPER_ALGEBRAWL", "BAZAAR_BOSS", "NEWSROOM_RUSH"
GAME_ORDER = [TTCS, ALG, BAZ, NEWS]
STREAM_ORDER = ["SCIENCE", "COMMERCE", "ARTS"]

GAME_INFO = {
    TTCS: {"name": "Test Tube Color Sorter", "stream": "SCIENCE", "activity_word": "levels", "total_label": "10 levels",
           "what": "Sort mixed laboratory liquids so that every tube holds one colour, planning the pours ahead."},
    ALG: {"name": "Super Algebrawl", "stream": "SCIENCE", "activity_word": "levels", "total_label": "9 levels",
          "what": "Combine unit numbers with maths cards to reach each enemy's exact target number."},
    BAZ: {"name": "Bazaar Boss: Run Your Shop", "stream": "COMMERCE", "activity_word": "shop scenarios", "total_label": "3 scenarios of 10 days",
          "what": "Run a small shop for 10 days: buy stock, set prices, use loans wisely and keep cash positive."},
    NEWS: {"name": "Newsroom Rush: Editor for a Day", "stream": "ARTS", "activity_word": "newspaper editions", "total_label": "1 edition of 5 rounds",
           "what": "Check sources, reject fake and biased cards, choose a fair headline and make an ethical call before the deadline."},
}

# The measurements shown for each game on page 3 (only those that have enough data are given a value).
KEY_PARAMS = {
    TTCS: ["step_efficiency", "planning_horizon", "invalid_move_attempts", "working_memory", "persistence"],
    ALG: ["operation_efficiency", "target_mismatch_rate", "multi_step_depth", "numerical_working_memory", "adaptive_strategy"],
    BAZ: ["profit_margin", "cost_efficiency", "stock_accuracy", "pricing_strategy", "calculation_accuracy"],
    NEWS: ["evidence_use", "fake_card_detection", "source_verification_rate", "ethical_choice_score", "perspective_balance"],
}

# The one "accuracy" figure per game, where the game has one: (parameter, label, invert?)
ACCURACY = {
    TTCS: ("step_efficiency", "Step efficiency (best possible moves / moves used)", False),
    ALG: ("target_mismatch_rate", "Attacks that hit the target exactly", True),
    BAZ: ("calculation_accuracy", "Profit-forecast checks answered correctly", False),
    NEWS: ("evidence_use", "Evidence choice accuracy", False),
}

LABELS = {
    "step_efficiency": "Step efficiency", "planning_horizon": "Planning (clean-move streak)", "invalid_move_attempts": "Rule-breaking pours",
    "working_memory": "Working memory", "persistence": "Persistence", "operation_efficiency": "Equation efficiency",
    "target_mismatch_rate": "Attacks off target", "multi_step_depth": "Multi-step depth", "numerical_working_memory": "Number memory",
    "adaptive_strategy": "Changing approach after a miss", "profit_margin": "Profit margin", "cost_efficiency": "Buying at good prices",
    "stock_accuracy": "Stock matched to demand", "pricing_strategy": "Pricing", "calculation_accuracy": "Profit-forecast accuracy",
    "evidence_use": "Choosing the right evidence", "fake_card_detection": "Spotting fake cards", "source_verification_rate": "Checking sources first",
    "ethical_choice_score": "Ethical choices", "perspective_balance": "Showing both sides",
}


def label(key):
    return LABELS.get(key, key.replace("_", " ").capitalize())


def fmt_value(game, key, raw):
    """Human-readable raw value with its unit. None -> 'Not enough data'."""
    if raw is None:
        return "Not enough data"
    if key.endswith("_time"):
        return f"{raw:.1f} s"
    if game == TTCS and key == "planning_horizon":
        return f"{raw:.1f} moves"
    if key in ("multi_step_depth", "strategic_planning_horizon"):
        return f"{raw:.0f} steps"
    if key in ("invalid_move_attempts", "undo_count", "total_moves", "constraint_violations", "revision_count"):
        return f"{raw:.0f}" if raw == int(raw) else f"{raw:.1f}"
    if key == "stockout_count":
        return f"{raw:.1f} per 10 days"
    return f"{raw:.0f}%"


BANDS = [(80, "Strong"), (60, "Good"), (40, "Developing"), (0, "Needs practice")]


def band(score):
    for floor, name in BANDS:
        if score >= floor:
            return name
    return "Needs practice"


HOW_TO_READ = [
    "Scores run from 0 to 100 and describe how you played in these games, not how clever you are.",
    "Strong is 80 or more, Good is 60-79, Developing is 40-59 and Needs practice is below 40.",
    "A skill is shown only when your games gave enough evidence. Otherwise the report says Not enough data.",
    "Scores are capped on easy levels and reduced when hints were used, so they show what you did on your own.",
    "Playing more games, and replaying them, makes the picture clearer.",
]

SKILL_TIPS = {
    "logical_reasoning": ("Try logic puzzles such as Sudoku, grid puzzles or Kakuro.", "Solve one logic puzzle a day for a week and explain each step out loud."),
    "mathematical_reasoning": ("Practise mental maths and number puzzles such as 24-game cards.", "Make a target number from four given numbers three times a day."),
    "planning": ("Play chess or other strategy games where you must think several moves ahead.", "Before each move in a puzzle, write the next three moves you expect to make."),
    "problem_solving": ("Break big problems into small steps; try escape-room style puzzles with friends.", "Pick one problem a day and list two different ways to solve it before starting."),
    "adaptability": ("Join a project where plans change, like a school event or a team game.", "After a mistake, write one thing you will do differently next time."),
    "memory": ("Practise recalling lists, maps and numbers without looking.", "Study a short list for one minute, hide it, and write down as much as you can."),
    "analytical_thinking": ("Compare two things in a table: what is the same, what is different, and why.", "Pick a news chart each day and write one thing it shows and one thing it hides."),
    "financial_planning": ("Plan a small budget for a school event or your own pocket money.", "Track every rupee you spend for a week and find one thing you could have saved on."),
    "budget_management": ("Keep a simple income and spending notebook.", "Set a weekly limit for snacks or games and see if you can stay under it."),
    "risk_management": ("Think about what could go wrong before a decision, and what you would do about it.", "For one decision this week, write the best case, the worst case and a backup plan."),
    "decision_making": ("Practise choosing between options by listing the pros and cons.", "Write the reasons for three everyday choices before you make them."),
    "business_strategy": ("Visit a local shop and notice how it chooses prices and products.", "Invent a tiny stall idea and write its costs, price and how many it must sell to profit."),
    "numerical_accuracy": ("Check your calculations a second way, for example by estimating first.", "Do five bill or change calculations by hand each day and check them with a calculator."),
    "communication": ("Explain a topic you like to a family member in two minutes.", "Write a five-sentence summary of something you read, then read it aloud."),
    "critical_thinking": ("Ask who said it, how they know and what they might gain before believing a claim.", "Pick one viral message and find two reliable sources that confirm or deny it."),
    "research": ("Practise finding the same fact in two different trustworthy sources.", "Choose a question you are curious about and note where each answer came from."),
    "creativity": ("Try creative writing, drawing or designing something new each week.", "Write three different headlines for the same story, each in a different style."),
    "social_awareness": ("Talk with people from different backgrounds and listen to how they see things.", "Next time there is a disagreement, write what each person needs, not just what they said."),
    "ethical_reasoning": ("Discuss everyday dilemmas: what is fair, who could be hurt, who decides?", "For one choice this week, ask: would I be fine if everyone knew what I did?"),
    "time_management": ("Use a timer for homework blocks and plan the order of tasks.", "Write a plan with times for tomorrow's tasks and check afterwards how close you came."),
}

FIELD_ACTIVITIES = {
    "Science & Engineering": "Visit a science fair or workshop and ask an engineer how they use maths every day.",
    "Science & Research": "Join a school science club and design a small experiment with a question you care about.",
    "Healthcare & Science": "Talk to a pharmacist or lab technician about a typical day at work.",
    "Science & Law": "Read about how forensic science helped solve a famous case, then discuss it with a teacher.",
    "Science & Society": "Do a small environment project, such as testing water or measuring waste at school.",
    "Data & Technology": "Try a beginner coding or spreadsheet project, such as charting your own game scores.",
    "Mathematics": "Explore a maths challenge or olympiad practice and note which problems you enjoy.",
    "Finance & Mathematics": "Learn how interest and probability work with a simple savings calculator.",
    "Engineering": "Build something small (a bridge from paper, a simple circuit) and note what you enjoyed.",
    "Commerce & Finance": "Keep a mock bank book for a month and talk to an accountant or banker about their work.",
    "Business": "Plan a tiny school stall: costs, price, and how you would find customers.",
    "Commerce & Research": "Read a short article on how prices change and write what you think caused it.",
    "Media & Communication": "Write a short school-newsletter article using only facts you have checked.",
    "Law & Society": "Watch or attend a school debate and practise arguing both sides of a question.",
    "Human Sciences": "Read about how people make decisions and interview a counsellor or teacher.",
    "Education": "Teach a younger student a topic you know well and ask what helped them learn.",
    "Humanities": "Visit a museum or heritage site and write what you learned from two different sources.",
    "Public Service": "Learn how a local council works and attend or read about one public meeting.",
}
GENERIC_ACTIVITY = "Talk to someone who works in this field and ask what a normal day looks like."

METHODOLOGY = [
    "Each game records what you do (moves, choices, timing) while you play. The report is made only from those saved records.",
    "Every game turns about 20 behaviours into 0-100 scores using documented rules; the rules are listed in the GameSense scoring guide.",
    "Skill scores are weighted averages of the behaviours that relate to the skill, and need enough evidence before they are shown.",
    "Career ideas compare your skill profile with an assumed profile for each career. A career needs at least half of its skills measured.",
]
LIMITATIONS = [
    "This is an exploration tool, not a test. It does not measure intelligence and does not predict success in any career.",
    "The scoring rules and career profiles are design assumptions that have not yet been validated on large groups of students.",
    "A few behaviours (for example planning and undo patterns) are indirect indicators, not direct measurements.",
    "Results come from a small number of short games and can change a lot when you play again.",
    "Your interests, school marks, family guidance and teacher advice matter as much as this report.",
]
DISCLAIMER = ("Career matches are exploration ideas based on how your gameplay compares with assumed profession profiles. "
              "They are not aptitude scores and do not predict career success. No stream limits your future options.")
