"""Extract the 20 Bazaar Boss parameters from raw telemetry of ONE session.

Raw values only; normalisation lives in scoring/. None = not enough evidence ("Not enough data").
The student's whole shop is REPLAYED day by day through the real simulator (game_engine/bazaar.py)
from BUY / SET_PRICE / TAKE_LOAN / REPAY_LOAN / END_DAY events, so cash, stock, sales and profit
are computed here, never taken from the client. Illegal actions are ignored and counted as tampering.

Definitions (also in docs/scoring.md):
* budget_adherence: % of days the student still held at least Rs 1,000 in cash when opening the shop.
* profit_margin: total daily operating profit / total revenue (profit = revenue - cost of goods sold -
  wasted stock - rent - loan interest).
* cost_efficiency: what the same units would have cost at the cheapest eligible supplier / what was paid.
* stock_accuracy: per product-day, 100 * (1 - |stock - demand| / max(stock, demand)); averaged.
* stockout_count: product-days with unmet demand, scaled to a full 10-day run.
* wastage_rate: cost of expired stock / cost of everything bought.
* pricing_strategy: revenue achieved / best revenue available from the same stock over a price grid.
* planning_horizon: of the days with a *forecastable* event (festival, rain), % where the student was ready
  (festival: no stock-out; rain: no wastage).
* loan_usage: % of days with a loan outstanding.
* risk_taking_index: mean of (peak loan as % of the limit, average % of cash spent on stock per day,
  % of product-days priced more than 20% above the market price).
* event_response_time: seconds to the first decision on days that had an event.
* strategy_change_rate: % of (day, product) prices that moved by 5% or more from the previous day.
* loss_recovery: of the loss-making days, % followed by a profitable (or break-even) day.
* calculation_accuracy: % of profit-forecast checks answered within 5% (minimum Rs 10).
* information_use: % of buying days on which the market panel was opened before the first purchase.
* cognitive_fatigue: % slow-down of decision time, days 8-10 vs days 1-3 of the same completed run.
* Response times above MAX_DECISION_S are treated as pauses.
"""
from collections import Counter
from statistics import mean

from ..game_engine import bazaar as B

MAX_DECISION_S = 120.0
RESERVE = 100_000            # Rs 1,000
DECISIONS = {"BUY", "SET_PRICE", "TAKE_LOAN", "REPAY_LOAN"}

PARAMETER_KEYS = [
    "first_decision_time", "avg_decision_time", "budget_adherence", "profit_margin", "cost_efficiency",
    "stock_accuracy", "stockout_count", "wastage_rate", "pricing_strategy", "planning_horizon",
    "loan_usage", "risk_taking_index", "event_response_time", "strategy_change_rate", "loss_recovery",
    "undo_count", "calculation_accuracy", "information_use", "persistence", "cognitive_fatigue",
]
GRID = [round(0.70 + 0.05 * i, 2) for i in range(19)]   # 0.70 ... 1.60 x market price


def _rt(e):
    r = e.get("response_time")
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) and 0 <= r <= MAX_DECISION_S else None


def _day_record(state, day):
    return {"day": day, "rts": [], "first_rt": None, "market": False, "info_first": None, "buys": [],
            "spend": 0, "cash_start": state["cash"], "loans": 0, "loan_open": 0, "report": None,
            "prices_end": None, "calc": [], "undo": 0}


def _replay(levels, events):
    attempts, restarts, tamper = [], 0, 0
    cur = None

    def close():
        nonlocal cur
        if cur:
            attempts.append(cur)
        cur = None

    for e in events:
        t, act, md = e["event_type"], e.get("activity_id"), (e.get("metadata") or {})
        cfg = levels.get(act)
        if t == "LEVEL_START":
            close()
            if cfg:
                cur = {"act": act, "cfg": cfg, "difficulty": cfg.get("difficulty"), "state": B.new_state(cfg),
                       "day": 1, "rec": None, "days": [], "undo": [], "undos": 0, "completed": False,
                       "over": False, "result": None}
            continue
        if cur is None or cur["over"]:
            if t == "RESTART":
                restarts += 1
                close()
            continue
        if t == "RESTART":
            restarts += 1
            close()
            continue

        cfg, day = cur["cfg"], cur["day"]
        day_cfg = cfg["daily"][day - 1] if day <= len(cfg["daily"]) else None
        rec = cur["rec"]
        if t == "DAY_START":
            if rec is not None or md.get("day") != day or day_cfg is None:
                tamper += 1
                continue
            cur["rec"] = _day_record(cur["state"], day)
            cur["undo"] = []
        elif t == "LEVEL_COMPLETE":  # valid only once all 10 days were replayed and the shop is solvent
            if cur["result"] is not None and not cur["result"]["bankrupt"]:
                cur["completed"] = True
            else:
                tamper += 1
            close()
        elif rec is None:
            tamper += 1          # any action outside an open day (or an early LEVEL_COMPLETE)
        elif t == "MARKET_VIEW":
            rec["market"] = True
        elif t in DECISIONS:
            before = cur["state"]
            if t == "BUY":
                st, cost, err = B.buy(before, cfg, day_cfg, md.get("product"), md.get("supplier"), md.get("qty"))
                if not err:
                    qty = md["qty"]
                    eligible = [day_cfg["cost"][md["product"]][s["id"]] for s in cfg["suppliers"] if s["min_order"] <= qty]
                    cheapest = min(eligible) * 100 * qty
                    if not rec["buys"]:
                        rec["info_first"] = rec["market"]
                    rec["buys"].append({"cost": cost, "cheapest": cheapest})
                    rec["spend"] += cost
                    cur["undo"].append((before, cost))
            elif t == "SET_PRICE":
                st, err = B.set_price(before, day_cfg, md.get("product"), md.get("price"), md.get("discount"))
            elif t == "TAKE_LOAN":
                amt = md.get("amount")
                st, err = B.take_loan(before, amt * 100 if isinstance(amt, int) and not isinstance(amt, bool) else None)
                if not err:
                    rec["loans"] += amt * 100
            else:
                amt = md.get("amount")
                st, err = B.repay_loan(before, amt * 100 if isinstance(amt, int) and not isinstance(amt, bool) else None)
            if err:
                tamper += 1
                continue
            cur["state"] = st
            rt = _rt(e)
            if rt is not None:
                rec["rts"].append(rt)
                if rec["first_rt"] is None:
                    rec["first_rt"] = rt
        elif t == "UNDO_BUY":
            if not cur["undo"] or not rec["buys"]:
                tamper += 1
                continue
            cur["state"], cost = cur["undo"].pop()
            rec["buys"].pop()
            rec["spend"] -= cost
            rec["undo"] += 1
            cur["undos"] += 1
        elif t == "CALC_CHECK":
            ans = md.get("answer")
            if day not in cfg["calc_check_days"] or not isinstance(ans, (int, float)) or isinstance(ans, bool):
                tamper += 1
                continue
            truth = B.forecast_profit_paise(cur["state"]) / 100
            rec["calc"].append(abs(ans - truth) <= max(10, 0.05 * abs(truth)))
        elif t == "END_DAY":
            if md.get("day") != day:
                tamper += 1
                continue
            rec["loan_open"] = cur["state"]["loan"]
            rec["prices_end"] = {k: v[0] for k, v in cur["state"]["prices"].items()}
            cur["state"], rep = B.sim_day(cur["state"], cfg, day_cfg)
            rec["report"] = rep
            cur["days"].append(rec)
            cur["rec"], cur["day"] = None, day + 1
            if rep["bankrupt"]:
                cur["over"] = True
            elif day == cfg["days"]:
                cur["state"], cur["result"] = B.settle(cur["state"])
        else:
            tamper += 1
    close()
    return attempts, restarts, tamper


def _best_revenue(product, day_cfg, avail):
    ref, best = day_cfg["ref"][product["id"]], 0
    for k in GRID:
        price = max(1, int(ref * k + 0.5))
        sold = min(B.demand_for(product, day_cfg, price, 0), avail)
        best = max(best, sold * price)
    return best


def extract(levels, events):
    """-> ({parameter: raw|None}, [attempt summaries], {"tamper_events", "restarts"})."""
    attempts, restarts, tamper = _replay(levels, events)
    done = [a for a in attempts if a["completed"]]
    P = dict.fromkeys(PARAMETER_KEYS)
    days = [d for a in attempts for d in a["days"]]
    n = len(days)
    products = {p["id"]: p for p in B.PRODUCTS}

    rts = [r for d in days for r in d["rts"]]
    firsts = [d["first_rt"] for d in days if d["first_rt"] is not None]
    if len(firsts) >= 3:
        P["first_decision_time"] = mean(firsts)
    if len(rts) >= 10:
        P["avg_decision_time"] = mean(rts)

    buys = [b for d in days for b in d["buys"]]
    if n >= 3:
        P["budget_adherence"] = sum(d["report"]["cash_before_open"] >= RESERVE for d in days) / n * 100
        revenue = sum(d["report"]["revenue"] for d in days)
        if revenue > 0:
            P["profit_margin"] = sum(d["report"]["profit"] for d in days) / revenue * 100
        accs = []
        for d in days:
            for r in d["report"]["products"].values():
                top = max(r["avail"], r["demand"])
                if top > 0:
                    accs.append(100 * (1 - abs(r["avail"] - r["demand"]) / top))
        if accs:
            P["stock_accuracy"] = mean(accs)
        P["stockout_count"] = sum(r["stockout"] for d in days for r in d["report"]["products"].values()) / n * 10
        P["loan_usage"] = sum(d["loan_open"] > 0 for d in days) / n * 100
        peak = max(d["loan_open"] for d in days) / B.MAX_LOAN * 100
        shares = [min(100, d["spend"] / max(1, d["cash_start"] + d["loans"]) * 100) for d in days]
        pdays = [(a["cfg"]["daily"][d["day"] - 1], d) for a in attempts for d in a["days"]]
        high = [r["price"] > day_cfg["ref"][pid] * 1.2 for day_cfg, d in pdays for pid, r in d["report"]["products"].items()]
        P["risk_taking_index"] = mean([peak, mean(shares), sum(high) / len(high) * 100])
    if len(buys) >= 3:
        P["cost_efficiency"] = sum(b["cheapest"] for b in buys) / sum(b["cost"] for b in buys) * 100
        spent = sum(b["cost"] for b in buys)
        P["wastage_rate"] = sum(d["report"]["wastage"] for d in days) / spent * 100

    ratios = []
    for a in attempts:
        for d in a["days"]:
            day_cfg = a["cfg"]["daily"][d["day"] - 1]
            for pid, r in d["report"]["products"].items():
                if r["avail"] > 0:
                    best = _best_revenue(products[pid], day_cfg, r["avail"])
                    if best > 0:
                        ratios.append(min(100.0, r["revenue"] / 100 / best * 100))
    if len(ratios) >= 8:
        P["pricing_strategy"] = mean(ratios)

    prepared = []
    for a in attempts:
        for d in a["days"]:
            for ev in a["cfg"]["daily"][d["day"] - 1]["events"]:
                if not ev["announced"]:
                    continue
                if ev["type"] == "festival":
                    prepared.append(not any(r["stockout"] for r in d["report"]["products"].values()))
                elif ev["type"] == "rainy":
                    prepared.append(d["report"]["wastage"] == 0)
    if prepared:
        P["planning_horizon"] = sum(prepared) / len(prepared) * 100

    ev_rts = [d["first_rt"] for a in attempts for d in a["days"]
              if a["cfg"]["daily"][d["day"] - 1]["events"] and d["first_rt"] is not None]
    if len(ev_rts) >= 2:
        P["event_response_time"] = mean(ev_rts)

    changed = total = 0
    for a in attempts:
        for prev, nxt in zip(a["days"], a["days"][1:]):
            for pid, p0 in prev["prices_end"].items():
                total += 1
                changed += abs(nxt["prices_end"][pid] - p0) / p0 >= 0.05
    if total >= 8:
        P["strategy_change_rate"] = changed / total * 100

    losses = recovered = 0
    for a in attempts:
        for prev, nxt in zip(a["days"], a["days"][1:]):
            if prev["report"]["profit"] < 0:
                losses += 1
                recovered += nxt["report"]["profit"] >= 0
    if losses:
        P["loss_recovery"] = recovered / losses * 100

    if attempts:
        P["undo_count"] = float(sum(a["undos"] for a in attempts))
    calc = [c for d in days for c in d["calc"]]
    if len(calc) >= 3:
        P["calculation_accuracy"] = sum(calc) / len(calc) * 100
    buying = [d for d in days if d["info_first"] is not None]
    if len(buying) >= 3:
        P["information_use"] = sum(d["info_first"] for d in buying) / len(buying) * 100
    if len(attempts) >= 2:
        P["persistence"] = len(done) / len(attempts) * 100

    shifts = []
    for a in done:
        early = [r for d in a["days"] if d["day"] <= 3 for r in d["rts"]]
        late = [r for d in a["days"] if d["day"] >= 8 for r in d["rts"]]
        if len(early) >= 3 and len(late) >= 3 and mean(early) > 0:
            shifts.append((mean(late) - mean(early)) / mean(early) * 100)
    if shifts:
        P["cognitive_fatigue"] = mean(shifts)

    summaries = [{"activity_id": a["act"], "difficulty": a["difficulty"], "completed": a["completed"],
                  "moves": len(a["days"]), "optimal": None} for a in attempts]
    return P, summaries, {"tamper_events": tamper, "restarts": restarts}
