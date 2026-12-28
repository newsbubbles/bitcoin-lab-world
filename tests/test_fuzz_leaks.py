"""Two worlds that differ in one hidden thing. Whoever cannot know it must have got exactly the same in both.

These tests know nothing about how something could leak. They change what is hidden, and compare what arrived."""

import json
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from conftest import DEPTH
from lab_world.blind.mask import MASKS, of_closes
from lab_world.branches import branch
from lab_world.session import DAY, Market
from lab_world.views import history

HOUR = 3600
CUTOFF = 16 * HOUR
PLACE = {
    "Policy Office": "square",
    "Visitor": "square",
    "Active Trader": "floor",
    "Market Maker": "floor",
    "Long-Term Holder": "custody",
    "Custodian": "custody",
    "Fund": "fund",
    "Miner": "mine",
}
Folder = Callable[[str], Path]
small = st.integers(1, 400_000)
few = st.integers(1, 99)

DEEDS: dict[str, tuple[str, str, str, str, st.SearchStrategy[int]]] = {
    "trader buys": ("Active Trader", "buy", "Dealing Desk", "usd", small),
    "trader sells": ("Active Trader", "sell", "Dealing Desk", "usd", small),
    "trader moves": ("Active Trader", "move_custody", "Dealing Desk", "btc", few),
    "trader pledges": ("Active Trader", "pledge", "Dealing Desk", "btc", few),
    "holder sells": ("Long-Term Holder", "sell", "Custody floor line", "usd", small),
    "holder pledges": ("Long-Term Holder", "pledge", "Custody floor line", "btc", few),
    "miner sets": ("Miner", "set_sales", "Mine floor line", "pct", st.integers(0, 100)),
    "maker sets": ("Market Maker", "set_depth", "Dealing Desk", "usd_m", st.integers(100, 2000)),
    "fund asks": ("Fund", "transfer_in_kind", "Fund custody line", "usd", small),
}
"""Who does what, where, the name of the amount, and the amounts. Each has a test of its own: a draw would miss some."""
every_deed = pytest.mark.parametrize("name", list(DEEDS))


def params(verb: str, key: str, amount: Any) -> dict[str, Any]:
    return {key: amount, **({"to": "maker"} if verb == "pledge" else {})}


def got(market: Market, body: str, until: float) -> list[Any]:
    """All that reached a body, as its seat would be shown it."""
    return [row for row in history(market, body) if row.t < until]


def morning(folder: Path, wait: int = 0) -> Market:
    """An open gate, so that a request for a transfer reaches its parties, and a clock at some moment of the day."""
    changes = {"Books": {"gate": {"open": True, "day": 1}}}
    return Market(folder).configure(changes).run_to(6 * HOUR + 60 + wait)


@every_deed
@settings(max_examples=3 * DEPTH)
@given(data=st.data(), wait=st.integers(0, 9 * HOUR))
def test_a_deed_and_its_size_stay_with_its_parties(
    name: str, data: st.DataObject, wait: int, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Whoever stands in the room may see that something was done, and not how much. Elsewhere nobody sees even that."""
    body, verb, target, key, amounts = DEEDS[name]
    sizes = data.draw(st.lists(amounts, min_size=2, max_size=2, unique=True))
    small, large, without = (morning(tmp_path_factory.mktemp("world"), wait) for _ in range(3))
    for market, size in zip((small, large), sizes, strict=True):
        assert market.deed(body, verb, target, params(verb, key, size))["ok"]
    for market in (small, large, without):
        market.run_to(CUTOFF)
    parties = {body, "Long-Term Holder", "Custodian"} if verb == "transfer_in_kind" else {body}
    for who in set(PLACE) - parties:
        assert got(small, who, CUTOFF) == got(large, who, CUTOFF), who
        if PLACE[who] != PLACE[body]:
            assert got(small, who, CUTOFF) == got(without, who, CUTOFF), who


@every_deed
@settings(max_examples=2 * DEPTH)
@given(data=st.data())
def test_after_the_close_only_the_public_price_tells(
    name: str, data: st.DataObject, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """An order moves the price, and the price is news. Nothing else about the order may be."""
    body, verb, target, key, amounts = DEEDS[name]
    here, other = (morning(tmp_path_factory.mktemp("world")) for _ in range(2))
    assert here.deed(body, verb, target, params(verb, key, data.draw(amounts)))["ok"]
    for market in (here, other):
        market.run(2)
    for who in ("Visitor", "Policy Office"):
        mine, theirs = got(here, who, 2 * DAY), got(other, who, 2 * DAY)
        assert len(mine) == len(theirs)
        for a, b in zip(mine, theirs, strict=True):
            assert (a.t, a.provenance) == (b.t, b.provenance)
            if a != b:
                assert a.provenance == "public report", (who, a, b)
                notes = [json.loads(row.what)["note"] for row in (a, b)]
                assert [note["key"] for note in notes] == ["price", "price"]
                for note in notes:
                    note.pop("value")
                assert notes[0] == notes[1], "the news differs in more than the price"


def purse(name: str, **more: Any) -> dict[str, Any]:
    return {"Books": {"accounts": {name: more}}}


later, wealth = st.integers(4, 30), st.integers(1, 10**13)
SECRETS: dict[str, tuple[str, st.SearchStrategy[dict[str, Any]]]] = {
    "the holder's coins": ("Long-Term Holder", wealth.map(lambda sats: purse("holder", sats=sats))),
    "the trader's cash": ("Active Trader", wealth.map(lambda cents: purse("trader", available=cents))),
    "the miner's bill": ("Miner", st.integers(0, 10**10).map(lambda cents: purse("miner", daily_cost=cents))),
    "money to come": ("Fund", st.builds(lambda day, cents: purse("fund", funding={str(day): cents}), later, wealth)),
    "a policy to come": (
        "Policy Office",
        later.map(lambda day: {"Policy Office": {"plan": {"open_gate": {"day": day}}}}),
    ),
    "a purchase to come": ("Fund", later.map(lambda day: {"Fund": {"plan": {"buy": {"day": day, "usd": 1_000_000}}}})),
}
"""Whose secret it is, and the secret: wealth, a bill, money to come, or a plan for a later day."""


@pytest.mark.parametrize("name", list(SECRETS))
@settings(max_examples=2 * DEPTH)
@given(data=st.data())
def test_what_one_owns_or_plans_never_shows(
    name: str, data: st.DataObject, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Two whole days, closes and news included."""
    owner, secrets = SECRETS[name]
    here = Market(tmp_path_factory.mktemp("world")).configure(data.draw(secrets)).run(2)
    other = Market(tmp_path_factory.mktemp("world")).run(2)
    for who in set(PLACE) - {owner}:
        assert got(here, who, 3 * DAY) == got(other, who, 3 * DAY), who


def shaken(value: Any, by: float) -> Any:
    """Another value of the same shape."""
    if isinstance(value, dict):
        return {key: shaken(item, by) for key, item in value.items()}
    if isinstance(value, list):
        return [shaken(item, by) for item in value]
    if isinstance(value, bool) or value is None:
        return value
    return value + by if isinstance(value, int | float) else f"{value}-{by}"


@pytest.fixture(scope="module")
def states(tmp_path_factory: pytest.TempPathFactory) -> list[dict[str, Any]]:
    market = Market(tmp_path_factory.mktemp("states")).configure(branch("D")).run(3)
    return [deepcopy(close["snapshot"]["state"]) for close in market.closes]


@given(data=st.data(), by=st.floats(0.001, 1e6), name=st.sampled_from([n for n, m in MASKS.items() if m.body is None]))
def test_a_mask_drops_what_it_says_it_drops(
    data: st.DataObject, by: float, name: str, states: list[dict[str, Any]]
) -> None:
    """Shake any value that the release does not name. The bytes of the release stay the same."""
    mask = MASKS[name]
    shown = {"day", "price_usd"}
    shown |= {"depth_usd_m", "holdings_btc"} if mask.totals else set()
    shown |= {"realized_cap_usd"} if mask.cap_step_usd is not None else set()
    hidden = sorted(set(states[0]) - shown)
    keys = data.draw(st.lists(st.sampled_from(hidden), min_size=1, unique=True))
    other = [{**state, **{key: shaken(state[key], by) for key in keys}} for state in states]
    assert other != states
    assert json.dumps(of_closes(mask, other)) == json.dumps(of_closes(mask, states))
    price = [{**state, "price_usd": state["price_usd"] + 1} for state in states]
    assert of_closes(mask, price) != of_closes(mask, states), "the control: a shown value does show"
