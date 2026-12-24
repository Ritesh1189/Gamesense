"""Extractor tests drive simulated shopkeepers through the real simulator."""
from datetime import datetime, timedelta, timezone

from app.analytics.bazaar_params import PARAMETER_KEYS, extract
from app.game_engine import bazaar as B

T0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
ACT = "LEVEL-01"
CFG = {**B.generate_scenario(1)}
LEVELS = {ACT: CFG, "LEVEL-02": B.generate_scenario(2)}
PIDS = [p["id"] for p in B.PRODUCTS]


class Shop:
    """Builds the event log a real client would send, while tracking the true state."""

    def __init__(self, act=ACT, levels=LEVELS):
        self.events, self.t, self.act, self.cfg = [], T0, act, levels[act]
        self.state = B.new_state(self.cfg)
        self.day = 0

    def add(self, etype, rt=None, gap=0.5, **md):
        self.t += timedelta(seconds=gap if rt is None else rt)
        self.events.append({"event_type": etype, "activity_id": self.act, "response_time": rt,
                            "timestamp": self.t, "metadata": md})

    def start(self):
        self.add("LEVEL_START")

    def open_day(self):
        self.day += 1
        self.add("DAY_START", day=self.day)
        return self.cfg["daily"][self.day - 1]

    def buy(self, pid, qty, sid="local", rt=2.0):
        d = self.cfg["daily"][self.day - 1]
        self.state, _, err = B.buy(self.state, self.cfg, d, pid, sid, qty)
        assert err is None, err
        self.add("BUY", rt=rt, product=pid, supplier=sid, qty=qty)

    def price(self, pid, price, disc=0, rt=2.0):
        self.state, err = B.set_price(self.state, None, pid, price, disc)
        assert err is None
        self.add("SET_PRICE", rt=rt, product=pid, price=price, discount=disc)

    def end_day(self):
        d = self.cfg["daily"][self.day - 1]
        self.add("END_DAY", day=self.day)
        self.state, rep = B.sim_day(self.state, self.cfg, d)
        if self.day == self.cfg["days"] and not rep["bankrupt"]:
            self.state, self.result = B.settle(self.state)
        return rep

    def normal_day(self, cover=1.0, rt=2.0, market=True, prices_at_ref=True, sid="local"):
        """Look at the market, stock up to roughly `cover` x base demand, price at market, open the shop."""
        d = self.open_day()
        if market:
            self.add("MARKET_VIEW", day=self.day)
        for p in B.PRODUCTS:
            need = int(p["base_demand"] * cover) - B.stock_units(self.state, p["id"])
            if need > 0:
                self.buy(p["id"], need, sid, rt)
        for p in B.PRODUCTS:
            if prices_at_ref:
                self.price(p["id"], d["ref"][p["id"]], 0, rt)
        return self.end_day()

    def full_run(self, **kw):
        self.start()
        reps = [self.normal_day(**kw) for _ in range(10)]
        self.add("LEVEL_COMPLETE")
        return reps


def test_no_events_gives_no_data():
    P, summaries, meta = extract(LEVELS, [])
    assert list(P) == PARAMETER_KEYS and len(PARAMETER_KEYS) == 20
    assert all(v is None for v in P.values()) and summaries == [] and meta["tamper_events"] == 0


def test_full_run_matches_an_independent_simulation():
    s = Shop()
    reps = s.full_run()
    P, summaries, meta = extract(LEVELS, s.events)
    assert meta["tamper_events"] == 0 and summaries[0]["completed"] and summaries[0]["moves"] == 10
    revenue = sum(r["revenue"] for r in reps)
    assert abs(P["profit_margin"] - sum(r["profit"] for r in reps) / revenue * 100) < 1e-9
    assert P["stockout_count"] == sum(p["stockout"] for r in reps for p in r["products"].values())  # already per 10 days
    assert P["budget_adherence"] == 100.0                      # never dropped under Rs 1,000 before opening
    assert P["cost_efficiency"] < 100                           # Local Mart is never the cheapest
    assert P["persistence"] is None and P["loss_recovery"] is None   # one run, no loss days
    assert P["information_use"] == 100.0                        # market panel before every first purchase
    assert P["loan_usage"] == 0.0 and P["undo_count"] == 0


def test_buying_from_the_cheapest_eligible_supplier_gives_full_cost_efficiency():
    s = Shop()
    s.start()
    for _ in range(4):
        d = s.open_day()
        for p in B.PRODUCTS:
            sid = "bulk" if d["cost"][p["id"]]["bulk"] <= d["cost"][p["id"]]["local"] else "local"
            qty = 40 if sid == "bulk" else int(p["base_demand"])
            s.buy(p["id"], qty, sid)
        s.end_day()
    assert extract(LEVELS, s.events)[0]["cost_efficiency"] == 100.0
    q = Shop()
    q.start()
    for _ in range(4):
        q.open_day()
        for p in B.PRODUCTS:
            q.buy(p["id"], 20, "quick")
        q.end_day()
    assert extract(LEVELS, q.events)[0]["cost_efficiency"] < 95


def test_information_use_requires_viewing_the_market_before_buying():
    s = Shop()
    s.start()
    for i in range(4):
        s.normal_day(market=(i < 2))
    assert extract(LEVELS, s.events)[0]["information_use"] == 50.0


def test_overbuying_perishables_creates_wastage_and_a_loss_that_is_later_recovered():
    s = Shop()
    s.start()
    d = s.open_day()
    s.buy("milk", 300)                                   # 300 milk, only ~30 sell; the rest expires
    for pid in ("biscuits", "soap", "notebook"):
        s.buy(pid, 20)
    s.end_day()
    s.normal_day(); s.normal_day()
    P, _, _ = extract(LEVELS, s.events)
    assert P["wastage_rate"] > 40
    assert P["loss_recovery"] == 100.0                   # the loss day was followed by profit
    assert P["stock_accuracy"] is not None


def test_pricing_strategy_rewards_sensible_prices():
    good, greedy = Shop(), Shop()
    for shop, mult in ((good, 1.0), (greedy, 1.7)):
        shop.start()
        for _ in range(4):
            d = shop.open_day()
            for p in B.PRODUCTS:
                shop.buy(p["id"], int(p["base_demand"] * 1.3))
            for p in B.PRODUCTS:
                shop.price(p["id"], max(1, int(d["ref"][p["id"]] * mult)))
            shop.end_day()
    pg, pb = extract(LEVELS, good.events)[0], extract(LEVELS, greedy.events)[0]
    assert pg["pricing_strategy"] > 85 and pb["pricing_strategy"] < pg["pricing_strategy"] - 20


def test_planning_horizon_counts_only_forecastable_events():
    # Easy scenario: festival on day 5 (forecast on day 4). Stock up for it -> prepared.
    s = Shop()
    s.start()
    for _ in range(4):
        s.normal_day()
    d = s.open_day()                                      # day 5 = festival
    assert d["events"][0]["type"] == "festival"
    s.add("MARKET_VIEW", day=5)
    for p in B.PRODUCTS:
        s.buy(p["id"], int(p["base_demand"] * 2.2))
    s.end_day()
    assert extract(LEVELS, s.events)[0]["planning_horizon"] == 100.0
    # Unprepared: thin stock on the festival day.
    t = Shop()
    t.start()
    for _ in range(4):
        t.normal_day()
    t.open_day()
    for p in B.PRODUCTS:
        t.buy(p["id"], 5)
    t.end_day()
    assert extract(LEVELS, t.events)[0]["planning_horizon"] == 0.0


def test_loans_drive_loan_usage_and_risk():
    s = Shop()
    s.start()
    for i in range(4):
        s.open_day()
        if i == 0:
            s.add("TAKE_LOAN", rt=2.0, amount=3000)
            s.state, _ = B.take_loan(s.state, 300_000)
        for p in B.PRODUCTS:
            s.buy(p["id"], 40)
        s.end_day()
    P, _, meta = extract(LEVELS, s.events)
    assert meta["tamper_events"] == 0 and P["loan_usage"] == 100.0
    assert P["risk_taking_index"] > 20                    # 60% of the limit plus heavy spending...
    calm = Shop(); calm.start()
    for _ in range(4):
        calm.normal_day()
    assert P["risk_taking_index"] > 3 * extract(LEVELS, calm.events)[0]["risk_taking_index"]   # ...far above a no-loan run


def test_undo_buy_restores_cash_and_is_counted():
    s = Shop()
    s.start()
    s.open_day()
    s.buy("soap", 20)
    s.add("UNDO_BUY")
    s.state = B.new_state(s.cfg)                          # the undo put the shop back to the start
    for p in B.PRODUCTS:
        s.buy(p["id"], 20)
    s.end_day()
    P, _, meta = extract(LEVELS, s.events)
    assert P["undo_count"] == 1 and meta["tamper_events"] == 0
    assert P["cost_efficiency"] is not None               # the undone purchase is not counted, the 4 later ones are
    # a student cannot undo what they never bought
    t = Shop(); t.start(); t.open_day(); t.add("UNDO_BUY")
    assert extract(LEVELS, t.events)[2]["tamper_events"] == 1


def test_calculation_checks_are_marked_against_the_true_forecast():
    s = Shop()
    s.start()
    answers = []
    for day in range(1, 7):
        d = s.open_day()
        for p in B.PRODUCTS:
            s.buy(p["id"], 20)
            s.price(p["id"], d["ref"][p["id"]])
        if day in (2, 4, 6):
            truth = B.forecast_profit_paise(s.state) / 100
            answers.append(truth)
            s.add("CALC_CHECK", answer=truth if day != 6 else truth * 1.5)   # last one is wrong
        s.end_day()
    assert round(extract(LEVELS, s.events)[0]["calculation_accuracy"], 2) == 66.67
    bad = Shop(); bad.start(); bad.open_day()
    bad.add("CALC_CHECK", answer=100)                     # day 1 is not a check day
    assert extract(LEVELS, bad.events)[2]["tamper_events"] == 1


def test_bankruptcy_ends_the_run_and_blocks_completion():
    s = Shop()
    s.start()
    d = s.open_day()
    for p in B.PRODUCTS:
        s.price(p["id"], 999)                              # nothing sells at these prices
    unit = d["cost"]["notebook"]["local"] * 100
    s.buy("notebook", (s.state["cash"] - 12_500) // unit, "local")      # leave under Rs 300 of cash: rent will break the shop
    rep = s.end_day()
    assert rep["bankrupt"]
    s.add("DAY_START", day=2)                              # ignored: the shop is closed
    s.add("LEVEL_COMPLETE")
    P, summaries, _ = extract(LEVELS, s.events)
    assert summaries[0]["completed"] is False and summaries[0]["moves"] == 1


def test_tampering_is_ignored_not_trusted():
    s = Shop()
    s.start()
    s.add("BUY", product="soap", supplier="local", qty=5)                     # no day open
    s.open_day()
    s.add("BUY", product="soap", supplier="bulk", qty=5)                     # below Bulk Bhai's minimum order
    s.add("BUY", product="notebook", supplier="local", qty=500)              # more than the cash
    s.add("BUY", product="soap", supplier="local", qty=-3)
    s.add("SET_PRICE", product="soap", price=0, discount=0)
    s.add("SET_PRICE", product="soap", price=30, discount=33)
    s.add("TAKE_LOAN", amount=99999)
    s.add("REPAY_LOAN", amount=500)                                           # nothing borrowed
    s.add("END_DAY", day=7)                                                    # wrong day
    s.add("DAY_START", day=1)                                                  # day already open
    s.add("MYSTERY")
    s.add("LEVEL_COMPLETE")                                                    # not finished (also closes the attempt)
    P, summaries, meta = extract(LEVELS, s.events)
    assert meta["tamper_events"] == 12
    assert summaries[0]["completed"] is False and summaries[0]["moves"] == 0


def test_restart_lowers_persistence():
    s = Shop()
    s.start(); s.normal_day(); s.add("RESTART")
    s.day, s.state = 0, B.new_state(s.cfg)
    s.full_run()
    P, summaries, meta = extract(LEVELS, s.events)
    assert [x["completed"] for x in summaries] == [False, True] and meta["restarts"] == 1
    assert P["persistence"] == 50.0


def test_fatigue_compares_the_end_of_a_run_with_its_start():
    s = Shop()
    s.start()
    for day in range(1, 11):
        s.normal_day(rt=2.0 if day <= 3 else 4.0 if day >= 8 else 3.0)
    s.add("LEVEL_COMPLETE")
    assert extract(LEVELS, s.events)[0]["cognitive_fatigue"] == 100.0


def test_pauses_over_the_limit_are_excluded_from_timing():
    s = Shop()
    s.start()
    for day in range(1, 5):
        s.normal_day(rt=900.0 if day == 1 else 2.0)
    P = extract(LEVELS, s.events)[0]
    assert P["avg_decision_time"] == 2.0 and P["first_decision_time"] == 2.0   # day 1's 900s excluded (3 days left)


def test_event_response_time_uses_event_days_only():
    s = Shop()
    s.start()
    for day in range(1, 9):
        s.normal_day(rt=5.0 if day in (3, 5, 8) else 1.0)       # easy scenario events are on days 3, 5, 8
    assert extract(LEVELS, s.events)[0]["event_response_time"] == 5.0


def test_strategy_change_rate_counts_real_price_moves():
    s = Shop()
    s.start()
    for day in range(1, 5):
        d = s.open_day()
        for p in B.PRODUCTS:
            s.buy(p["id"], int(p["base_demand"]))
            s.price(p["id"], 30 if day % 2 else 45)             # flip-flopping the same prices
        s.end_day()
    assert extract(LEVELS, s.events)[0]["strategy_change_rate"] == 100.0
    t = Shop()
    t.start()
    for day in range(1, 5):
        d = t.open_day()
        for p in B.PRODUCTS:
            t.buy(p["id"], int(p["base_demand"]))
            t.price(p["id"], 30)
        t.end_day()
    assert extract(LEVELS, t.events)[0]["strategy_change_rate"] == 0.0
