"""Bazaar Boss: deterministic shop simulation (pure functions, no Flask/DB).

THE DEMAND AND SALES FORMULA (documented, deterministic, identical in the JS mirror):

    price_eff = price * (100 - discount) / 100                 (rupees)
    F = clamp(1 + elasticity * (ref - price_eff) / ref, 0, 2.5)  price factor: 1 at the market price,
                                                                 higher when cheaper, lower when dearer
    E = product of the demand multipliers of today's events that apply to the product
        (a "customers want discounts" event gives x1.10 if discount >= 10% else x0.85)
    demand = floor(base_demand * T * E * F + 0.5)               T = today's market trend for the product
    sold   = min(demand, units in stock)                         anything above stock is a stock-out
    revenue = sold * price_eff

There is no randomness during play. The whole 10-day scenario (prices, trends, events) is generated once
from a fixed seed, so every student faces exactly the same market and results can be compared and replayed.

Money is stored in paise (integers) to avoid rounding differences. Stock is FIFO; perishables expire.
End-of-day order: sell -> pay rent -> pay loan interest -> expire old stock. Cash below zero = bankrupt.
After day 10 any loan is repaid; unsold stock is valued at LIQUIDATION_PCT of its cost.
"""
import copy
import math
import random

START_CASH = 1_000_000          # Rs 10,000
RENT = 30_000                   # Rs 300 per day
INTEREST_PCT = 2                # per day on the outstanding loan
MAX_LOAN = 500_000              # Rs 5,000
LOAN_STEP = 50_000              # loans move in Rs 500 steps
DAYS = 10
DISCOUNTS = (0, 5, 10, 20)
LIQUIDATION_PCT = 50
MAX_QTY = 500
CALC_CHECK_DAYS = (2, 4, 6, 8, 10)

PRODUCTS = [
    {"id": "milk", "name": "Milk (1 L)", "base_cost": 24, "ref_price": 30, "base_demand": 30, "elasticity": 1.6, "shelf_life": 1},
    {"id": "biscuits", "name": "Biscuits", "base_cost": 8, "ref_price": 12, "base_demand": 45, "elasticity": 1.3, "shelf_life": 4},
    {"id": "soap", "name": "Soap", "base_cost": 20, "ref_price": 30, "base_demand": 25, "elasticity": 1.2, "shelf_life": None},
    {"id": "notebook", "name": "Notebook", "base_cost": 25, "ref_price": 40, "base_demand": 20, "elasticity": 1.0, "shelf_life": None},
]
SUPPLIERS = [
    {"id": "bulk", "name": "Bulk Bhai", "price_pct": 88, "min_order": 30},
    {"id": "local", "name": "Local Mart", "price_pct": 100, "min_order": 1},
    {"id": "quick", "name": "Quick Traders", "price_pct": 112, "min_order": 1},
]

EVENT_TEMPLATES = {
    "festival": {"label": "Festival rush! Everyone is out shopping.", "scope": "all", "demand_mult": 1.5, "announced": True},
    "rainy": {"label": "Rainy day: fewer customers will come.", "scope": "all", "demand_mult": 0.75, "announced": True},
    "rival": {"label": "A rival shop opened nearby: fewer customers and lower market prices.", "scope": "all",
              "demand_mult": 0.9, "ref_mult": 0.95, "announced": False},
    "customer_discount": {"label": "Customers are asking for discounts today.", "scope": "all", "demand_mult": 1.0,
                          "needs_discount": True, "announced": False},
}

# (difficulty, volatility, [(event type, [days], product/supplier id or None)])
SCENARIOS = [
    ("EASY", 0.05, [("festival", [5], None), ("rainy", [8], None), ("customer_discount", [3], None)]),
    ("MEDIUM", 0.10, [("festival", [4], None), ("rainy", [6], None), ("rival", [7, 8, 9, 10], None),
                      ("supplier_increase", [3, 4], "bulk"), ("sudden_demand", [9], "biscuits"),
                      ("customer_discount", [8], None)]),
    ("HARD", 0.18, [("festival", [3, 9], None), ("rainy", [5, 6], None), ("rival", [4, 5, 6, 7, 8, 9, 10], None),
                    ("supplier_increase", [2], "bulk"), ("supplier_increase", [6, 7], "local"),
                    ("sudden_demand", [5], "soap"), ("sudden_demand", [8], "notebook"),
                    ("customer_discount", [7, 10], None)]),
]


def _round(x):
    return int(math.floor(x + 0.5))


def _event(kind, param):
    if kind == "supplier_increase":
        name = next(s["name"] for s in SUPPLIERS if s["id"] == param)
        return {"type": kind, "label": f"{name} raised its prices by 25% today.", "scope": "none",
                "demand_mult": 1.0, "announced": False, "supplier": param, "supplier_mult": 1.25}
    if kind == "sudden_demand":
        name = next(p["name"] for p in PRODUCTS if p["id"] == param)
        return {"type": kind, "label": f"Sudden demand for {name}!", "scope": param,
                "demand_mult": 1.8, "announced": False}
    return {"type": kind, **EVENT_TEMPLATES[kind]}


def generate_scenario(level_no):
    """Deterministic 10-day market for scenario `level_no` (1-3)."""
    difficulty, vol, plan = SCENARIOS[level_no - 1]
    rng = random.Random(9000 + level_no)
    trend = {p["id"]: 1.0 for p in PRODUCTS}
    ctrend = {p["id"]: 1.0 for p in PRODUCTS}
    daily = []
    for day in range(1, DAYS + 1):
        events = [_event(k, param) for k, days, param in plan if day in days]
        d = {"day": day, "trend": {}, "ref": {}, "cost": {}, "events": [], "forecast": []}
        for p in PRODUCTS:
            pid = p["id"]
            trend[pid] = round(max(0.8, min(1.25, trend[pid] + rng.uniform(-vol, vol))), 2)
            ctrend[pid] = round(max(0.85, min(1.2, ctrend[pid] + rng.uniform(-vol / 2, vol / 2))), 2)
            ref = p["ref_price"] * trend[pid]
            for e in events:
                ref *= e.get("ref_mult", 1.0)
            d["trend"][pid] = trend[pid]
            d["ref"][pid] = max(1, _round(ref))
            d["cost"][pid] = {}
            for s in SUPPLIERS:
                mult = 1.0
                for e in events:
                    if e.get("supplier") == s["id"]:
                        mult *= e["supplier_mult"]
                d["cost"][pid][s["id"]] = max(1, _round(p["base_cost"] * s["price_pct"] / 100 * ctrend[pid] * mult))
        d["events"] = events
        daily.append(d)
    for i, d in enumerate(daily[:-1]):   # a heads-up for events that are forecastable (festival, rain)
        d["forecast"] = [e["label"] for e in daily[i + 1]["events"] if e["announced"]]
    return {"difficulty": difficulty, "days": DAYS, "start_cash": START_CASH, "rent": RENT,
            "interest_pct": INTEREST_PCT, "max_loan": MAX_LOAN, "loan_step": LOAN_STEP,
            "products": PRODUCTS, "suppliers": SUPPLIERS, "daily": daily,
            "calc_check_days": list(CALC_CHECK_DAYS)}


# ---------------------------------------------------------------- state and actions
def new_state(config):
    first = config["daily"][0]
    return {"cash": config["start_cash"], "loan": 0,
            "stock": {p["id"]: [] for p in config["products"]},
            "prices": {p["id"]: [first["ref"][p["id"]], 0] for p in config["products"]}}


def stock_units(state, pid):
    return sum(b[0] for b in state["stock"][pid])


def buy(state, config, day_cfg, pid, sid, qty):
    """-> (new_state, cost_paise, None) or (state, 0, error_code)."""
    sup = next((s for s in config["suppliers"] if s["id"] == sid), None)
    if pid not in day_cfg["cost"] or sup is None:
        return state, 0, "unknown_item"
    if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= MAX_QTY:
        return state, 0, "bad_quantity"
    if qty < sup["min_order"]:
        return state, 0, "below_min_order"
    unit = day_cfg["cost"][pid][sid] * 100
    cost = unit * qty
    if cost > state["cash"]:
        return state, 0, "not_enough_cash"
    st = copy.deepcopy(state)
    st["cash"] -= cost
    st["stock"][pid].append([qty, unit, 0])
    return st, cost, None


def set_price(state, day_cfg, pid, price, disc):
    if pid not in state["prices"]:
        return state, "unknown_item"
    if (not isinstance(price, int) or isinstance(price, bool) or not 1 <= price <= 999 or
            disc not in DISCOUNTS or isinstance(disc, bool)):
        return state, "bad_price"
    st = copy.deepcopy(state)
    st["prices"][pid] = [price, disc]
    return st, None


def take_loan(state, amount_paise):
    if (not isinstance(amount_paise, int) or isinstance(amount_paise, bool)
            or amount_paise <= 0 or amount_paise % LOAN_STEP):
        return state, "bad_amount"
    if state["loan"] + amount_paise > MAX_LOAN:
        return state, "loan_cap"
    st = copy.deepcopy(state)
    st["loan"] += amount_paise
    st["cash"] += amount_paise
    return st, None


def repay_loan(state, amount_paise):
    if (not isinstance(amount_paise, int) or isinstance(amount_paise, bool)
            or amount_paise <= 0 or amount_paise % LOAN_STEP):
        return state, "bad_amount"
    if amount_paise > state["loan"] or amount_paise > state["cash"]:
        return state, "cannot_repay"
    st = copy.deepcopy(state)
    st["loan"] -= amount_paise
    st["cash"] -= amount_paise
    return st, None


def forecast_profit_paise(state):
    """What the stock on hand would earn if every unit sold at the applied prices, minus its cost.
    This is the quantity the 'profit forecast' calculation check asks for."""
    total = 0
    for pid, batches in state["stock"].items():
        price, disc = state["prices"][pid]
        for qty, unit, _age in batches:
            total += qty * price * (100 - disc) - qty * unit
    return total


# ---------------------------------------------------------------- the day
def event_multiplier(events, pid, disc):
    e = 1.0
    for ev in events:
        if ev["scope"] not in ("all", pid):
            continue
        e = e * ((1.10 if disc >= 10 else 0.85) if ev.get("needs_discount") else ev["demand_mult"])
    return e


def demand_for(product, day_cfg, price, disc):
    pid = product["id"]
    peff = price * (100 - disc) / 100
    ref = day_cfg["ref"][pid]
    f = max(0.0, min(2.5, 1 + product["elasticity"] * (ref - peff) / ref))
    e = event_multiplier(day_cfg["events"], pid, disc)
    return int(math.floor(product["base_demand"] * day_cfg["trend"][pid] * e * f + 0.5))


def sim_day(state, config, day_cfg):
    """Open the shop for the day. -> (new_state, report)."""
    st = copy.deepcopy(state)
    rep = {"day": day_cfg["day"], "products": {}, "revenue": 0, "cogs": 0, "wastage": 0, "rent": config["rent"],
           "interest": 0, "cash_before_open": state["cash"]}
    for p in config["products"]:
        pid = p["id"]
        batches = st["stock"][pid]
        avail = sum(b[0] for b in batches)
        price, disc = st["prices"][pid]
        demand = demand_for(p, day_cfg, price, disc)
        sold = min(demand, avail)
        need, cogs = sold, 0
        for b in batches:
            take = min(b[0], need)
            b[0] -= take
            cogs += take * b[1]
            need -= take
        st["stock"][pid] = [b for b in batches if b[0] > 0]
        revenue = sold * price * (100 - disc)
        rep["products"][pid] = {"demand": demand, "avail": avail, "sold": sold, "stockout": demand > avail,
                                "revenue": revenue, "cogs": cogs, "price": price, "disc": disc,
                                "wasted_qty": 0, "wasted_cost": 0}
        rep["revenue"] += revenue
        rep["cogs"] += cogs
    rep["interest"] = st["loan"] * config["interest_pct"] // 100
    st["cash"] += rep["revenue"] - config["rent"] - rep["interest"]
    for p in config["products"]:
        keep = []
        for b in st["stock"][p["id"]]:
            b[2] += 1
            if p["shelf_life"] is not None and b[2] >= p["shelf_life"]:
                r = rep["products"][p["id"]]
                r["wasted_qty"] += b[0]
                r["wasted_cost"] += b[0] * b[1]
                rep["wastage"] += b[0] * b[1]
            else:
                keep.append(b)
        st["stock"][p["id"]] = keep
    rep["profit"] = rep["revenue"] - rep["cogs"] - rep["wastage"] - rep["rent"] - rep["interest"]
    rep["cash_after"] = st["cash"]
    rep["bankrupt"] = st["cash"] < 0
    return st, rep


def settle(state):
    """After the last day: repay the loan, value unsold stock at LIQUIDATION_PCT of cost.
    -> (state, result dict)."""
    st = copy.deepcopy(state)
    st["cash"] -= st["loan"]
    st["loan"] = 0
    leftover = sum(b[0] * b[1] for bs in st["stock"].values() for b in bs)
    liquidation = leftover * LIQUIDATION_PCT // 100
    net_worth = st["cash"] + liquidation
    return st, {"cash": st["cash"], "leftover_cost": leftover, "liquidation_value": liquidation,
                "net_worth": net_worth, "profit": net_worth - START_CASH, "bankrupt": st["cash"] < 0}
