"""Random deeds by random bodies at random moments. The books stay right, whatever they try, and the run replays."""

import json
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from conftest import DEPTH
from lab_world.audit import SAT, money, problems
from lab_world.branches import BRANCHES, branch
from lab_world.session import Market, replay

HOUR = 3600
BODIES = ["Policy Office", "Fund", "Long-Term Holder", "Custodian", "Active Trader", "Miner", "Market Maker", "Visitor"]
DESKS = ["Dealing Desk", "Transfer Desk", "Notice Board", "Fund floor line", "Fund custody line", "Custody floor line"]
DESKS += ["Mine floor line", "Trading Floor wire", "Active Trader", "Books", "Clearing House"]
PLACES = ["Public Square", "Trading Floor", "Custodian's Office", "Fund's Office", "Mine", "Back Room"]


def mostly(usual: st.SearchStrategy[Any], other: st.SearchStrategy[Any], times: int) -> st.SearchStrategy[Any]:
    """The usual one that many times out of the other's once. `one_of` cannot do this: it drops repeated choices."""
    return st.sampled_from([*times * [True], False]).flatmap(lambda common: usual if common else other)


ODD: st.SearchStrategy[Any] = st.sampled_from(
    [None, True, False, "", "5", "lots", 0, -1, 1e-12, 0.004, 1e13, 1e308, float("nan"), float("inf"), [], {}, [5]]
)
# Most values are ones that someone could mean.
usd = mostly(st.one_of(st.integers(1, 6_000_000), st.floats(0.01, 6e6), st.integers(1, 1_000_000_000)), ODD, 6)
btc = mostly(st.one_of(st.integers(-120, 120), st.floats(-120, 120), st.integers(1, 5_000)), ODD, 6)
account = st.sampled_from(["maker", "fund", "holder", "trader", "miner", "maker", "fund", "nobody", None, 5])
NEWEST = "the newest paper"
"""Stands for the name of the newest request or pledge in the books. A guessed name rarely fits one."""
paper = st.sampled_from([*20 * [NEWEST], *2 * ["fund-1", "fund-2", "trader-1", "holder-1"], "maker-1", "", None])
words = mostly(
    st.sampled_from(["settlement is open", "ok"]), st.one_of(st.text(max_size=20), st.just("x" * 401), ODD), 2
)

VERBS: dict[str, dict[str, st.SearchStrategy[Any]]] = {
    "buy": {"usd": usd},
    "sell": {"usd": usd},
    "move_custody": {"btc": btc},
    "pledge": {"btc": btc, "to": account},
    "release": {"pledge": paper},
    "set_sales": {"pct": mostly(st.floats(0, 100), ODD, 4)},
    "set_depth": {"usd_m": mostly(st.floats(90, 2010), ODD, 4)},
    "transfer_in_kind": {"usd": usd},
    "agree": {"request": paper},
    "decline": {"request": paper},
    "confirm": {"request": paper},
    "refuse": {"request": paper},
    "announce": {"text": words},
    "open_gate": {},
    "close_gate": {},
    "tell": {"claim": words},
    "read": {},
}
TRADE = ["buy", "sell", "move_custody", "pledge", "release"]
CAN: dict[str, list[tuple[str, str]]] = {
    "Policy Office": [("Notice Board", v) for v in ("announce", "open_gate", "open_gate", "close_gate", "read")],
    "Fund": [("Fund floor line", v) for v in [*TRADE, "read"]] + 4 * [("Fund custody line", "transfer_in_kind")],
    "Long-Term Holder": [("Custody floor line", v) for v in TRADE]
    + 4 * [("Transfer Desk", "agree")]
    + [("Transfer Desk", v) for v in ("decline", "read")],
    "Custodian": 6 * [("Transfer Desk", "confirm")] + [("Transfer Desk", "refuse"), ("Custody floor line", "buy")],
    "Active Trader": [("Dealing Desk", v) for v in [*TRADE, "sell", "set_depth", "transfer_in_kind"]],
    "Miner": [("Mine floor line", v) for v in ("set_sales", "set_sales", "sell", "read")],
    "Market Maker": [("Dealing Desk", v) for v in ("set_depth", "release", "buy")] + [("Active Trader", "tell")],
    "Visitor": [("Notice Board", v) for v in ("read", "open_gate", "announce")],
}
"""What a body can reach from where it stands at first. Most deeds come from here, or few would be accepted."""


@st.composite
def deed(draw: st.DrawFn) -> dict[str, Any]:
    body = draw(st.sampled_from(BODIES))
    wait = draw(st.sampled_from([60, 0, 600, HOUR, 9 * HOUR]))
    wild = draw(st.integers(0, 9))
    if wild == 9:
        return {"wait": wait, "body": body, "verb": "go", "target": draw(st.sampled_from(PLACES)), "params": {}}
    if wild == 8:
        target, verb = draw(st.sampled_from(DESKS)), draw(st.sampled_from(list(VERBS)))
    else:
        target, verb = draw(st.sampled_from(CAN[body]))
    params = {key: draw(value) for key, value in VERBS[verb].items()}
    if draw(st.integers(0, 15)) == 15:
        params["extra"] = draw(ODD)
    if params and draw(st.integers(0, 15)) == 15:
        params.pop(next(iter(params)))
    return {"wait": wait, "body": body, "verb": verb, "target": target, "params": params}


@st.composite
def transfer(draw: st.DrawFn) -> list[dict[str, Any]]:
    """A request, and the two hands on it in either order, before the holder's own rule answers ten minutes later."""
    hands = [
        ("Long-Term Holder", draw(st.sampled_from(["agree", "agree", "decline"]))),
        ("Custodian", draw(st.sampled_from(["confirm", "confirm", "refuse"]))),
    ]
    if draw(st.booleans()):
        hands = [*hands[::-1], hands[1]]
    steps = [("Fund", "transfer_in_kind", "Fund custody line", {"usd": draw(st.integers(1, 3_000_000_000))})]
    steps += [(body, verb, "Transfer Desk", {"request": NEWEST}) for body, verb in hands]
    return [
        {"wait": wait, "body": body, "verb": verb, "target": target, "params": params}
        for wait, (body, verb, target, params) in zip([0, 660, 60, 60], steps, strict=False)
    ]


SCENES = st.lists(mostly(deed().map(lambda one: [one]), transfer(), 12), min_size=15, max_size=40)


def plain(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


def sound(books: dict[str, Any], start: int) -> None:
    """What must hold at every moment, also in the middle of a day."""
    assert money(books) == start
    for name, a in books["accounts"].items():
        for key in ("sats", "on_exchange", "pledged", "promised", "available", "reserved", "credited", "unpaid"):
            assert a[key] >= 0, (name, key)
            assert isinstance(a[key], int), (name, key)
        assert a["pledged"] + a["promised"] <= a["sats"], name
        assert a["on_exchange"] <= a["sats"], name
        held = sum(o["reserved"] for o in books["orders"].values() if o["account"] == name and "reserved" in o)
        assert a["reserved"] == held, name
        assert a["pledged"] == sum(p["sats"] for p in books["pledges"].values() if p["by"] == name), name


REACHES = {
    *("ok buy", "ok sell", "ok pledge", "ok release", "ok set_sales", "ok open_gate", "ok announce", "ok read"),
    *("ok transfer_in_kind", "ok agree", "ok confirm", "moved in kind", "no not_here", "no desk_closed"),
    *("no gate_closed", "no no_such_request", "no already_answered", "no bad_amount"),
}
"""What the random deeds must get to, all together. A fuzz that is refused at the door looks fine and tests nothing.
Only what comes up often stands here: each in a quarter of the runs or more. The rarer outcomes have plain tests in
`test_orders.py`."""
MORE_ROUNDS = 3
"""One round of twenty runs can miss one of them by chance. One that also three more rounds miss is out of reach."""


def outcomes(market: Market) -> Iterator[str]:
    for row in market.events("order_refused"):
        yield f"no {row['payload']['code']}"
    for row in market.events("day_settled"):
        settled = row["payload"]
        yield from (f"changed {name}" for name in settled["change"])
        yield from ["moved in kind"] * len(settled["in_kind"])
        for fill in settled["fills"].values():
            yield f"filled {fill['kind']}"
            if fill["matched"]:
                yield "matched"


RUNS = st.fixed_dictionaries(
    {
        "name": st.sampled_from(sorted(BRANCHES)),
        "rich": st.sampled_from([True, True, False]),
        "deeds": SCENES.map(lambda scenes: [one for scene in scenes for one in scene]),
    }
)


def filled_in(params: dict[str, Any], books: dict[str, Any]) -> dict[str, Any]:
    newest = {"request": list(books["requests"]), "pledge": list(books["pledges"])}
    return {key: (newest[key] or ["none"])[-1] if value == NEWEST else value for key, value in params.items()}


def one_run(run: dict[str, Any], lively: bool, folder: Callable[[str], Path]) -> Counter[str]:
    changes = branch(run["name"], lively=lively)
    if run["rich"]:
        # Money and an open gate from the first morning, so that large orders and transfers get through as well.
        changes.setdefault("Policy Office", {})["plan"] = {"open_gate": {"day": 1}}
        accounts = changes.setdefault("Books", {}).setdefault("accounts", {})
        accounts.setdefault("fund", {}).setdefault("funding", {})["1"] = 200_000_000_000
        accounts["trader"] = {"sats": 5_000 * SAT, "available": 50_000_000_000}
    market, seen = Market(folder("fuzz")).configure(changes), Counter[str]()
    start = money(market.books)
    market.run_to(6 * HOUR + 60)
    for one in run["deeds"]:
        market.run_to(market.now + one["wait"])
        books = market.books
        before = plain(books)
        done = market.deed(one["body"], one["verb"], one["target"], filled_in(one["params"], books))
        seen[f"ok {one['verb']}" if done["ok"] else f"no {done['code']}"] += 1
        if done["ok"]:
            sound(market.books, start)
        else:
            assert done["reason"]
            assert plain(market.books) == before
    market.run(market.settled + 2)
    sound(market.books, start)
    assert problems(market) == []
    assert market.events("day_failed") == []
    assert replay(market.record(), folder("again")).closes == market.closes
    seen.update(outcomes(market))
    return seen


@pytest.mark.parametrize("lively", [False, True], ids=["quiet", "lively"])
def test_any_deeds(lively: bool, tmp_path_factory: pytest.TempPathFactory) -> None:
    """After every deed the books are sound. A refusal says why and changes nothing. The replay ends the same."""
    seen = Counter[str]()

    @settings(max_examples=20 * DEPTH)
    @given(run=RUNS)
    def runs(run: dict[str, Any]) -> None:
        seen.update(one_run(run, lively, tmp_path_factory.mktemp))

    runs()
    for more in range(MORE_ROUNDS):
        if set(seen) >= REACHES:
            break
        seed(more)(runs)()
    missed = sorted(REACHES - set(seen))
    assert not missed, f"the deeds never got to {missed}, only to {dict(seen)}"
