import pytest

from app.game_engine import bazaar as B

P = {p["id"]: p for p in B.PRODUCTS}


def day_cfg(day=1, trend=1.0, ref=None, events=(), cost=None):
    """A hand-made day: market price = reference price, no trend, no events unless given."""
    return {"day": day, "trend": {p["id"]: trend for p in B.PRODUCTS},
            "ref": ref or {p["id"]: p["ref_price"] for p in B.PRODUCTS},
            "cost": cost or {p["id"]: {"bulk": p["base_cost"] - 2, "local": p["base_cost"], "quick": p["base_cost"] + 3}
                             for p in B.PRODUCTS},
            "events": list(events), "forecast": []}


CFG = {"products": B.PRODUCTS, "suppliers": B.SUPPLIERS, "rent": B.RENT, "interest_pct": B.INTEREST_PCT,
       "start_cash": B.START_CASH, "days": 10, "calc_check_days": [2], "daily": [day_cfg()]}


def fresh():
    return B.new_state(CFG)


# ---- scenarios -----------------------------------------------------------------------
def test_three_deterministic_scenarios_with_rising_difficulty():
    cs = [B.generate_scenario(n) for n in (1, 2, 3)]
    assert [c["difficulty"] for c in cs] == ["EASY", "MEDIUM", "HARD"]
    assert B.generate_scenario(2) == B.generate_scenario(2)
    assert B.generate_scenario(2) != B.generate_scenario(3)
    n_events = [sum(len(d["events"]) for d in c["daily"]) for c in cs]
    assert n_events[0] < n_events[1] < n_events[2]
    for c in cs:
        assert len(c["daily"]) == 10 and c["start_cash"] == 1_000_000
        for d in c["daily"]:
            assert all(isinstance(v, int) and v >= 1 for v in d["ref"].values())
            assert all(isinstance(v, int) and v >= 1 for per in d["cost"].values() for v in per.values())
            assert all(0.8 <= v <= 1.25 for v in d["trend"].values())


def test_supplier_prices_ordered_and_supplier_increase_hits_only_that_supplier():
    c = B.generate_scenario(2)
    day1 = c["daily"][0]
    for pid, per in day1["cost"].items():
        assert per["bulk"] <= per["local"] <= per["quick"]
    day3 = c["daily"][2]                                         # Bulk Bhai +25% (medium)
    assert [e["type"] for e in day3["events"]] == ["supplier_increase"]
    base = [c["daily"][1]["cost"]["soap"][s] for s in ("bulk", "local")]
    assert day3["cost"]["soap"]["bulk"] > base[0] * 1.1           # up sharply
    assert abs(day3["cost"]["soap"]["local"] - base[1]) <= 3      # others only follow their normal drift


def test_forecastable_events_are_announced_the_day_before_and_surprises_are_not():
    c = B.generate_scenario(2)
    assert "Festival" in c["daily"][2]["forecast"][0]            # festival is day 4
    assert c["daily"][5]["forecast"] == [] or "Rival" not in str(c["daily"][5]["forecast"])
    d7 = c["daily"][6]
    assert [e["type"] for e in d7["events"]] == ["rival"] and not d7["events"][0]["announced"]
    assert c["daily"][5]["forecast"] == [] or all("rival" not in f.lower() for f in c["daily"][5]["forecast"])


def test_rival_shop_lowers_market_prices():
    c = B.generate_scenario(2)
    before, after = c["daily"][5]["ref"]["soap"], c["daily"][6]["ref"]["soap"]
    assert after < before + 1                                    # ~5% price cut on top of drift


# ---- demand formula (hand calculated) -----------------------------------------------
@pytest.mark.parametrize("pid,price,disc,expected", [
    ("soap", 30, 0, 25),        # at market price: F = 1                       -> 25
    ("soap", 36, 0, 19),        # 1 + 1.2*(30-36)/30 = 0.76                    -> 19
    ("soap", 30, 10, 28),       # eff 27: 1 + 1.2*3/30 = 1.12                  -> 28
    ("soap", 60, 0, 0),         # far too dear: F would be negative, clamps to 0
    ("soap", 1, 0, 54),         # eff 1: 1 + 1.2*29/30 = 2.16 (below the cap)  -> 54
    ("milk", 1, 0, 75),         # 1 + 1.6*29/30 = 2.55: clamps to 2.5          -> 30 * 2.5
])
def test_demand_formula(pid, price, disc, expected):
    assert B.demand_for(P[pid], day_cfg(), price, disc) == expected


def test_demand_uses_market_trend_and_reference_price_of_the_day():
    assert B.demand_for(P["soap"], day_cfg(trend=1.2), 30, 0) == 30          # 25 * 1.2
    cheaper_market = day_cfg(ref={**{p["id"]: p["ref_price"] for p in B.PRODUCTS}, "soap": 24})
    assert B.demand_for(P["soap"], cheaper_market, 30, 0) < 25               # priced above a lower market


def test_events_multiply_demand_for_all_or_for_one_product():
    festival = {"scope": "all", "demand_mult": 1.5}
    rain = {"scope": "all", "demand_mult": 0.75}
    surge = {"scope": "soap", "demand_mult": 1.8}
    assert B.demand_for(P["soap"], day_cfg(events=[festival]), 30, 0) == int(25 * 1.5 + 0.5)       # 38
    assert B.demand_for(P["soap"], day_cfg(events=[festival, rain]), 30, 0) == int(25 * 1.5 * 0.75 + 0.5)
    assert B.demand_for(P["soap"], day_cfg(events=[surge]), 30, 0) == 45
    assert B.demand_for(P["notebook"], day_cfg(events=[surge]), 40, 0) == 20   # surge was for soap only


def test_customer_discount_event_rewards_a_real_discount():
    ev = {"scope": "all", "demand_mult": 1.0, "needs_discount": True}
    nobody = B.demand_for(P["soap"], day_cfg(events=[ev]), 30, 0)           # x0.85
    small = B.demand_for(P["soap"], day_cfg(events=[ev]), 30, 5)            # still x0.85
    big = B.demand_for(P["soap"], day_cfg(events=[ev]), 30, 10)             # x1.10 on top of the cheaper price
    assert nobody == int(25 * 0.85 + 0.5) == 21 and big > 25 and small < big


# ---- selling, stock, cash -------------------------------------------------------------
def stocked(**units):
    st = fresh()
    for pid, qty in units.items():
        st, _, err = B.buy(st, CFG, day_cfg(), pid, "local", qty)
        assert err is None
    return st


def test_sales_are_limited_by_stock_and_flag_a_stockout():
    st = stocked(soap=10)
    st, rep = B.sim_day(st, CFG, day_cfg())
    r = rep["products"]["soap"]
    assert (r["demand"], r["avail"], r["sold"], r["stockout"]) == (25, 10, 10, True)
    assert r["revenue"] == 10 * 30 * 100 and isinstance(r["revenue"], int)    # paise
    assert not rep["products"]["notebook"]["sold"] and rep["products"]["notebook"]["stockout"]   # nothing in stock, demand 20


def test_no_stockout_when_stock_covers_demand_and_leftover_is_kept():
    st = stocked(soap=40)
    st, rep = B.sim_day(st, CFG, day_cfg())
    assert not rep["products"]["soap"]["stockout"] and B.stock_units(st, "soap") == 15


def test_discount_reduces_revenue_per_unit():
    st = stocked(soap=100)
    st, _ = B.set_price(st, day_cfg(), "soap", 30, 10)
    _, rep = B.sim_day(st, CFG, day_cfg())
    r = rep["products"]["soap"]
    assert r["revenue"] == r["sold"] * 30 * 90                               # 10% off, in paise


def test_fifo_cost_of_goods_and_profit():
    st = fresh()
    st, _, _ = B.buy(st, CFG, day_cfg(), "soap", "local", 10)                # 10 @ Rs 20
    st, _, _ = B.buy(st, CFG, day_cfg(), "soap", "quick", 20)                # 20 @ Rs 23
    st, rep = B.sim_day(st, CFG, day_cfg())                                  # demand 25: all 10 old + 15 new
    r = rep["products"]["soap"]
    assert r["sold"] == 25 and r["cogs"] == 10 * 2000 + 15 * 2300
    assert rep["profit"] == rep["revenue"] - rep["cogs"] - rep["wastage"] - B.RENT - rep["interest"]
    assert B.stock_units(st, "soap") == 5 and st["stock"]["soap"][0][1] == 2300   # newer batch left


def test_rent_and_interest_are_paid_every_day():
    st = fresh()
    st, err = B.take_loan(st, 100_000)
    assert err is None
    cash0 = st["cash"]
    st, rep = B.sim_day(st, CFG, day_cfg())
    assert rep["interest"] == 2000 and st["cash"] == cash0 - B.RENT - 2000    # 2% of Rs 1,000 = Rs 20


def test_milk_expires_overnight_but_soap_does_not_and_biscuits_last_four_nights():
    st = stocked(milk=100, soap=100, biscuits=100)
    st, rep = B.sim_day(st, CFG, day_cfg())
    assert B.stock_units(st, "milk") == 0 and rep["products"]["milk"]["wasted_qty"] == 100 - 30
    assert rep["products"]["milk"]["wasted_cost"] == 70 * 2400 and rep["wastage"] >= 70 * 2400
    assert B.stock_units(st, "soap") == 75 and rep["products"]["soap"]["wasted_qty"] == 0
    left = B.stock_units(st, "biscuits")
    for _ in range(3):                                      # nights 2,3,4: biscuits age 1,2,3 survive; sold down each day
        st, _ = B.sim_day(st, CFG, day_cfg())
        left = B.stock_units(st, "biscuits")
    assert left == 0 or all(b[2] < 4 for b in st["stock"]["biscuits"])
    st, rep = B.sim_day(st, CFG, day_cfg())
    assert all(b[2] < 4 for b in st["stock"]["biscuits"])   # anything reaching age 4 was thrown away


def test_cash_below_zero_means_bankrupt():
    st = fresh()
    st["cash"] = 10_000                                     # Rs 100, rent Rs 300, nothing to sell
    st, rep = B.sim_day(st, CFG, day_cfg())
    assert rep["bankrupt"] and st["cash"] < 0


# ---- buying, pricing, loans -----------------------------------------------------------
def test_buy_rules():
    st, d = fresh(), day_cfg()
    ok, cost, err = B.buy(st, CFG, d, "soap", "local", 5)
    assert err is None and cost == 5 * 2000 and ok["cash"] == st["cash"] - cost and st["cash"] == B.START_CASH   # original untouched
    assert B.buy(st, CFG, d, "soap", "bulk", 29)[2] == "below_min_order"      # Bulk Bhai wants 30+
    assert B.buy(st, CFG, d, "soap", "bulk", 30)[2] is None
    assert B.buy(st, CFG, d, "soap", "local", 0)[2] == "bad_quantity"
    assert B.buy(st, CFG, d, "soap", "local", 501)[2] == "bad_quantity"
    assert B.buy(st, CFG, d, "soap", "local", True)[2] == "bad_quantity"
    assert B.buy(st, CFG, d, "gold", "local", 1)[2] == "unknown_item"
    assert B.buy(st, CFG, d, "soap", "nobody", 1)[2] == "unknown_item"
    assert B.buy(st, CFG, d, "notebook", "local", 500)[2] == "not_enough_cash"   # 500 * 25 > 10,000


def test_set_price_rules():
    st, d = fresh(), day_cfg()
    assert B.set_price(st, d, "soap", 35, 10)[1] is None
    for bad in [(0, 0), (1000, 0), (30, 7), (30.5, 0), (True, 0)]:
        assert B.set_price(st, d, "soap", *bad)[1] == "bad_price"
    assert B.set_price(st, d, "gold", 30, 0)[1] == "unknown_item"


def test_loan_rules_and_repayment():
    st = fresh()
    st, err = B.take_loan(st, 100_000)
    assert err is None and st["loan"] == 100_000 and st["cash"] == B.START_CASH + 100_000
    assert B.take_loan(st, 450_000)[1] == "loan_cap" and B.take_loan(st, 123)[1] == "bad_amount"
    assert B.take_loan(st, 0)[1] == "bad_amount"
    assert B.take_loan(st, 400_000)[1] is None            # exactly the Rs 5,000 limit is allowed
    st, _ = B.repay_loan(st, 400_000)
    st, err = B.repay_loan(st, 50_000)
    assert err is None and st["loan"] == 50_000
    assert B.repay_loan(st, 100_000)[1] == "cannot_repay"                    # more than owed
    broke = fresh(); broke["loan"] = 50_000; broke["cash"] = 0
    assert B.repay_loan(broke, 50_000)[1] == "cannot_repay"                  # no cash


def test_forecast_profit_matches_stock_value():
    st = fresh()
    st, _, _ = B.buy(st, CFG, day_cfg(), "soap", "local", 10)                # cost 200
    st, _ = B.set_price(st, day_cfg(), "soap", 30, 10)                       # sells at 27
    assert B.forecast_profit_paise(st) == 10 * 27 * 100 - 10 * 2000          # Rs 70


def test_settle_repays_loan_and_values_stock_at_half_cost():
    st = fresh()
    st, _ = B.take_loan(st, 100_000)
    st, _, _ = B.buy(st, CFG, day_cfg(), "soap", "local", 10)                # stock cost Rs 200
    st, res = B.settle(st)
    assert st["loan"] == 0 and res["leftover_cost"] == 20_000 and res["liquidation_value"] == 10_000
    assert res["cash"] == B.START_CASH + 100_000 - 20_000 - 100_000
    assert res["profit"] == res["net_worth"] - B.START_CASH == -10_000       # lost Rs 100 on the unsold stock
    assert not res["bankrupt"]
