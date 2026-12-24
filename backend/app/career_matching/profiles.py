"""Default profession skill profiles (seed data for professions / profession_skill_weights).

Format per line: "Profession | field | skill:weight, skill:weight ...". Weights run 1 (minor) to 4
(central). They are INITIAL DESIGN ASSUMPTIONS written for exploration, not validated aptitude
measures; admins can edit them (PUT /api/admin/scoring-config). See docs/scoring.md.
"""
_ABBR = {
    "lr": "logical_reasoning", "mr": "mathematical_reasoning", "pl": "planning", "ps": "problem_solving",
    "ad": "adaptability", "me": "memory", "an": "analytical_thinking", "fp": "financial_planning",
    "bm": "budget_management", "rm": "risk_management", "dm": "decision_making", "bs": "business_strategy",
    "na": "numerical_accuracy", "co": "communication", "ct": "critical_thinking", "re": "research",
    "cr": "creativity", "sa": "social_awareness", "er": "ethical_reasoning", "tm": "time_management",
}

_RAW = """
Chemical Engineer|Science & Engineering|ps3 an3 lr2 mr2 pl1
Research Scientist|Science & Research|an3 ps2 lr2 re2 ct1
Pharmacist|Healthcare & Science|na3 me2 an2 ps1
Biotechnologist|Science & Research|an3 ps2 re2 lr1 me1
Forensic Scientist|Science & Law|an3 ct2 ps2 me1 er1
Laboratory Technician|Healthcare & Science|me2 ps2 pl1 an1 na1
Environmental Scientist|Science & Society|an2 ps2 re2 sa1 pl1
Materials Scientist|Science & Engineering|an3 ps2 lr2 mr1
Process Engineer|Science & Engineering|pl3 ps3 lr2 an2
Data Scientist|Data & Technology|mr3 an3 lr2 ps2
Mathematician|Mathematics|mr4 lr3 ps2 an1
Software Engineer|Data & Technology|lr3 ps3 an2 pl2
Physicist|Science & Research|mr3 lr2 an2 ps2
Statistician|Mathematics|mr3 an3 na2
Actuary|Finance & Mathematics|mr3 rm2 na2 an2
Aerospace Engineer|Engineering|mr2 ps3 pl2 lr2
Electrical Engineer|Engineering|mr2 lr3 ps2 an1
Mechanical Engineer|Engineering|ps3 mr2 pl2 an1
Operations Research Analyst|Data & Technology|mr3 pl2 an2 ps2
Quantitative Analyst|Finance & Mathematics|mr3 na2 rm2 an2
Computer Scientist|Data & Technology|lr3 mr2 ps2 an2
Chartered Accountant|Commerce & Finance|na3 bm3 fp2 me1
Financial Analyst|Commerce & Finance|fp3 an3 na2 rm1
Entrepreneur|Business|rm3 bs3 dm2 cr1 ad1
Business Manager|Business|dm3 bs2 pl2 co1
Marketing Manager|Business|cr2 bs2 co2 an1
Banker|Commerce & Finance|fp2 rm2 na2 er1
Economist|Commerce & Research|an3 mr2 fp1 re2
Auditor|Commerce & Finance|na3 ct2 er2 bm1
Supply Chain Manager|Business|pl3 dm2 bm1 ad1
Investment Analyst|Commerce & Finance|an3 rm2 fp2 na1
Journalist|Media & Communication|co3 re3 ct2 er1
Lawyer|Law & Society|ct3 co2 er2 re1
Psychologist|Human Sciences|sa3 ct1 re1 co1
Teacher / Educator|Education|co3 sa2 pl1 cr1
Content Writer|Media & Communication|co3 cr3 re1
Historian|Humanities|re3 ct2 me1
Public Policy Analyst|Public Service|an2 re2 sa2 ct1
Sociologist|Humanities|sa3 re2 ct1
Civil Services Officer|Public Service|dm2 er2 sa1 tm1
Translator / Editor|Media & Communication|co3 ct1 tm1 me1
"""


def parse_profiles():
    """-> [(name, field, {skill_key: weight})]"""
    out = []
    for line in _RAW.strip().splitlines():
        name, field, skills = (p.strip() for p in line.split("|"))
        weights = {_ABBR[t[:2]]: float(t[2:]) for t in skills.split()}
        out.append((name, field, weights))
    return out
