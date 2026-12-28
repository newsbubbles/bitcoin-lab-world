"""A clearing house that fails: late, silent, wrong day, damaged, repeated. It settles once and right, or not at all."""

import copy
import json
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from bitcoin_lab.receipts import digest
from embody.world import Rejected
from hypothesis import given
from hypothesis import strategies as st

from lab_world.audit import money, problems
from lab_world.branches import branch
from lab_world.oracle import BadQuestion, clear_day
from lab_world.session import Market, MarketStuck, replay

Place = tuple[str | int, ...]
ORDERS = {"Active Trader": {"plan": {}, "config": {"max_usd": 1_000_000}}}


def first(broken: Callable[[dict[str, Any]], dict[str, Any]], times: int = 1) -> Callable[..., dict[str, Any]]:
    """An oracle that is broken for its first answers, and works after that."""
    left = [times]

    def answer(question: Mapping[str, Any]) -> dict[str, Any]:
        good = clear_day(question)
        if left[0] == 0:
            return good
        left[0] -= 1
        return broken(copy.deepcopy(good))

    return answer


def leaves(value: Any, at: Place = ()) -> Iterator[Place]:
    """The way to every single value in a JSON answer."""
    rows = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else None
    if rows is None:
        yield at
        return
    for key, item in rows:
        yield from leaves(item, (*at, key))


def put(value: Any, at: Place, new: Any) -> None:
    for key in at[:-1]:
        value = value[key]
    if new is GONE:
        del value[at[-1]]
    else:
        value[at[-1]] = new


def get(value: Any, at: Place) -> Any:
    for key in at:
        value = value[key]
    return value


GONE = object()
GOOD = clear_day(
    {
        "request": "day-1",
        "day": 1,
        "snapshot": json.loads(
            (Path(__file__).parents[1] / "worlds/paper-market/opening.json").read_text(encoding="utf-8")
        ),
        "settings": {},
        "inputs": {
            **dict.fromkeys(
                [
                    "etf_usd_m",
                    "treasury_usd_m",
                    "otc_usd_m",
                    "active_usd_m",
                    "sticky_usd_m",
                    "expectation_usd_m",
                    "long_usd_m",
                    "short_usd_m",
                    "deposit_btc",
                    "rotation_btc",
                ],
                0.0,
            ),
            "day": 1,
            "issuance_btc": 450.0,
        },
    }
)
LEAVES = list(leaves(GOOD))


def damaged(old: Any) -> st.SearchStrategy[Any]:
    """Another value for the same place: a little off, of another kind, or missing."""
    odd: list[Any] = [None, True, "", "x", -1, 0, 1e308, float("nan"), float("inf"), [], {}, GONE]
    if isinstance(old, int | float) and not isinstance(old, bool):
        odd += [old + 1, old * 1.0000001 + 1e-9, -old - 1]
    return st.sampled_from([new for new in odd if not (type(new) is type(old) and new == old) and new != old])


def unsettled(market: Market, before: dict[str, Any]) -> None:
    """The day is still open, and no coin and no cent has moved."""
    now = market.books
    same = {key: value for key, value in now.items() if key not in {"phase", "question"}}
    assert same == {key: before[key] for key in same}
    assert money(now) == money(before)


@given(data=st.data())
def test_one_damaged_value_never_settles(data: st.DataObject, tmp_path_factory: pytest.TempPathFactory) -> None:
    """Any single value of the answer, changed or missing. The question is asked again, and the good answer settles."""
    at = data.draw(st.sampled_from(LEAVES))
    new = data.draw(damaged(get(GOOD, at)))

    def broken(answer: dict[str, Any]) -> dict[str, Any]:
        put(answer, at, new)
        return answer

    market = Market(tmp_path_factory.mktemp("fault"), answer=first(broken)).configure(ORDERS)
    market.run_to(16 * 3600 - 1)
    before = market.books
    while not market.events("day_failed", "day_settled"):
        market.beat()
    assert market.settled == 0, f"settled with {at} = {new!r}"
    unsettled(market, before)
    market.run(1)
    assert market.closes[0]["snapshot"] == GOOD["snapshot"]
    assert [row for row in problems(market) if "another answer" not in row] == []


REMADE = {"after_sha256", "input_sha256", "receipt_id"}


def sealed_again(answer: dict[str, Any]) -> dict[str, Any]:
    """The same answer with every digest made to fit it, as a wrong Lab would send it."""
    receipt = answer["receipt"]
    receipt["after_sha256"] = digest(answer["snapshot"])
    receipt["input_sha256"] = digest(receipt["ledger"]["inputs"])
    receipt["receipt_id"] = digest({key: value for key, value in receipt.items() if key != "receipt_id"})
    return answer


@given(data=st.data())
def test_a_wrong_lab_is_stopped_or_shows_in_the_audit(data: st.DataObject, tmp_path_factory: Any) -> None:
    """One wrong value under fitting digests. The world refuses what does not add up. What does add up settles, and then
    the audit, which asks the Lab again, says so. The books keep every cent and never settle by half."""
    at = data.draw(st.sampled_from([at for at in LEAVES if at[0] in {"snapshot", "receipt"} and at[1] not in REMADE]))
    new = data.draw(damaged(get(GOOD, at)))

    def broken(answer: dict[str, Any]) -> dict[str, Any]:
        put(answer, at, new)
        try:
            return sealed_again(answer)
        except (KeyError, ValueError, OverflowError, TypeError):
            return answer

    market = Market(tmp_path_factory.mktemp("fault"), answer=first(broken)).configure(ORDERS)
    market.run_to(16 * 3600 - 1)
    before = market.books
    while not market.events("day_failed", "day_settled"):
        market.beat()
    if market.settled:
        assert any("another answer" in row for row in problems(market)), f"{at} = {new!r} is nowhere to be seen"
        assert money(market.books) == money(before)
    else:
        unsettled(market, before)
        assert market.run(1).closes[0]["snapshot"] == GOOD["snapshot"]


@pytest.mark.parametrize(
    "broken",
    [
        lambda good: {**good, "day": 2},
        lambda good: {**good, "request": "day-2"},
        lambda good: {**good, "snapshot": {**good["snapshot"], "rng_word": 1}},
        lambda good: {**good, "receipt": {}},
        lambda good: {},
        lambda good: {"snapshot": [], "receipt": [], "request": good["request"], "day": good["day"]},
    ],
)
def test_a_wrong_answer_is_asked_again(broken: Any, tmp_path: Path) -> None:
    market = Market(tmp_path, answer=first(broken, times=3)).configure(branch("D"))
    good = Market(tmp_path / "good").configure(branch("D")).run(2)
    market.run(2)
    assert len(market.events("day_failed")) == 3
    assert [close["snapshot"] for close in market.closes] == [close["snapshot"] for close in good.closes]
    assert [close["accounts"] for close in market.closes] == [close["accounts"] for close in good.closes]
    assert replay(market.record(), tmp_path / "again").closes == market.closes


def test_yesterdays_answer_does_not_settle_today(tmp_path: Path) -> None:
    kept: list[dict[str, Any]] = []

    def stale(question: Mapping[str, Any]) -> dict[str, Any]:
        kept.append(clear_day(question))
        return kept[0] if len(kept) == 2 else kept[-1]

    market = Market(tmp_path, answer=stale).run(2)
    assert [row["payload"]["day"] for row in market.events("day_failed")] == [2]
    assert problems(market)[1:] == []


def test_a_clearing_house_that_says_no_leaves_the_day_open(tmp_path: Path) -> None:
    def no(question: Mapping[str, Any]) -> dict[str, Any]:
        raise BadQuestion("closed for repairs")

    market = Market(tmp_path, answer=no)
    before = market.run_to(16 * 3600 - 1).books
    with pytest.raises(MarketStuck, match="closed for repairs"):
        market.run(1)
    assert market.books["phase"] == "stuck"
    unsettled(market, before)
    assert market.deed("Active Trader", "buy", "Dealing Desk", {"usd": 100})["code"] == "desk_closed"

    market.answer = clear_day
    market.gm.schedule(0, "stage", entity=market.ids["Clearing House"], payload={"stage": "restart"})
    market.run(3)
    assert problems(market) == []
    good = Market(tmp_path / "good").run(3)
    assert [close["snapshot"] for close in market.closes] == [close["snapshot"] for close in good.closes]


def test_a_silent_clearing_house_lapses_and_a_late_answer_does_nothing(tmp_path: Path) -> None:
    market = Market(tmp_path)
    market.run_to(16 * 3600 - 1)
    before, start = market.books, market.engine.wall()
    market.gm.clock(step=2)
    call = market.oracle.wait(timeout=0)["calls"][0]
    market.engine.wall = lambda: start + 200
    market.oracle.wait(timeout=0)
    late = clear_day(call["args"])
    with pytest.raises(Rejected):
        market.oracle.answer(call["request"], "settled", data=late)
    unsettled(market, before)
    market.run(2)
    assert [row["payload"]["why"] for row in market.events("day_failed")] == ["no answer came in time"]
    assert problems(market) == []


def test_an_answer_counts_once(tmp_path: Path) -> None:
    market = Market(tmp_path).run(1)
    after = market.books
    row = market.answers[0]
    with pytest.raises(Rejected):
        market.oracle.answer(1, "settled", data=row["data"])
    assert market.books == after
    assert len(market.run(2).events("day_settled")) == 2
