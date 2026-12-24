"""Renders the six-page GameSense report PDF from a stored snapshot (see data.py). Nothing is computed here
except layout: every number printed comes from the snapshot, so the same snapshot always gives the same report.

Pages: 1 Cover | 2 Quick summary | 3 Game-wise performance | 4 Skill analysis & question review |
       5 Strengths & career exploration | 6 Improvement plan & verification.
Each page's content is fitted into its frame (KeepInFrame, shrink) so the report is always exactly six pages.
"""
import io
import math
import re
from datetime import datetime

import qrcode
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, Image, KeepInFrame, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

from . import content as T
from .fonts import canvas_font, markup

W, H = A4
M = 40                      # side margin (pt)
TOTAL_PAGES = 6

BLUE, DARK, SOFT = colors.HexColor("#2563EB"), colors.HexColor("#0F172A"), colors.HexColor("#475569")
PINK, YELLOW = colors.HexColor("#EC4899"), colors.HexColor("#F59E0B")
LINE, PAPER, PALE = colors.HexColor("#E2E8F0"), colors.HexColor("#F8FAFF"), colors.HexColor("#EFF6FF")
STREAM = {"SCIENCE": colors.HexColor("#1D4ED8"), "COMMERCE": colors.HexColor("#B45309"), "ARTS": colors.HexColor("#6D28D9")}
STREAM_PALE = {"SCIENCE": colors.HexColor("#DBEAFE"), "COMMERCE": colors.HexColor("#FEF3C7"), "ARTS": colors.HexColor("#EDE9FE")}
RESULT = {"correct": ("Correct", "#047857", "#D1FAE5"), "partly": ("Partly", "#92400E", "#FEF3C7"),
          "incorrect": ("Needs work", "#9F1239", "#FFE4E6"), "info": ("Note", "#334155", "#E2E8F0")}

S = {
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=DARK),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=BLUE, spaceBefore=4, spaceAfter=3),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=12.2, textColor=DARK),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7.6, leading=10, textColor=SOFT),
    "smallb": ParagraphStyle("smallb", fontName="Helvetica-Bold", fontSize=7.6, leading=10, textColor=SOFT),
    "bodyb": ParagraphStyle("bodyb", fontName="Helvetica-Bold", fontSize=9, leading=12.2, textColor=DARK),
    "tiny": ParagraphStyle("tiny", fontName="Helvetica", fontSize=6.8, leading=8.6, textColor=SOFT),
    "bold": ParagraphStyle("bold", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=DARK),
    "bul": ParagraphStyle("bul", fontName="Helvetica", fontSize=8.6, leading=11.6, textColor=DARK, leftIndent=10, bulletIndent=1),
    "num": ParagraphStyle("num", fontName="Helvetica-Bold", fontSize=20, leading=22, textColor=BLUE, alignment=TA_CENTER),
    "numl": ParagraphStyle("numl", fontName="Helvetica", fontSize=7.6, leading=9.5, textColor=SOFT, alignment=TA_CENTER),
}


_TAGS = ("b", "i")


def _rich(text):
    """Keep <b>/<i>/<font ...> markup that WE wrote in a fixed template; escape any other text.
    Only call with templates whose interpolated values are controlled (numbers, game/skill names), never with
    student- or teacher-typed text: those always go through plain P(), which escapes everything."""
    t = str(text)
    keep = re.findall(r"</?(?:b|i)>|<font [^>]*>|</font>", t)
    parts = re.split(r"(</?(?:b|i)>|<font [^>]*>|</font>)", t)
    return "".join(x if x in keep and i % 2 == 1 else markup(x) for i, x in enumerate(parts))


def P(text, style="body", bold=False, rich=False):
    st = S[style + "b"] if bold and (style + "b") in S else S[style]
    return Paragraph(_rich(text) if rich else markup(text, bold=bold), st)


def bullets(items, style="bul", rich=False):
    return [Paragraph(_rich(t) if rich else markup(t), S[style], bulletText="\u2022") for t in items]


# ---------------------------------------------------------------- drawing helpers
def draw_logo(c, x, y, size, ring=False):
    """GameSense mark: blue rounded square with a white game controller."""
    c.saveState()
    c.setFillColor(BLUE)
    c.roundRect(x, y, size, size, size * 0.24, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.roundRect(x + size * 0.14, y + size * 0.27, size * 0.72, size * 0.44, size * 0.2, stroke=0, fill=1)
    c.setFillColor(BLUE)
    c.rect(x + size * 0.27, y + size * 0.45, size * 0.2, size * 0.07, stroke=0, fill=1)
    c.rect(x + size * 0.335, y + size * 0.385, size * 0.07, size * 0.2, stroke=0, fill=1)
    c.setFillColor(PINK)
    c.circle(x + size * 0.66, y + size * 0.52, size * 0.045, stroke=0, fill=1)
    c.setFillColor(YELLOW)
    c.circle(x + size * 0.74, y + size * 0.44, size * 0.045, stroke=0, fill=1)
    c.restoreState()


def text_at(c, x, y, text, size, bold=False, color=DARK, align="left"):
    font, t = canvas_font(text, bold)
    c.setFont(font, size)
    c.setFillColor(color)
    {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align](x, y, t)


class Bars(Flowable):
    """Horizontal score bars. rows: [{label, score (0-100 or None), color, value (text), note}]"""

    def __init__(self, rows, width, row_h=15.5, label_w=135, value_w=70):
        super().__init__()
        self.rows, self.width, self.row_h, self.label_w, self.value_w = rows, width, row_h, label_w, value_w
        self.height = max(row_h, len(rows) * row_h)

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c, track = self.canv, self.width - self.label_w - self.value_w
        for i, r in enumerate(self.rows):
            y = self.height - (i + 1) * self.row_h + 4
            text_at(c, 0, y + 1.5, r["label"], 7.8)
            c.setFillColor(LINE)
            c.roundRect(self.label_w, y, track, 8, 4, stroke=0, fill=1)
            if r["score"] is None:
                c.setStrokeColor(colors.HexColor("#94A3B8"))
                c.setDash(2, 2)
                c.roundRect(self.label_w, y, track, 8, 4, stroke=1, fill=0)
                c.setDash()
                text_at(c, self.label_w + track + 6, y + 1.5, "Not enough data", 7, color=SOFT)
            else:
                c.setFillColor(r["color"])
                c.roundRect(self.label_w, y, max(8, track * r["score"] / 100), 8, 4, stroke=0, fill=1)
                text_at(c, self.label_w + track + 6, y + 1.5, r.get("value") or f"{r['score']:.0f}", 7.8, bold=True)


class Radar(Flowable):
    """Radar chart of up to ~8 skills."""

    def __init__(self, items, size=190, color=BLUE):
        super().__init__()
        self.items, self.size, self.color = items, size, color
        self.width = self.height = size

    def wrap(self, aw, ah):
        return self.size, self.size

    def draw(self):
        c, n = self.canv, len(self.items)
        cx = cy = self.size / 2
        R = self.size / 2 - 38
        ang = lambda i: math.pi / 2 - 2 * math.pi * i / n
        pt = lambda i, frac: (cx + R * frac * math.cos(ang(i)), cy + R * frac * math.sin(ang(i)))
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        for frac in (0.25, 0.5, 0.75, 1.0):
            path = c.beginPath()
            path.moveTo(*pt(0, frac))
            for i in range(1, n):
                path.lineTo(*pt(i, frac))
            path.close()
            c.drawPath(path, stroke=1, fill=0)
        for i in range(n):
            c.line(cx, cy, *pt(i, 1.0))
        poly = c.beginPath()
        poly.moveTo(*pt(0, self.items[0][1] / 100))
        for i in range(1, n):
            poly.lineTo(*pt(i, self.items[i][1] / 100))
        poly.close()
        c.setFillColor(colors.Color(self.color.red, self.color.green, self.color.blue, alpha=0.25))
        c.setStrokeColor(self.color)
        c.setLineWidth(1.6)
        c.drawPath(poly, stroke=1, fill=1)
        for i, (name, score) in enumerate(self.items):
            x, y = pt(i, score / 100)
            c.setFillColor(PINK)
            c.circle(x, y, 2.2, stroke=0, fill=1)
            lx, ly = pt(i, 1.0)
            dx = cx + (R + 7) * math.cos(ang(i))
            dy = cy + (R + 7) * math.sin(ang(i)) - 2.5
            align = "center" if abs(math.cos(ang(i))) < 0.3 else ("left" if math.cos(ang(i)) > 0 else "right")
            text_at(c, dx, dy, name, 6.4, color=SOFT, align=align)


class Progress(Flowable):
    def __init__(self, pct, width=400, color=BLUE, height=11):
        super().__init__()
        self.pct, self.width, self.height, self.color = pct, width, height, color

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(LINE)
        c.roundRect(0, 0, self.width, self.height, self.height / 2, stroke=0, fill=1)
        if self.pct > 0:
            c.setFillColor(self.color)
            c.roundRect(0, 0, max(self.height, self.width * min(100, self.pct) / 100), self.height, self.height / 2, stroke=0, fill=1)


def card(content, width, header=None, header_color=BLUE, pale=PALE, pad=7):
    """A rounded 'card' made from a table: optional coloured header strip + body."""
    rows = []
    if header is not None:
        rows.append([header])
    rows.append([content])
    t = Table(rows, colWidths=[width])
    style = [("BOX", (0, 0), (-1, -1), 0.8, LINE), ("BACKGROUND", (0, -1), (-1, -1), colors.white),
             ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
             ("TOPPADDING", (0, 0), (-1, -1), pad - 2), ("BOTTOMPADDING", (0, 0), (-1, -1), pad - 2), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header is not None:
        style += [("BACKGROUND", (0, 0), (-1, 0), header_color), ("TOPPADDING", (0, 0), (-1, 0), 4), ("BOTTOMPADDING", (0, 0), (-1, 0), 4)]
    t.setStyle(TableStyle(style))
    return t


def chip(text, fg, bg):
    return Paragraph(markup(text, bold=True), ParagraphStyle("chip", fontName="Helvetica-Bold", fontSize=7, leading=9,
                                                             textColor=colors.HexColor(fg), backColor=colors.HexColor(bg), alignment=TA_CENTER, borderPadding=(2, 3, 2, 3)))


def hdr(text, color=colors.white):
    return Paragraph(markup(text, bold=True), ParagraphStyle("hd", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=color))


# ---------------------------------------------------------------- page content
CW = W - 2 * M

SHORT = {"Mathematical Reasoning": "Maths", "Logical Reasoning": "Logic", "Analytical Thinking": "Analysis",
         "Numerical Accuracy": "Number accuracy", "Budget Management": "Budgeting", "Risk Management": "Risk",
         "Business Strategy": "Strategy", "Financial Planning": "Money planning", "Decision-Making": "Decisions",
         "Social Awareness": "Social", "Ethical Reasoning": "Ethics", "Critical Thinking": "Critical", "Time Management": "Time"}


def short(name):
    return SHORT.get(name, name)




def page_cover(d):
    s = d["student"]
    games = ", ".join(g["name"] for g in d["games"]) or "None finished yet"
    rows = [("Student name", s["name"]), ("Student ID", s["student_id"]), ("Class and division", f"Class {s['grade']} / Division {s['division']}"),
            ("School", s["school"]), ("Roll number", str(s["roll_number"])), ("Education board", s["board"]),
            ("Assessment date", d["assessment_date"]), ("Report ID", d["report_code"]), ("Assessment games", games)]
    t = Table([[P(k, "small", bold=True), P(v, "bold")] for k, v in rows], colWidths=[120, CW - 120 - 28])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return [KeepInFrame(CW, 380, [Spacer(1, 4), card(t, CW, header=hdr("Student details"), header_color=BLUE, pad=12),
                                  Spacer(1, 12), P("Confidential. Prepared for the student, their parent or guardian and their school. "
                                                   "This report shows ideas to explore, not a test result.", "small")], mode="shrink")]


def stat_row(items, width):
    """Four equal tiles as ONE table (big number row + label row) so they always line up."""
    w = width / len(items)
    t = Table([[Paragraph(markup(v, bold=True), S["num"]) for v, _ in items], [Paragraph(markup(lbl), S["numl"]) for _, lbl in items]],
              colWidths=[w] * len(items), rowHeights=[34, 32])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE), ("LINEAFTER", (0, 0), (-2, -1), 4, colors.white),
                           ("BOX", (0, 0), (-1, -1), 0.8, LINE), ("VALIGN", (0, 0), (-1, 0), "BOTTOM"), ("VALIGN", (0, 1), (-1, 1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def page_overview(d):
    o = d["overview"]
    rt = f"{o['avg_response_time']:.1f} s" if o["avg_response_time"] is not None else "n/a"
    acc = f"{o['avg_accuracy']:.0f}%" if o["avg_accuracy"] is not None else "n/a"
    n_acc = o["accuracy_games"]
    tiles = stat_row([(f"{o['games_completed']} of {o['games_total']}", "Games completed"),
                      (str(o["activities_completed"]), "Levels, scenarios and rounds completed"),
                      (acc, f"Average accuracy without hints ({n_acc} game{'s' if n_acc != 1 else ''})"),
                      (rt, "Average response time per action")], CW)

    cells = []
    for st in T.STREAM_ORDER:
        names = o["games_by_stream"].get(st, [])
        body = [P(", ".join(names) if names else "Not explored yet", "body" if names else "small")]
        cells.append(card(body, (CW - 2 * 8) / 3, header=hdr(st.title()), header_color=STREAM[st]))
    streams = Table([cells], colWidths=[(CW - 2 * 8) / 3] * 3, hAlign="LEFT")
    streams.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")]))

    flow = [P("Quick summary and assessment overview", "h1"), Spacer(1, 4),
            P("What you played and how far you got. Only games you have finished are included.", "small"), Spacer(1, 10), tiles, Spacer(1, 14),
            P("Overall game progress", "h2"), Progress(o["progress_pct"], CW - 60), Spacer(1, 3),
            P(f"{o['progress_pct']:.0f}% of all the levels, scenarios and rounds across the four games.", "small"), Spacer(1, 12),
            P("Assessment stream exploration", "h2"), streams, Spacer(1, 3),
            P("You can explore all three streams. Playing one never closes another.", "small")]
    if o["games_started_not_finished"]:
        flow += [Spacer(1, 4), P("Started but not finished (not included): " + ", ".join(o["games_started_not_finished"]) + ".", "small")]
    flow += [Spacer(1, 12), P("How to understand your results", "h2")] + bullets(T.HOW_TO_READ)
    if d["games"]:
        about = [[P(g["name"], "bodyb"), P(T.GAME_INFO[g["game_id"]]["what"], "small")] for g in d["games"]]
        t = Table(about, colWidths=[150, CW - 150 - 12])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        flow += [Spacer(1, 12), P("About the games you played", "h2"), t]
    return [KeepInFrame(CW, 700, flow, mode="shrink")]


def page_games(d):
    flow = [P("Game-wise performance", "h1"), Spacer(1, 3), P("One section for each game you finished. Games you have not finished are not shown. Each bar is your score out of 100; the figure at the right is your actual result.", "small"), Spacer(1, 8)]
    if not d["games"]:
        flow.append(P("No game has been finished yet.", "body"))
    for g in d["games"]:
        col = STREAM[g["stream"]]
        facts = [P(f"<b>Completed:</b> {g['activities_completed']} of {g['activities_total']} {g['activity_unit']}", "small", rich=True),
                 P(f"<b>Difficulty reached:</b> {g['difficulty_reached'].title() if g['difficulty_reached'] else 'n/a'}", "small", rich=True),
                 P(f"<b>Finished sessions:</b> {g['sessions_completed']}", "small", rich=True),
                 P("<b>Accuracy:</b> " + ((f"{g['accuracy']['value']:.0f}%" + (" (with hints)" if g["accuracy"].get("assisted") else "")) if g["accuracy"] else "not measured"), "small", rich=True),
                 P("<b>Response time:</b> " + (f"{g['avg_response_time']:.1f} s" if g["avg_response_time"] is not None else "n/a"), "small", rich=True)]
        facts += [P(f"<b>{x['label']}:</b> {x['value']}", "small", rich=True) for x in g.get("extras", [])]
        if g["improvement"]:
            ch = g["improvement"]["change"]
            facts.append(P(f"<b>Since your previous attempt:</b> {g['improvement']['previous']:.0f}% to {g['improvement']['latest']:.0f}% "
                           f"({'up' if ch > 0 else 'down' if ch < 0 else 'no change'} {abs(ch):.0f} points) in {g['improvement']['label'].lower()}.", "small", rich=True))
        else:
            facts.append(P("<b>Improvement:</b> play again to see how you improve.", "small", rich=True))
        rows = [{"label": k["label"], "score": k["score"], "color": col, "value": f"{k['display']}" if k["score"] is not None else None} for k in g["key_params"]]
        left = Table([[f] for f in facts], colWidths=[170])
        left.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        body = Table([[left, Bars(rows, CW - 170 - 28, label_w=118, value_w=64)], [P(g["summary"], "small"), ""]], colWidths=[176, CW - 176 - 14])
        body.setStyle(TableStyle([("SPAN", (0, 1), (1, 1)), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 1), (-1, 1), 5)]))
        flow += [KeepInFrame(CW, 200, [card(body, CW, header=hdr(f"{g['name']}  |  {g['stream'].title()}"), header_color=col)], mode="shrink"), Spacer(1, 7)]
    return [KeepInFrame(CW, 700, flow, mode="shrink")]


def page_skills(d):
    measured = [s for s in d["skills"] if s["score"] is not None]
    flow = [P("Skill analysis and question review", "h1"), Spacer(1, 3),
            P("Skills are scored 0-100 from how you played. A skill is shown only when your games gave enough evidence.", "small"), Spacer(1, 6)]
    if measured:
        rows = []
        for st in T.STREAM_ORDER:
            for s in sorted([x for x in measured if x["stream"] == st], key=lambda x: -x["score"]):
                rows.append({"label": s["name"], "score": s["score"], "color": STREAM[st], "value": f"{s['score']:.0f}  {s['band']}"})
        top = [(short(s["name"]), s["score"]) for s in sorted(measured, key=lambda x: -x["score"])[:8]]
        left = Bars(rows, CW - 212, row_h=13.8, label_w=108, value_w=78)
        right = [P("Top skills", "bold"), Radar(top, 190)] if len(top) >= 3 else [P("A skills chart appears once three or more skills are measured.", "small")]
        flow.append(Table([[left, right]], colWidths=[CW - 200, 200], style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        legend = "  ".join(f"<font color='{STREAM[s].hexval().replace('0x', '#')}'><b>{s.title()}</b></font>" for s in T.STREAM_ORDER)
        flow += [Paragraph(f"Colours: {legend}", S["small"])]
    else:
        flow.append(P("No skill has enough evidence yet. Finish more levels to unlock skills.", "body"))
    missing = [s["name"] for s in d["skills"] if s["score"] is None and s["measurable"]]
    if missing:
        flow += [Spacer(1, 2), P("Not enough data yet: " + ", ".join(missing) + ".", "tiny")]
    flow += [Spacer(1, 6), P("Gameplay examples: decisions you made", "h2")]
    if not d["games"]:
        flow.append(P("No finished game to review yet.", "small"))
    for g in d["games"]:
        if not g["examples"]:
            continue
        rows = []
        for ex in g["examples"][:4]:
            label, fg, bg = RESULT[ex["result"]]
            rows.append([chip(label, fg, bg), [P(ex["title"], "bold"), P(ex["detail"], "small")], P(ex["learn"], "tiny")])
        t = Table(rows, colWidths=[48, CW - 48 - 150 - 14, 150])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 2)]))
        more = len(g["examples"]) - 4
        flow += [P(g["name"], "bold"), t] + ([P(f"(Showing 4 of {len(g['examples'])} decisions.)", "tiny")] if more > 0 else []) + [Spacer(1, 4)]
    return [KeepInFrame(CW, 700, flow, mode="shrink")]


def page_careers(d):
    flow = [P("Strengths and career exploration", "h1"), Spacer(1, 3), P(T.DISCLAIMER, "small"), Spacer(1, 6)]

    def listing(items, empty):
        if not items:
            return [P(empty, "small")]
        return [P(f"<b>{i['name']}</b> - {i['score']:.0f} ({i['band']})", "body", rich=True) for i in items]
    half = (CW - 10) / 2
    cols = Table([[card(listing(d["strong"], "No skill is at 70 or above yet. Keep playing."), half, header=hdr("Strong areas"), header_color=colors.HexColor("#047857")),
                   card(listing(d["growing"], "Nothing below 70 among the skills measured."), half, header=hdr("Developing areas"), header_color=colors.HexColor("#B45309"))]],
                 colWidths=[half + 5, half + 5], hAlign="LEFT")
    cols.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 10)]))
    flow += [cols, Spacer(1, 8), P("Careers to explore (top matches)", "h2")]
    if not d["careers"]:
        flow.append(P("Career ideas appear once enough of your skills have been measured.", "small"))
    for i, c in enumerate(d["careers"], 1):
        why = ", ".join(f"{x['name']} ({x['score']:.0f})" for x in c["contributing"])
        lines = [P(f"<b>Why:</b> {why}.", "small", rich=True)]
        if c["strengths"]:
            lines.append(P("<b>You showed strength in:</b> " + ", ".join(c["strengths"]) + ".", "small", rich=True))
        if c["to_explore"]:
            lines.append(P("<b>Not yet measured:</b> " + ", ".join(c["to_explore"]) + ".", "small", rich=True))
        right = [P(f"{i}. {c['profession']}  <font size=7 color='#64748B'>({c['field']})</font>", "bold", rich=True),
                 Bars([{"label": "Exploration match", "score": c["match_score"], "color": BLUE, "value": f"{c['match_score']:.0f}%"}], CW - 24, row_h=13, label_w=80, value_w=40)] + lines
        t = Table([[right]], colWidths=[CW])
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.7, LINE), ("BACKGROUND", (0, 0), (-1, -1), colors.white), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        flow += [t, Spacer(1, 3)]
    flow += [Spacer(1, 4), P("Your stated interests", "h2"),
             P(", ".join(d["interests"]) if d["interests"] else "No interests recorded yet.", "body"), Spacer(1, 4),
             P("Career exploration activities to try", "h2")]
    acts = [f"<b>{c['profession']}:</b> {c['activity']}" for c in d["careers"][:3]]
    flow += bullets(acts, rich=True) if acts else [P("Play more games to unlock suggestions.", "small")]
    return [KeepInFrame(CW, 700, flow, mode="shrink")]


def qr_image(url, size=82):
    q = qrcode.QRCode(box_size=4, border=1)
    q.add_data(url)
    q.make(fit=True)
    buf = io.BytesIO()
    q.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    buf.seek(0)
    return Image(buf, width=size, height=size)


def page_plan(d, verify_url):
    flow = [P("Personal improvement plan and verification", "h1"), Spacer(1, 4), P("Ideas to grow the skills that showed the most room to improve.", "small"), Spacer(1, 6)]
    if d["plan"]:
        rows = [[P("Skill", "small", bold=True), P("Recommended activity", "small", bold=True), P("Practice task for this week", "small", bold=True)]]
        for p in d["plan"]:
            rows.append([P(f"{p['skill']} ({p['score']:.0f})", "bold"), P(p["activity"], "small"), P(p["task"], "small")])
        t = Table(rows, colWidths=[100, (CW - 100) / 2, (CW - 100) / 2])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PALE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        flow.append(t)
    else:
        flow.append(P("No skill below 70 was measured, so there is no specific area to fix yet. Keep exploring and replaying the games.", "body"))
    if d["unplayed_games"]:
        flow += [Spacer(1, 3), P("Try next: " + ", ".join(d["unplayed_games"]) + " (more evidence makes the report clearer).", "small")]

    def writing_box(title, text=None, lines=3, empty_note=None):
        body = [P(text, "body")] if text else ([P(empty_note, "small")] if empty_note else []) + [Spacer(1, 12 * lines)]
        return card(body, CW, header=hdr(title, colors.white), header_color=colors.HexColor("#334155"), pad=6)
    flow += [Spacer(1, 7), writing_box("Teacher comments", d.get("teacher_comment"), 3, "No teacher comment has been added yet."), Spacer(1, 4),
             writing_box("Parent / guardian and teacher notes (write here)", None, 4), Spacer(1, 6),
             P("Assessment methodology", "h2")] + bullets(T.METHODOLOGY, "tiny") + [Spacer(1, 2), P("Important limitations", "h2")] + bullets(T.LIMITATIONS, "tiny")

    gen = datetime.fromisoformat(d["generated_at"]).strftime("%d %b %Y, %H:%M UTC")
    verify = [P("Report verification", "bold"),
              P(f"<b>Report ID:</b> {d['report_code']}", "small", rich=True), P(f"<b>Generated:</b> {gen}", "small", rich=True),
              P("<b>Verification status:</b> Issued by GameSense from saved gameplay records.", "small", rich=True),
              P(f"<b>Verification code:</b> {d['verification_code']}", "small", rich=True),
              P(f"<b>Data fingerprint:</b> {d['integrity'][:24]}", "small", rich=True),
              P(f"Scan the code or open {verify_url} to confirm this report was issued by GameSense. The page shows no student details.", "tiny")]
    vt = Table([[qr_image(verify_url), verify]], colWidths=[92, CW - 92 - 14])
    vt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, BLUE), ("BACKGROUND", (0, 0), (-1, -1), PAPER), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    flow += [Spacer(1, 8), vt]
    return [KeepInFrame(CW, 700, flow, mode="shrink")]


# ---------------------------------------------------------------- page furniture
def make_cover_canvas(d):
    def draw(c, doc):
        c.saveState()
        for i in range(30):                                   # simple vertical gradient, blue to violet
            f = i / 29
            c.setFillColor(colors.Color(0.145 + 0.2 * f, 0.388 - 0.1 * f, 0.92 - 0.05 * f))
            c.rect(0, H - 320 + i * (320 / 30), W, 320 / 30 + 1, stroke=0, fill=1)
        c.setFillColor(colors.Color(0.93, 0.28, 0.6, alpha=0.35))
        c.circle(W - 40, H - 70, 120, stroke=0, fill=1)
        c.setFillColor(colors.Color(0.96, 0.62, 0.04, alpha=0.4))
        c.circle(W - 110, H - 290, 58, stroke=0, fill=1)
        draw_logo(c, M, H - 100, 52)
        text_at(c, M + 64, H - 80, "GameSense", 26, bold=True, color=colors.white)
        text_at(c, M + 64, H - 96, "Play  |  Assess  |  Discover", 8.5, color=colors.Color(1, 1, 1, alpha=0.85))
        for i, line in enumerate(["STUDENT SKILL &", "CAREER EXPLORATION", "REPORT"]):
            text_at(c, M, H - 190 - i * 36, line, 30, bold=True, color=colors.white)
        text_at(c, M, H - 300, "A personal look at the skills shown through game-based assessment", 10, color=colors.Color(1, 1, 1, alpha=0.9))
        text_at(c, W / 2, 30, f"Page 1 of {TOTAL_PAGES}   |   Report ID {d['report_code']}", 7, color=SOFT, align="center")
        c.restoreState()
    return draw


def make_inner_canvas(d):
    s = d["student"]

    def draw(c, doc):
        c.saveState()
        c.setFillColor(colors.HexColor("#F1F5FF"))
        c.rect(0, H - 52, W, 52, stroke=0, fill=1)
        c.setFillColor(BLUE)
        c.rect(0, H - 54, W, 2.5, stroke=0, fill=1)
        draw_logo(c, M, H - 44, 30)
        text_at(c, M + 38, H - 31, "GameSense", 14, bold=True)
        text_at(c, W - M, H - 26, s["name"], 9, bold=True, align="right")
        text_at(c, W - M, H - 38, f"{s['student_id']}  |  Class {s['grade']}{s['division']}", 7.5, color=SOFT, align="right")
        c.setStrokeColor(LINE)
        c.line(M, 38, W - M, 38)
        text_at(c, M, 26, f"Student Skill & Career Exploration Report  |  {d['report_code']}", 7, color=SOFT)
        text_at(c, W - M, 26, f"Page {doc.page} of {TOTAL_PAGES}", 7, bold=True, color=SOFT, align="right")
        text_at(c, W / 2, 15, "Confidential. For exploration only; not a test result or a prediction.", 6.3, color=SOFT, align="center")
        c.restoreState()
    return draw


def render_report(snapshot: dict, path, public_base_url: str):
    """Write the six-page PDF for `snapshot` to `path`."""
    verify_url = f"{public_base_url.rstrip('/')}/verify/{snapshot['verification_code']}"
    s = snapshot["student"]
    doc = BaseDocTemplate(str(path), pagesize=A4, title=f"GameSense report {snapshot['report_code']}", author="GameSense",
                          subject="Student Skill & Career Exploration Report", creator="GameSense")
    cover_frame = Frame(M, 70, CW, 400, id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    inner_frame = Frame(M, 48, CW, H - 48 - 70, id="inner", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="cover", frames=[cover_frame], onPage=make_cover_canvas(snapshot)),
                          PageTemplate(id="inner", frames=[inner_frame], onPage=make_inner_canvas(snapshot))])
    story = []
    story += page_cover(snapshot) + [NextPageTemplate("inner"), PageBreak()]
    for build in (page_overview, page_games, page_skills, page_careers):
        story += build(snapshot) + [PageBreak()]
    story += page_plan(snapshot, verify_url)
    doc.build(story)
    return path
