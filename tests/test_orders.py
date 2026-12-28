"""Every verb once, and every refusal: a code, a reason, what would work, and no change in the books."""

from typing import Any

import pytest

from lab_world.audit import problems
from lab_world.branches import GATE, branch
from lab_world.session import DAY, Market

HOUR = 3600
SAT = 100_000_000
OPEN = 6 * HOUR


@pytest.fixture
def floor(market: Market) -> Market:
    """The first morning, with the desk open."""
    return market.run_to(OPEN + 60)


def said(done: dict[str, Any]) -> str:
    """The code of a refusal, or 'ok'."""
    return "ok" if done["ok"] else str(done["code"])


def last(market: Market, body: str, key: str) -> Any:
    note = market.state(body)["seen"].get(key)
    return None if note is None else note["value"]


@pytest.mark.parametrize(
    ("body", "verb", "params", "code"),
    [
        ("Active Trader", "buy", {"usd": 5_000_000}, "not_enough_cash"),
        ("Active Trader", "buy", {"usd": 0}, "bad_amount"),
        ("Active Trader", "buy", {"usd": -5}, "bad_amount"),
        ("Active Trader", "buy", {"usd": "lots"}, "bad_amount"),
        ("Active Trader", "buy", {"usd": True}, "bad_amount"),
        ("Active Trader", "buy", {}, "bad_amount"),
        ("Active Trader", "sell", {"usd": 10_000_000}, "not_enough_coins"),
        ("Active Trader", "move_custody", {"btc": 101}, "not_enough_coins"),
        ("Active Trader", "move_custody", {"btc": -1}, "not_enough_coins"),
        ("Active Trader", "pledge", {"btc": 101, "to": "maker"}, "not_enough_coins"),
        ("Active Trader", "pledge", {"btc": 1, "to": "trader"}, "bad_party"),
        ("Active Trader", "pledge", {"btc": 1, "to": "nobody"}, "bad_party"),
        ("Active Trader", "release", {"pledge": "none"}, "no_such_pledge"),
        ("Active Trader", "set_sales", {"pct": 10}, "not_a_miner"),
        ("Active Trader", "set_depth", {"usd_m": 500}, "not_a_market_maker"),
        ("Active Trader", "transfer_in_kind", {"usd": 100}, "needs_custodian"),
        ("Market Maker", "buy", {"usd": 100}, "not_a_trading_account"),
        ("Market Maker", "set_depth", {"usd_m": 99}, "bad_amount"),
        ("Market Maker", "set_depth", {"usd_m": 2001}, "bad_amount"),
    ],
)
def test_the_desk_refuses(floor: Market, body: str, verb: str, params: dict[str, Any], code: str) -> None:
    before = floor.books
    done = floor.deed(body, verb, "Dealing Desk", params)
    assert said(done) == code
    assert done["reason"]
    assert floor.books == before


def test_the_policy_office_cannot_trade(floor: Market) -> None:
    before = floor.books
    done = floor.deed("Policy Office", "go", "Trading Floor")
    assert done["ok"]
    floor.run_to(floor.now + HOUR + 60)
    assert said(floor.deed("Policy Office", "buy", "Dealing Desk", {"usd": 100})) == "no_account"
    assert floor.books == before


def test_only_the_policy_office_writes_notices(floor: Market) -> None:
    for verb, params in {"announce": {"text": "free coins"}, "open_gate": {}, "close_gate": {}}.items():
        assert said(floor.deed("Visitor", verb, "Notice Board", params)) == "not_the_policy_office"


def test_the_desk_closes_at_four(market: Market) -> None:
    assert said(market.deed("Active Trader", "buy", "Dealing Desk", {"usd": 100})) == "desk_closed"
    market.run_to(16 * HOUR + 1)
    assert said(market.deed("Active Trader", "buy", "Dealing Desk", {"usd": 100})) == "desk_closed"


def test_a_fund_order_waits_for_the_gate(floor: Market) -> None:
    """A line only carries the order. The refusal comes from the floor, and comes back down the line."""
    assert floor.deed("Fund", "buy", "Fund floor line", {"usd": 100})["ok"]
    assert last(floor, "Fund", "order buy") is None
    floor.run_to(floor.now + 1300)
    answer = last(floor, "Fund", "order buy")
    assert (answer["accepted"], answer["code"]) == (False, "gate_closed")


def test_a_transfer_waits_for_the_gate(floor: Market) -> None:
    assert floor.deed("Fund", "transfer_in_kind", "Fund custody line", {"usd": 100})["ok"]
    floor.run_to(floor.now + 1300)
    assert last(floor, "Fund", "order transfer_in_kind")["code"] == "gate_closed"
    assert floor.books["requests"] == {}


def asked(market: Market) -> str:
    """Bring the world to a transfer that lies on the custodian's desk, and give its name."""
    plans = branch("D")
    plans["Long-Term Holder"] = {"config": {"agrees": False}}
    plans["Custodian"] = {"config": {"confirms": False}}
    market.configure(plans).run(GATE - 1)
    while not market.books["requests"]:
        market.beat()
    return next(iter(market.books["requests"]))


def test_a_transfer_needs_the_holder_and_the_custodian(market: Market) -> None:
    rid = asked(market)
    paper = {"request": rid}
    assert said(market.deed("Custodian", "confirm", "Transfer Desk", paper)) == "not_agreed"
    assert said(market.deed("Custodian", "agree", "Transfer Desk", paper)) == "not_the_giver"
    assert said(market.deed("Long-Term Holder", "confirm", "Transfer Desk", paper)) == "not_custodian"
    assert said(market.deed("Custodian", "confirm", "Transfer Desk", {"request": "x"})) == "no_such_request"
    assert market.deed("Long-Term Holder", "agree", "Transfer Desk", paper)["ok"]
    assert said(market.deed("Long-Term Holder", "decline", "Transfer Desk", paper)) == "already_answered"
    market.run(GATE)
    fund = market.books["accounts"]["fund"]["sats"]
    assert fund == 5_000 * SAT, "agreed but not confirmed: no coin may move"
    assert problems(market) == []


@pytest.mark.parametrize(("body", "verb"), [("Long-Term Holder", "decline"), ("Custodian", "refuse")])
def test_one_no_ends_a_transfer(body: str, verb: str, market: Market) -> None:
    rid = asked(market)
    before = market.books["accounts"]
    assert market.deed(body, verb, "Transfer Desk", {"request": rid})["ok"]
    for hand, word in (("Long-Term Holder", "agree"), ("Custodian", "confirm")):
        assert said(market.deed(hand, word, "Transfer Desk", {"request": rid})) == "already_answered"
    market.run(GATE)
    after = market.books["accounts"]
    assert [after[name]["sats"] for name in ("fund", "holder")] == [before[name]["sats"] for name in ("fund", "holder")]
    assert after["holder"]["promised"] == 0
    assert problems(market) == []


def test_custody_pledges_and_settings(floor: Market) -> None:
    trader = "Active Trader"
    assert floor.deed(trader, "move_custody", "Dealing Desk", {"btc": 40})["ok"]
    assert floor.deed(trader, "pledge", "Dealing Desk", {"btc": 70, "to": "maker"})["ok"]
    pledge = next(iter(floor.books["pledges"]))
    assert said(floor.deed(trader, "sell", "Dealing Desk", {"usd": 3_000_000})) == "not_enough_coins"
    assert said(floor.deed(trader, "release", "Dealing Desk", {"pledge": pledge})) == "no_such_pledge"
    assert floor.deed("Market Maker", "release", "Dealing Desk", {"pledge": pledge})["ok"]
    assert floor.deed(trader, "sell", "Dealing Desk", {"usd": 3_000_000})["ok"]
    assert floor.deed("Market Maker", "set_depth", "Dealing Desk", {"usd_m": 300})["ok"]
    assert floor.deed("Miner", "set_sales", "Mine floor line", {"pct": 80})["ok"]
    floor.run(1)
    settled = floor.events("day_settled")[0]["payload"]
    assert settled["change"] == {"reference_depth_usd_m": 300.0, "miner_sell_pct": 80.0}
    assert settled["inputs"]["deposit_btc"] == 40
    assert floor.books["accounts"]["trader"]["pledged"] == 0
    assert problems(floor) == []


def test_buyer_and_seller_of_one_kind_meet_first(floor: Market) -> None:
    """Only what is left after matching goes to the Lab. The four amounts say what happened to each order."""
    assert floor.deed("Active Trader", "buy", "Dealing Desk", {"usd": 1_000_000})["ok"]
    assert floor.deed("Active Trader", "sell", "Dealing Desk", {"usd": 400_000})["ok"]
    floor.run(1)
    settled = floor.events("day_settled")[0]["payload"]
    fills = {fill["kind"]: fill for fill in settled["fills"].values()}
    assert (fills["buy"]["matched"], fills["buy"]["executed"]) == (40_000_000, 60_000_000)
    assert (fills["sell"]["matched"], fills["sell"]["executed"]) == (40_000_000, 0)
    assert settled["inputs"]["active_usd_m"] == 0.6
    assert problems(floor) == []


def test_a_dead_line_carries_nothing(floor: Market) -> None:
    floor.gm.patch(floor.ids["Fund floor line"], {"working": False})
    assert said(floor.deed("Fund", "buy", "Fund floor line", {"usd": 100})) == "line_down"


def test_money_from_a_sale_comes_the_next_morning(floor: Market) -> None:
    assert floor.deed("Active Trader", "sell", "Dealing Desk", {"usd": 1_000_000})["ok"]
    floor.run(1)
    now = floor.books["accounts"]["trader"]
    assert now["available"] == 5_000_000 * 100
    assert now["transit"]["2"] > 0
    floor.run_to(DAY + OPEN + 60)
    assert floor.books["accounts"]["trader"]["available"] > 5_900_000 * 100
