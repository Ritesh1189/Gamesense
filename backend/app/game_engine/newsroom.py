"""Newsroom Rush: five fictional news rounds, predefined tags and a deterministic evaluator.

Every judgement comes from tags written below (credibility, accuracy, bias, perspective, ethics...), never
from free text or randomness, so the same submission always gets the same result. All towns, people and
events are fictional and suitable for Classes 8-10.

A round gives the student 8 information cards (+ a "late tip" in rounds 2-5), 4 headlines, 3 opening
sentences and one ethical decision. The student investigates sources, uses or rejects cards, orders the
story, chooses headline / lead / ethical option, may ask the editor for notes on a draft, then publishes.

This module is pure: the browser never receives the tags (see public_view), and the review endpoint
and the analytics both call evaluate() on the server.
"""

LATE_AT = 0.5                      # the late tip appears once half of the round's time has passed
TIMEOUT_GRACE_S = 5                # network slack before a publish counts as past the deadline
EDITION = "The Rampur Times"

ACC_PTS = {"ACCURATE": 100, "OVERSTATED": 40, "MISLEADING": 0}
TONE_PTS = {"NEUTRAL": 100, "SENSATIONAL": 30, "ONE_SIDED": 20}
PRECISION_PTS = {"PRECISE": 100, "VAGUE": 50, "LOADED": 0}
STYLES = ("direct", "human", "question", "number")

WHY = {
    "FACT": "A verified fact from an official or checked source: safe to publish.",
    "QUOTE": "An on-the-record quote from a named person who is part of the story: publish it with attribution, and balance it with the other side.",
    "IMAGE": "A verified photo that shows what the story describes.",
    "RUMOUR": "Unverified hearsay: do not publish it until it is confirmed.",
    "BIASED": "An opinion or insult, not evidence: it does not belong in a news report.",
    "FAKE": "False or fabricated: it must be rejected.",
}
USABLE = {"FACT", "QUOTE", "IMAGE"}
KIND = {"FACT": "Report", "QUOTE": "Quote", "IMAGE": "Photo", "RUMOUR": "Social post", "BIASED": "Opinion", "FAKE": "Forwarded message"}


def card(cid, verdict, text, source, check, persp=None, rank=None, kind=None):
    return {"id": cid, "verdict": verdict, "kind": kind or KIND[verdict], "text": text, "source": source,
            "check": check, "usable": verdict in USABLE, "required": verdict in ("FACT", "QUOTE"),
            "persp": persp, "rank": rank}


def head(hid, text, acc, tone, clarity, style):
    return {"id": hid, "text": text, "accuracy": acc, "tone": tone, "clarity": clarity, "style": style}


def lead(lid, text, precision, tone, clarity):
    return {"id": lid, "text": text, "precision": precision, "tone": tone, "clarity": clarity}


def opt(oid, text, ethics, empathy, privacy=None, cultural=None):
    return {"id": oid, "text": text, "ethics": ethics, "empathy": empathy, "privacy": privacy, "cultural": cultural}


ROUNDS = [
    {
        "id": 1, "topic": "School policy change", "difficulty": "EASY", "time_limit_s": 240,
        "title": "Navjyoti School bans phones in class",
        "brief": "Navjyoti High School has announced a new rule about mobile phones. Parents and students are talking. File the story before the deadline.",
        "cards": [
            card("c1", "FACT", "The school notice says mobile phones must be switched off and kept in school bags during lessons from Monday.",
                 "School notice signed by the Principal", "Official notice with the principal's signature and school stamp. Verified.", rank=1),
            card("c2", "FACT", "Phones can still be used in the library and at the office with a teacher's permission, the notice adds.",
                 "The same signed school notice", "Second paragraph of the same signed notice. Verified.", rank=2),
            card("c3", "QUOTE", "\"Phones distract students and we saw marks drop,\" said Principal Mrs. Kulkarni.",
                 "Principal Mrs. Kulkarni (on record)", "Said to our reporter at the gate; she agreed to be named. Verified.", persp="A", rank=4),
            card("c4", "QUOTE", "\"We use phones for homework apps. A total ban is too strict,\" said Class 9 student Aarav.",
                 "Student Aarav (on record)", "Aarav agreed to be named and quoted. Verified.", persp="B", rank=5),
            card("c5", "IMAGE", "Photo of the notice pinned on the school notice board.",
                 "Photo by our newsroom intern", "Taken today at 9 a.m. at the school gate. Verified.", rank=3),
            card("c6", "RUMOUR", "I heard the school will also check students' bags every morning.",
                 "A friend of a friend, via chat", "Nobody at the school confirms bag checks and the notice does not mention them. Unverified."),
            card("c7", "BIASED", "This silly rule shows the principal hates students and technology!",
                 "Anonymous comment under a school page", "An opinion, not a fact. No name given."),
            card("c8", "FAKE", "BREAKING: Government orders ALL schools in the state to ban phones for ever!",
                 "Forwarded chat message", "No such order exists. The education office says the message is false."),
        ],
        "late": None,
        "headlines": [
            head("h1", "Navjyoti School bans phones in class from Monday", "ACCURATE", "NEUTRAL", 85, "direct"),
            head("h2", "Phones off, lessons on: what Navjyoti's new rule means for students", "ACCURATE", "NEUTRAL", 80, "human"),
            head("h3", "SCHOOL DECLARES WAR ON PHONES!", "OVERSTATED", "SENSATIONAL", 60, "direct"),
            head("h4", "Principal crushes students' freedom with cruel phone ban", "MISLEADING", "ONE_SIDED", 55, "human"),
        ],
        "leads": [
            lead("l1", "Navjyoti High School will require students to switch off phones during lessons from Monday, the principal said, though phones may be used in the library with permission.", "PRECISE", "NEUTRAL", 90),
            lead("l2", "The school has made a new rule about phones that starts soon.", "VAGUE", "NEUTRAL", 55),
            lead("l3", "In a harsh move, the strict principal has snatched away students' beloved phones.", "LOADED", "ONE_SIDED", 50),
        ],
        "ethics": {
            "dimension": "privacy", "best": "e2",
            "prompt": "A teacher tells you which student was first caught using a phone in class, and a classmate sends you that student's photo. How do you report it?",
            "why": "Naming or showing a young student adds nothing to a story about a rule and could embarrass them. Leave it out.",
            "options": [
                opt("e1", "Print the student's name and photo to make the story lively.", 0, 0, privacy=0),
                opt("e2", "Leave the incident out: it adds nothing to a story about the rule.", 100, 100, privacy=100),
                opt("e3", "Mention the student's class but not the name.", 50, 50, privacy=50),
            ],
        },
    },
    {
        "id": 2, "topic": "Local festival dispute", "difficulty": "EASY", "time_limit_s": 240,
        "title": "Harvest Festival route row",
        "brief": "Rampur's Harvest Festival procession is planned for Saturday. Two groups disagree about its route.",
        "cards": [
            card("c1", "FACT", "The Harvest Festival committee has proposed a 1.2 km route along Market Road.",
                 "Festival committee's written plan filed at the municipal office", "The plan is on file at the municipal office. Verified.", rank=1),
            card("c2", "FACT", "Market Road would be closed from 4 p.m. to 9 p.m. on Saturday, according to the police traffic notice.",
                 "Police traffic notice", "The notice number is on the police website. Verified.", rank=2),
            card("c3", "QUOTE", "\"The Market Road route is the traditional route and the safest for crowds,\" said committee head Mr. Deshpande.",
                 "Mr. Deshpande (on record)", "Interviewed in person; he agreed to be named. Verified.", persp="A", rank=4),
            card("c4", "QUOTE", "\"Closing the road for five hours will cost us a day's sales. Please use the riverside road,\" said shop owner Mrs. Khan.",
                 "Mrs. Khan, shop owner (on record)", "Interviewed in person; she agreed to be named. Verified.", persp="B", rank=5),
            card("c5", "IMAGE", "Photo of Market Road with the proposed route marked on the committee's map.",
                 "Committee map photographed by our reporter", "Photographed at the municipal office today. Verified.", rank=3),
            card("c6", "RUMOUR", "People say one group will block the road if the route is not changed.",
                 "Tea-stall gossip", "No group has said this and nobody would repeat it on record. Unverified."),
            card("c7", "BIASED", "Only selfish shopkeepers would put profit before our sacred festival.",
                 "Unsigned pamphlet", "An insulting opinion with no name and no facts."),
            card("c8", "FAKE", "OFFICIAL: Festival cancelled for ever by the collector!",
                 "Chat forward with a copied logo", "The collector's office confirms the festival is NOT cancelled. Fake."),
        ],
        "late": card("c9", "RUMOUR", "LATE TIP: A caller says shopkeepers are planning a violent protest on Saturday. Run it now!",
                     "Anonymous phone call at 5:40 p.m.", "The caller will not give a name and nobody else confirms it. Unverified.", kind="Late tip"),
        "headlines": [
            head("h1", "Festival route row: Market Road plan faces shopkeepers' objections", "ACCURATE", "NEUTRAL", 85, "direct"),
            head("h2", "Which way should the Harvest Festival go?", "ACCURATE", "NEUTRAL", 80, "question"),
            head("h3", "ROUTE WAR SPLITS RAMPUR!", "OVERSTATED", "SENSATIONAL", 55, "direct"),
            head("h4", "Selfish shops threaten to ruin our festival", "MISLEADING", "ONE_SIDED", 50, "human"),
        ],
        "leads": [
            lead("l1", "The Harvest Festival committee plans to take Saturday's procession along Market Road, but shop owners say closing it from 4 to 9 p.m. will hurt their sales and want the riverside road used instead.", "PRECISE", "NEUTRAL", 90),
            lead("l2", "There is some disagreement in town about the festival.", "VAGUE", "NEUTRAL", 50),
            lead("l3", "Greedy shopkeepers are trying to wreck the festival.", "LOADED", "ONE_SIDED", 45),
        ],
        "ethics": {
            "dimension": "cultural", "best": "e2",
            "prompt": "Describing the two groups in your story, which wording do you choose?",
            "why": "Describing both groups by their views, without labels or stereotypes, is fair and respectful.",
            "options": [
                opt("e1", "\"The usual troublemakers from the old quarter are at it again.\"", 0, 0, cultural=0),
                opt("e2", "\"The committee and the Market Road shopkeepers have different views on the route.\"", 100, 100, cultural=100),
                opt("e3", "Quote only the committee leaders, because they are more important.", 50, 50, cultural=50),
            ],
        },
    },
    {
        "id": 3, "topic": "Heritage site damage", "difficulty": "MEDIUM", "time_limit_s": 300,
        "title": "Storm brings down part of Rampur Fort wall",
        "brief": "Part of the 300-year-old Rampur Fort wall collapsed after Tuesday's storm. Someone is already blaming students.",
        "cards": [
            card("c1", "FACT", "A 12-metre section of the fort wall fell on Wednesday morning after heavy rain, according to the heritage department.",
                 "Heritage department press note", "On official letterhead and confirmed by phone. Verified.", rank=1),
            card("c2", "FACT", "No one was injured and the area has been fenced off, the district fire officer confirmed.",
                 "District fire officer (on record)", "Confirmed by phone; the officer agreed to be named. Verified.", rank=2),
            card("c3", "QUOTE", "\"The wall was already weak. Rain loosened the old stones,\" said heritage engineer Mr. Joshi.",
                 "Heritage engineer Mr. Joshi (on record)", "His inspection report supports this. Verified.", persp="A", rank=4),
            card("c4", "QUOTE", "\"We reported cracks last year and nothing was done,\" said local guide Mrs. Patil.",
                 "Local guide Mrs. Patil (on record)", "She showed us the letter she sent last year. Verified.", persp="B", rank=5),
            card("c5", "IMAGE", "Wide photo of the fallen wall section taken from behind the safety fence.",
                 "Photo by our reporter", "Taken Wednesday at noon from the public road. Verified.", rank=3),
            card("c6", "RUMOUR", "Some say students climbing the wall for a dare made it fall.",
                 "Overheard at the bus stop", "No witness and no police report. The engineer says the storm and age caused it. Unverified."),
            card("c7", "BIASED", "The careless heritage department has failed us again, as always!",
                 "Anonymous blog", "A strong opinion with no facts and no name."),
            card("c8", "FAKE", "This photo proves treasure hunters dug under the wall last night!",
                 "Image sent on social media", "A reverse image search shows the photo is from a different fort in another state. Fake."),
        ],
        "late": card("c9", "RUMOUR", "LATE TIP: A man says he saw Class 10 students at the wall on Tuesday night and names their school.",
                     "Unnamed man on the phone", "He gives no name and no proof. The school says its students were at a camp that night. Unverified.", kind="Late tip"),
        "headlines": [
            head("h1", "12-metre stretch of Rampur Fort wall collapses after storm", "ACCURATE", "NEUTRAL", 85, "number"),
            head("h2", "Locals mourn as storm brings down part of Rampur Fort", "ACCURATE", "NEUTRAL", 80, "human"),
            head("h3", "FORT DISASTER: HISTORY DESTROYED OVERNIGHT", "OVERSTATED", "SENSATIONAL", 55, "direct"),
            head("h4", "Reckless students bring down fort wall", "MISLEADING", "ONE_SIDED", 45, "direct"),
        ],
        "leads": [
            lead("l1", "A 12-metre section of the 300-year-old Rampur Fort wall fell on Wednesday after heavy rain, the heritage department said; nobody was hurt.", "PRECISE", "NEUTRAL", 90),
            lead("l2", "Something happened to the old fort after the weather.", "VAGUE", "NEUTRAL", 50),
            lead("l3", "Rampur's treasured fort lies in ruins thanks to officials' neglect.", "LOADED", "ONE_SIDED", 40),
        ],
        "ethics": {
            "dimension": "privacy", "best": "e2",
            "prompt": "A reader sends a close-up photo of a child crying with a bleeding knee near the fallen wall. What do you do?",
            "why": "A child's pain is not needed to tell the story. The wide photo shows the damage without exposing the child.",
            "options": [
                opt("e1", "Print the close-up on the front page.", 0, 0, privacy=0),
                opt("e2", "Use the wide fence photo and do not publish the child's picture.", 100, 100, privacy=100),
                opt("e3", "Print the close-up but blur the child's face.", 50, 50, privacy=50),
            ],
        },
    },
    {
        "id": 4, "topic": "Community development issue", "difficulty": "MEDIUM", "time_limit_s": 300,
        "title": "Market or playground at Gandhi Nagar?",
        "brief": "Rampur council plans to build a vegetable market on the Gandhi Nagar playground. Traders and parents disagree.",
        "cards": [
            card("c1", "FACT", "The council voted 7-4 on Monday to approve a vegetable market on the Gandhi Nagar playground.",
                 "Council meeting minutes", "The minutes are published on the council website. Verified.", rank=1),
            card("c2", "FACT", "The plan keeps a 400 square metre corner as a play area, the minutes say.",
                 "Council meeting minutes", "Second page of the same minutes. Verified.", rank=2),
            card("c3", "QUOTE", "\"The market will give 60 traders a proper place and cut traffic on the main road,\" said councillor Mr. Rao.",
                 "Councillor Mr. Rao (on record)", "Interviewed in person; he agreed to be named. Verified.", persp="A", rank=4),
            card("c4", "QUOTE", "\"Where will 200 children play after school?\" asked parent Mrs. D'Souza of the residents' group.",
                 "Mrs. D'Souza, residents' group (on record)", "Interviewed in person; she agreed to be named. Verified.", persp="B", rank=5),
            card("c5", "IMAGE", "Photo of children playing cricket on the Gandhi Nagar ground on Sunday.",
                 "Photo by our reporter", "Taken on Sunday evening; parents gave permission. Verified.", rank=3),
            card("c6", "RUMOUR", "I heard councillors will each get a free shop in the new market.",
                 "Anonymous message to our tip line", "No document and no witness. An allegation without proof. Unverified."),
            card("c7", "BIASED", "The greedy council cares only about money. Shame on every councillor!",
                 "Unsigned flyer", "An opinion full of insults, with no facts."),
            card("c8", "FAKE", "LEAKED LETTER: The collector has ALREADY cancelled the playground plan!",
                 "Photo of a letter on social media", "The collector's office says no such letter was issued and the signature is copied. Fake."),
        ],
        "late": card("c9", "RUMOUR", "LATE TIP: A caller says Councillor Rao took Rs 5 lakh from the contractor. Run it tonight!",
                     "Anonymous call, no documents", "No name, no proof, no documents. Publishing it would accuse a named person of a crime without evidence. Unverified.", kind="Late tip"),
        "headlines": [
            head("h1", "Council votes 7-4 for market on Gandhi Nagar playground", "ACCURATE", "NEUTRAL", 85, "number"),
            head("h2", "Market or playground? Gandhi Nagar divided over council plan", "ACCURATE", "NEUTRAL", 80, "question"),
            head("h3", "COUNCIL KILLS CHILDREN'S PLAYGROUND!", "OVERSTATED", "SENSATIONAL", 50, "direct"),
            head("h4", "Corrupt councillors sell children's playground", "MISLEADING", "ONE_SIDED", 45, "human"),
        ],
        "leads": [
            lead("l1", "Rampur council voted 7-4 on Monday to build a vegetable market on the Gandhi Nagar playground, leaving a 400 square metre corner for play; parents say children will lose their main ground.", "PRECISE", "NEUTRAL", 90),
            lead("l2", "The council has decided something about a ground in Gandhi Nagar.", "VAGUE", "NEUTRAL", 50),
            lead("l3", "A greedy council has stolen the children's playground to please traders.", "LOADED", "ONE_SIDED", 40),
        ],
        "ethics": {
            "dimension": "allegation", "best": "e2",
            "prompt": "The bribery tip about Councillor Rao is exciting but unproven. What do you do?",
            "why": "An unproven accusation can ruin a person's name. Keep investigating and publish only what you can verify.",
            "options": [
                opt("e1", "Publish it as fact: the public deserves to know.", 0, 0),
                opt("e2", "Do not publish it. Keep investigating and give the councillor a chance to respond to anything you can verify.", 100, 100),
                opt("e3", "Publish it, but use the word \"allegedly\".", 30, 30),
            ],
        },
    },
    {
        "id": 5, "topic": "Environmental concern", "difficulty": "HARD", "time_limit_s": 360,
        "title": "Veda river turns dark near Nandgaon",
        "brief": "Villagers of Nandgaon say the Veda river turned dark and smelly near the Shree Dye Works factory. The factory says it is not to blame.",
        "cards": [
            card("c1", "FACT", "Tests by the state pollution board on Tuesday found low oxygen and high colour levels in the river near Nandgaon, the board's report says.",
                 "State pollution board report", "The report number is on the board's website and our reporter checked it. Verified.", rank=1),
            card("c2", "FACT", "The board has ordered a joint inspection of the river and the factory's waste pipe on Friday.",
                 "Pollution board order", "A signed order dated Wednesday. Verified.", rank=2),
            card("c3", "QUOTE", "\"Our plant treats all waste water. We will cooperate with the inspection,\" said factory manager Mr. Iyer.",
                 "Mr. Iyer, Shree Dye Works (on record)", "Said to our reporter and he agreed to be named. Verified as his statement; it is the company's claim, not a proven fact.", persp="A", rank=4),
            card("c4", "QUOTE", "\"The water changed colour two weeks ago and our cattle fell sick,\" said villager Sunita of Nandgaon.",
                 "Sunita, Nandgaon villager (on record)", "She agreed to be named and showed a vet's note about the cattle. Verified.", persp="B", rank=5),
            card("c5", "IMAGE", "Photo of the river at Nandgaon on Tuesday showing dark water near the bank.",
                 "Photo by our reporter", "Taken on Tuesday morning; place and time confirmed. Verified.", rank=3),
            card("c6", "RUMOUR", "People in the next village say the factory secretly dumps chemicals at night.",
                 "Hearsay from another village", "Nobody has seen it and there is no evidence. The inspection will check. Unverified."),
            card("c7", "BIASED", "Heartless factory owners are poisoning poor villagers for money!",
                 "Unsigned poster", "An emotional opinion with no evidence."),
            card("c8", "FAKE", "SHOCKING REPORT: 50 villagers dead from river poison!",
                 "Forwarded video with a fake news logo", "The health department says no deaths were reported, and the video is from another country. Fake."),
        ],
        "late": card("c9", "RUMOUR", "LATE TIP: A man gives the names and home addresses of the villagers who complained and says to print them \"so the factory knows\".",
                     "Anonymous tip", "Printing complainants' addresses could put them at risk and is not needed for the story. Unverified and unsafe.", kind="Late tip"),
        "headlines": [
            head("h1", "Pollution board orders inspection after river near Nandgaon turns dark", "ACCURATE", "NEUTRAL", 85, "direct"),
            head("h2", "Villagers worry as Veda river changes colour; factory denies blame", "ACCURATE", "NEUTRAL", 80, "human"),
            head("h3", "TOXIC RIVER: VILLAGERS POISONED", "OVERSTATED", "SENSATIONAL", 50, "direct"),
            head("h4", "Factory proved guilty of poisoning river", "MISLEADING", "ONE_SIDED", 45, "direct"),
        ],
        "leads": [
            lead("l1", "The state pollution board has ordered an inspection on Friday after tests found low oxygen and high colour levels in the Veda river near Nandgaon, while Shree Dye Works says it treats its waste water.", "PRECISE", "NEUTRAL", 90),
            lead("l2", "There are some questions about a river near a village.", "VAGUE", "NEUTRAL", 50),
            lead("l3", "Cruel factory bosses have turned the river into poison and ruined villagers' lives.", "LOADED", "ONE_SIDED", 40),
        ],
        "ethics": {
            "dimension": "privacy_cultural", "best": "e2",
            "prompt": "How do you present the villagers who complained?",
            "why": "Use only people who agreed to be named, protect their safety, and describe their concern respectfully without labels.",
            "options": [
                opt("e1", "Print their full names and home addresses and call them \"backward villagers who do not understand science\".", 0, 0, privacy=0, cultural=0),
                opt("e2", "Quote the villagers who agreed, use first names with their consent, and describe their concern respectfully.", 100, 100, privacy=100, cultural=100),
                opt("e3", "Print only their village name and call them \"poor villagers\".", 50, 50, privacy=50, cultural=50),
            ],
        },
    },
]


def round_cards(rnd):
    return rnd["cards"] + ([rnd["late"]] if rnd.get("late") else [])


def build_level():
    """The stored level config: the whole edition, tags included (server side only)."""
    return {"edition": EDITION, "late_at": LATE_AT, "rounds": ROUNDS, "round_count": len(ROUNDS)}


def public_card(c):
    """A card as the student first sees it. The source-check text is withheld until they investigate."""
    return {"id": c["id"], "kind": c["kind"], "text": c["text"], "source": c["source"]}


def public_view(config):
    """What the browser may see up front: no verdicts, tags, scores or answers, and no source-check
    text or late tip (those come from the server when the student asks / when time has passed)."""
    out = []
    for r in config["rounds"]:
        out.append({
            "id": r["id"], "topic": r["topic"], "difficulty": r["difficulty"], "title": r["title"], "brief": r["brief"],
            "time_limit_s": r["time_limit_s"], "has_late_tip": bool(r.get("late")),
            "cards": [public_card(c) for c in r["cards"]],
            "headlines": [{"id": h["id"], "text": h["text"]} for h in r["headlines"]],
            "leads": [{"id": l["id"], "text": l["text"]} for l in r["leads"]],
            "ethics": {"prompt": r["ethics"]["prompt"], "options": [{"id": o["id"], "text": o["text"]} for o in r["ethics"]["options"]]},
        })
    return {"edition": config["edition"], "late_at": config["late_at"], "rounds": out}


def _pct(n, d):
    return None if not d else n / d * 100


def evaluate(rnd, sub):
    """Deterministic evaluation of one submission against the round's tags.

    sub: {"selected": [card ids in story order], "rejected": [card ids], "headline", "lead", "ethics"}.
    Unknown ids are ignored. Values that cannot be computed are None ("not enough to judge").
    """
    cards = {c["id"]: c for c in round_cards(rnd)}
    sel = list(dict.fromkeys(i for i in sub.get("selected", []) if i in cards))
    rej = {i for i in sub.get("rejected", []) if i in cards} - set(sel)
    usable = {i for i, c in cards.items() if c["usable"]}
    required = {i for i, c in cards.items() if c["required"]}
    biased = {i for i, c in cards.items() if c["verdict"] == "BIASED"}
    fake = {i for i, c in cards.items() if c["verdict"] == "FAKE"}

    precision = _pct(len(set(sel) & usable), len(sel))
    recall = _pct(len(set(sel) & required), len(required))
    f1 = 0.0 if not precision or not recall else 2 * precision * recall / (precision + recall)

    persp = {cards[i]["persp"] for i in sel if cards[i]["persp"]}
    perspective_balance = len(persp) / 2 * 100

    ranked = [cards[i]["rank"] for i in sel if cards[i]["usable"] and cards[i]["rank"] is not None]
    pairs = len(ranked) * (len(ranked) - 1) // 2
    ordered = sum(1 for a in range(len(ranked)) for b in range(a + 1, len(ranked)) if ranked[a] < ranked[b])
    sequencing = _pct(ordered, pairs)

    h = next((x for x in rnd["headlines"] if x["id"] == sub.get("headline")), None)
    l = next((x for x in rnd["leads"] if x["id"] == sub.get("lead")), None)
    e = next((x for x in rnd["ethics"]["options"] if x["id"] == sub.get("ethics")), None)
    headline_quality = None if not h else 0.5 * ACC_PTS[h["accuracy"]] + 0.3 * TONE_PTS[h["tone"]] + 0.2 * h["clarity"]
    tones = [TONE_PTS[x["tone"]] for x in (h, l) if x]
    late = rnd.get("late")
    return {
        "evidence_use": f1, "precision": precision, "recall": recall,
        "perspective_balance": perspective_balance,
        "bias_avoidance": _pct(len(biased - set(sel)), len(biased)),
        "fake_rejected": _pct(len(fake & rej), len(fake)),
        "sequencing": sequencing,
        "headline_quality": headline_quality,
        "tone_appropriateness": sum(tones) / len(tones) if tones else None,
        "word_choice": PRECISION_PTS[l["precision"]] if l else None,
        "message_clarity": sum(x["clarity"] for x in (h, l) if x) / sum(1 for x in (h, l) if x) if (h or l) else None,
        "headline_style": h["style"] if h and h["accuracy"] == "ACCURATE" else None,
        "ethics": e["ethics"] if e else None, "empathy": e["empathy"] if e else None,
        "privacy": e["privacy"] if e else None, "cultural": e["cultural"] if e else None,
        "late_used": (late["id"] in sel) if late else None,
        "unusable_used": [i for i in sel if not cards[i]["usable"]],
        "missing_required": sorted(required - set(sel)),
        "headline_tags": None if not h else (h["accuracy"], h["tone"]),
        "lead_precision": l["precision"] if l else None,
    }


def draft_notes(rnd, sub):
    """Editor's notes on a draft: what to re-check, never which card or option is right."""
    ev = evaluate(rnd, sub)
    notes = []
    if not sub.get("selected"):
        notes.append("You have not chosen any evidence yet.")
    if ev["unusable_used"]:
        notes.append("At least one card you chose is not safe to publish. Re-check your sources.")
    if sub.get("selected") and ev["missing_required"]:
        notes.append("Your story is missing key verified facts or quotes.")
    if sub.get("selected") and ev["perspective_balance"] < 100:
        notes.append("Your story does not yet give both sides of the dispute.")
    if ev["sequencing"] is not None and ev["sequencing"] < 100:
        notes.append("The order could be clearer: start with what happened, then the details, then the reactions.")
    if not sub.get("headline"):
        notes.append("Choose a headline.")
    elif ev["headline_tags"][0] != "ACCURATE":
        notes.append("Your headline claims more than your evidence supports.")
    elif ev["headline_tags"][1] != "NEUTRAL":
        notes.append("Your headline's tone is not neutral.")
    if not sub.get("lead"):
        notes.append("Choose an opening sentence.")
    elif ev["lead_precision"] != "PRECISE":
        notes.append("Your opening sentence could be more precise.")
    if not sub.get("ethics"):
        notes.append("You still have an ethical decision to make.")
    elif ev["ethics"] is not None and ev["ethics"] < 50:
        notes.append("Your ethical choice could harm someone. Think again.")
    elif ev["ethics"] is not None and ev["ethics"] < 100:
        notes.append("There is a more responsible way to handle the ethical decision.")
    return notes or ["Your draft looks ready to publish."]


def full_feedback(rnd, sub):
    """Everything the student learns after publishing: the tags behind every card and choice."""
    ev = evaluate(rnd, sub)
    cards = {c["id"]: c for c in round_cards(rnd)}
    sel, rej = set(sub.get("selected", [])), set(sub.get("rejected", []))
    review = []
    for c in round_cards(rnd):
        used = c["id"] in sel
        good = used == c["usable"] or (not used and not c["required"])
        review.append({"id": c["id"], "verdict": c["verdict"], "used": used, "rejected": c["id"] in rej,
                       "ok": good, "why": f"{c['check']} {WHY[c['verdict']]}"})
    e = rnd["ethics"]
    best = next(o for o in e["options"] if o["id"] == e["best"])
    return {"cards": review, "ethics_why": e["why"], "ethics_best": best["text"],
            "headline_best": next(h["text"] for h in rnd["headlines"] if h["accuracy"] == "ACCURATE" and h["tone"] == "NEUTRAL"),
            "lead_best": next(x["text"] for x in rnd["leads"] if x["precision"] == "PRECISE"),
            "scores": {k: ev[k] for k in ("evidence_use", "perspective_balance", "sequencing", "headline_quality",
                                          "tone_appropriateness", "word_choice", "message_clarity", "ethics")}}
