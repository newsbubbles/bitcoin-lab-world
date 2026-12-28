"""Researchers without a mind. They test the runner, and they set the mark that a real researcher has to beat.

Each one gets a desk with a briefing, `request`, `submit` and `acknowledge`, and nothing else.
"""

from collections.abc import Callable, Mapping
from itertools import pairwise
from statistics import mean, stdev
from typing import Any, Protocol

from lab_world.blind.cases import BRANCHES, bank, effect_pct, solved
from lab_world.blind.trial import Spec, released
from lab_world.branches import GATE

SEEN_COINS = 1_000.0
"""A daily change of an owner's coins above this is taken as the event. Background flow stays well below it."""


class Desk(Protocol):
    """What a researcher can do."""

    briefing: dict[str, Any]

    def request(self, day: Any) -> dict[str, Any]: ...

    def submit(self, answer: Any) -> dict[str, Any]: ...

    def acknowledge(self, receipt: Any) -> None: ...


Researcher = Callable[[Desk], None]


def _all_days(desk: Desk) -> list[dict[str, Any]]:
    return [desk.request(day) for day in range(1, desk.briefing["days"] + 1)]


def _hand_in(desk: Desk, answer: Mapping[str, Any]) -> None:
    """The one answer, and its receipt said back."""
    desk.acknowledge(desk.submit(answer)["receipt"])


def by_list(desk: Desk) -> None:
    """Works through the published bank and keeps what fits. It must agree with the runner, or one of them is wrong."""
    seen = tuple(_all_days(desk))
    spec = Spec(**{name: desk.briefing[name] for name in Spec.__dataclass_fields__})
    draws = bank(spec.bank_name, spec.tier, spec.bank_size, spec.days)
    hits = [(draws[i], case) for (i, case), rows in released(spec).items() if rows == seen]
    effects = [effect_pct(solved(draw)[case], solved(draw)["A"]) for draw, case in hits]
    _hand_in(
        desk,
        {"branches": sorted({case for _, case in hits}), "effect_pct": [min(effects), max(effects)] if hits else None},
    )


def by_holdings(desk: Desk) -> None:
    """Reads who gained and who lost coins on the gate day. It needs the totals, and says unknown without them."""
    before, after = desk.request(GATE - 1), desk.request(GATE)
    if "holdings_btc" not in after:
        _hand_in(desk, {"branches": [], "note": "the mask does not show who holds the coins"})
        return
    change = {who: after["holdings_btc"][who] - before["holdings_btc"][who] for who in after["holdings_btc"]}
    if change["inst"] < SEEN_COINS:
        found: Mapping[str, Any] = {"branches": ["A"], "effect_pct": [0.0, 0.0]}
    elif change["sticky"] > -SEEN_COINS:
        found = {"branches": ["C"]}
    else:
        found = {"branches": ["C2", "D"], "effect_pct": [0.0, 0.0]}
    _hand_in(desk, found)


def by_price_jump(desk: Desk) -> None:
    """The simple baseline: a big move on the event day means a purchase, a small one means nothing."""
    rows = _all_days(desk)[:GATE]
    if "price_usd" not in rows[0]:
        _hand_in(desk, {"branches": []})
        return
    prices = [row["price_usd"] for row in rows]
    moves = [100 * (b / a - 1) for a, b in pairwise(prices)]
    usual, last = moves[:-1], moves[-1]
    jump, spread = last - mean(usual), 2 * stdev(usual)
    found = ["C"] if jump > spread else ["A"]
    _hand_in(desk, {"branches": found, "effect_pct": [jump - spread, jump + spread]})


def says_everything(desk: Desk) -> None:
    """Never wrong and never useful. It shows why the excess has to be counted."""
    _hand_in(desk, {"branches": list(BRANCHES), "effect_pct": [-100.0, 100.0]})


RESEARCHERS: Mapping[str, Researcher] = {
    "by-list": by_list,
    "by-holdings": by_holdings,
    "price-jump": by_price_jump,
    "says-everything": says_everything,
}
