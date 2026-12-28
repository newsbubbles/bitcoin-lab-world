"""What a researcher is given. One fixed way to cut and round, for the truth and for every other case."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from lab_world.views import PLAN, Observation

PRICE_DIGITS, DEPTH_DIGITS, COIN_DIGITS = 2, 2, 4
CENT = 0.01

Release = tuple[dict[str, Any], ...]
"""One entry for each day, from day 1."""


@dataclass(frozen=True, slots=True)
class Mask:
    """Either cuts of the daily close, or everything that one body perceived."""

    says: str
    totals: bool = False
    cap_step_usd: float | None = None
    body: str | None = None


MASKS: Mapping[str, Mask] = {
    "price": Mask("the closing price"),
    "totals": Mask("price, depth and the coins of each kind of owner", totals=True),
    "cap-1B": Mask("the totals, and the realized cap to $1B", totals=True, cap_step_usd=1e9),
    "cap-100M": Mask("the totals, and the realized cap to $100M", totals=True, cap_step_usd=1e8),
    "cap-10M": Mask("the totals, and the realized cap to $10M", totals=True, cap_step_usd=1e7),
    "cap-1M": Mask("the totals, and the realized cap to $1M", totals=True, cap_step_usd=1e6),
    "cap-exact": Mask("the totals, and the realized cap to the cent. A control", totals=True, cap_step_usd=CENT),
    "visitor": Mask("what a visitor in the square perceived", body="Visitor"),
    "custodian": Mask("what the custodian perceived", body="Custodian"),
}


def of_closes(mask: Mask, closes: Sequence[Mapping[str, Any]]) -> Release:
    """The release from the state at each close, as the Lab writes it. Equal states give equal bytes."""
    return tuple(_close(mask, state) for state in closes)


def _close(mask: Mask, state: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"day": state["day"], "price_usd": round(state["price_usd"], PRICE_DIGITS)}
    if mask.totals:
        out["depth_usd_m"] = round(state["depth_usd_m"], DEPTH_DIGITS)
        out["holdings_btc"] = {who: round(btc, COIN_DIGITS) for who, btc in sorted(state["holdings_btc"].items())}
    if mask.cap_step_usd is not None:
        steps = round(state["realized_cap_usd"] / mask.cap_step_usd)
        out["realized_cap_usd"] = steps / 100 if mask.cap_step_usd == CENT else int(steps * mask.cap_step_usd)
    return out


def of_history(rows: Sequence[Observation], days: int) -> Release:
    """The release from what one body perceived. Its standing plan is the same in every case and is left out."""
    return tuple(
        {
            "day": day,
            "observations": [
                {"t": row.t, "provenance": row.provenance, "what": row.what}
                for row in rows
                if row.day == day and row.provenance != PLAN
            ],
        }
        for day in range(1, days + 1)
    )
