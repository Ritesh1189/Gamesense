"""Generates (and guards) the parity fixture shared with the JavaScript copy of the shop simulation.

tests/fixtures/bazaar_parity.json holds a full scenario, a varied 10-day script of actions and the
expected result after every day. This test fails if the Python engine changes and the fixture is
stale; tests/frontend/bazaar_parity.test.mjs replays the same script through logic.js.

Regenerate after a deliberate rule change:   set UPDATE_PARITY_FIXTURE=1 and run this test.
"""
import json
import os
from pathlib import Path

from app.game_engine import bazaar as B

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bazaar_parity.json"


def build():
    cfg = B.generate_scenario(3)                 # hard: every kind of event
    state = B.new_state(cfg)
    actions, expected = [], []

    def do(op, **kw):
        actions.append({"op": op, **kw})

    for day in range(1, 11):
        d = cfg["daily"][day - 1]
        do("day", day=day)
        if day == 2:
            state, err = B.take_loan(state, 200_000); assert err is None
            do("loan", amount=200_000)
        if day == 7:
            state, err = B.repay_loan(state, 100_000); assert err is None
            do("repay", amount=100_000)
        for i, p in enumerate(cfg["products"]):
            sid = ("bulk", "local", "quick")[(day + i) % 3]
            qty = {"milk": 55 if day == 3 else 32, "biscuits": 50, "soap": 32, "notebook": 26}[p["id"]]
            qty = max(qty - B.stock_units(state, p["id"]), cfg["suppliers"][(day + i) % 3]["min_order"])
            new, _, err = B.buy(state, cfg, d, p["id"], sid, qty)
            if err:                                  # e.g. not enough cash: fall back to a small local order
                sid, qty = "local", 5
                new, _, err = B.buy(state, cfg, d, p["id"], sid, qty)
            assert err is None, err
            state = new
            do("buy", product=p["id"], supplier=sid, qty=qty)
        for i, p in enumerate(cfg["products"]):
            disc = 10 if any(e.get("needs_discount") for e in d["events"]) and i % 2 == 0 else (5 if day % 4 == 0 else 0)
            price = max(1, d["ref"][p["id"]] + (3 if day % 3 == 0 else -1 if i == 1 else 0))
            state, err = B.set_price(state, d, p["id"], price, disc); assert err is None
            do("price", product=p["id"], price=price, discount=disc)
        do("forecast", value=B.forecast_profit_paise(state))
        do("end_day", day=day)
        state, rep = B.sim_day(state, cfg, d)
        expected.append(rep)
    state, result = B.settle(state)
    return {"config": cfg, "actions": actions, "expected_days": expected, "expected_settle": result}


def test_parity_fixture_is_current():
    fresh = json.loads(json.dumps(build()))      # round-trip through JSON exactly as Node will read it
    if os.environ.get("UPDATE_PARITY_FIXTURE"):
        FIXTURE.parent.mkdir(exist_ok=True)
        FIXTURE.write_text(json.dumps(fresh, indent=1), encoding="utf8")
    assert FIXTURE.exists(), "run once with UPDATE_PARITY_FIXTURE=1 to create it"
    assert json.loads(FIXTURE.read_text(encoding="utf8")) == fresh, \
        "Python rules changed: regenerate the fixture (UPDATE_PARITY_FIXTURE=1) and re-run the JS parity test"


def test_script_exercises_the_interesting_cases():
    data = build()
    days = data["expected_days"]
    prods = [p for d in days for p in d["products"].values()]
    assert any(p["stockout"] for p in prods) and any(not p["stockout"] for p in prods)
    assert any(p["wasted_qty"] > 0 for p in prods)                       # perishables expire
    assert any(p["disc"] > 0 for p in prods) and any(d["interest"] > 0 for d in days)
    assert {e["type"] for d in data["config"]["daily"] for e in d["events"]} >= {
        "festival", "rainy", "rival", "supplier_increase", "sudden_demand", "customer_discount"}
    assert not any(d["bankrupt"] for d in days)
