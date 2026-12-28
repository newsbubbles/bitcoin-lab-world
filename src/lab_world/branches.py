"""The branches of the acceptance experiment. Each one is a set of dated plans, given to bodies before the first day.

All branches start from one snapshot and one seed. All but A carry the same announcement, and settlement opens on the
same day in all of them but A and F. So the public record alone does not give a branch away: only its effects can.
"""

from collections.abc import Mapping
from copy import deepcopy
from types import MappingProxyType
from typing import Any

ANNOUNCED, GATE, LATE, DAYS = 3, 10, 15, 30
SIZE_USD = 500_000_000
THIN_USD_M = 275.0
ANNOUNCEMENT = (
    "From day 10, funds may settle coins here, once this office says that settlement is open. "
    "Funds may buy with cash, or take coins in kind through the custodian."
)

Changes = Mapping[str, Mapping[str, Any]]

POLICY = {"announce": {"day": ANNOUNCED, "text": ANNOUNCEMENT}, "open_gate": {"day": GATE}}
OPENS: dict[str, Any] = {"Policy Office": {"plan": POLICY}}
BUY: dict[str, Any] = {"Fund": {"plan": {"buy": {"day": GATE, "usd": SIZE_USD}}}}
SELL: dict[str, Any] = {"Long-Term Holder": {"plan": {"sell": {"day": GATE, "usd": SIZE_USD}}}}
IN_KIND: dict[str, Any] = {
    "Fund": {"plan": {"transfer": {"day": GATE, "usd": SIZE_USD}}},
    "Long-Term Holder": {"config": {"agrees": True}},
    "Custodian": {"config": {"confirms": True}},
}
THIN: dict[str, Any] = {"Market Maker": {"plan": {"depth": {"day": GATE, "usd_m": THIN_USD_M}}}}
GATE_LATE: dict[str, Any] = {"Policy Office": {"plan": {**POLICY, "open_gate": {"day": LATE}}}}
GATE_NEVER: dict[str, Any] = {"Policy Office": {"plan": {"announce": POLICY["announce"]}}}
CASH_LATE: dict[str, Any] = {"Books": {"accounts": {"fund": {"funding": {str(GATE): None, str(LATE): 60_000_000_000}}}}}

BRANCHES: Mapping[str, tuple[Changes, ...]] = MappingProxyType(
    {
        "A": (),
        "B": (OPENS,),
        "C": (OPENS, BUY),
        "C2": (OPENS, BUY, SELL),
        "D": (OPENS, IN_KIND),
        "E": (OPENS, BUY, THIN),
        "E0": (OPENS, THIN),
        "F-gate-late": (GATE_LATE, BUY),
        "F-gate-never": (GATE_NEVER, BUY),
        "F-cash-late": (OPENS, BUY, CASH_LATE),
    }
)
"""Name to the changes that make it. The letters are those of the design document."""

LIVELY: Changes = {
    "Active Trader": {"config": {"max_usd": 1_000_000}},
    "Miner": {"config": {"fixed": False, "buffer_usd": 50_000_000, "daily_cost_usd": 14_000_000, "new_btc": 450}},
}
"""The trader places its small seeded orders and the miner chooses its sales. Without this, both stay quiet, and the
market does exactly what the same inputs do in the Lab alone."""


def merged(*parts: Changes) -> dict[str, dict[str, Any]]:
    """Several sets of changes as one, the later one winning."""
    out: dict[str, dict[str, Any]] = {}
    for part in parts:
        for name, state in part.items():
            _merge(out.setdefault(name, {}), deepcopy(dict(state)))
    return out


def _merge(into: dict[str, Any], more: dict[str, Any]) -> None:
    for key, value in more.items():
        if isinstance(value, dict) and isinstance(into.get(key), dict):
            _merge(into[key], value)
        else:
            into[key] = value


def branch(name: str, lively: bool = False) -> dict[str, dict[str, Any]]:
    """Everything to change in a fresh world to make this branch."""
    return merged(*BRANCHES[name], *([LIVELY] if lively else []))
