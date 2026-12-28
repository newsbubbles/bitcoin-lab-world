"""What a blind test can be about: an opening book and a background flow, times one of four branches.

The Lab's own noise is off, because two rounded closes would identify its seed. The random part of a day is a flow of
the active owners instead, drawn from a stream that is either public (a published bank) or keyed (a sealed draw).
"""

import hmac
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from functools import cache
from hashlib import sha256
from types import MappingProxyType
from typing import Any

from bitcoin_lab.domain.parameters import DEFAULTS
from bitcoin_lab.domain.state import DayInputs, Snapshot
from bitcoin_lab.engine.scenario import initialize
from bitcoin_lab.engine.step import step

from lab_world.branches import GATE, SIZE_USD, Changes, branch, merged

BRANCHES = ("A", "C", "C2", "D")
SIZE_M = SIZE_USD / 1e6
ON_GATE_DAY: Mapping[str, Mapping[str, float]] = MappingProxyType(
    {
        "A": {},
        "C": {"etf_usd_m": SIZE_M},
        "C2": {"etf_usd_m": SIZE_M, "sticky_usd_m": -SIZE_M},
        "D": {"otc_usd_m": SIZE_M},
    }
)
"""What each branch adds to the totals of the gate day."""
MEANS: Mapping[str, str] = MappingProxyType(
    {
        "A": "nothing happens on the event day",
        "C": "a fund buys coins on the market with new cash",
        "C2": "a fund buys coins on the market, and a long-term holder sells the same amount there on the same day",
        "D": "a long-term holder gives a fund the same amount in coins, with no purchase and no payment",
    }
)
"""The branches in plain words, for the briefing."""
ISSUANCE_BTC = 450.0
RANGES: Mapping[str, tuple[int, int]] = MappingProxyType(
    {
        "price0": (35_000, 65_000),
        "rc0": (30_000, 70_000),
        "depth": (350, 850),
        "background_usd_m": (-20, 20),
    }
)
"""Declared ranges. They are choices of the experiment, not estimates of the real market."""
KNOWN = {"price0": 45_000, "rc0": 49_500, "depth": 550}
"""The opening book of tier 0, which the researcher knows."""

Stream = Callable[[str], float]
"""A purpose to a number from 0 up to 1. The same purpose always gives the same number."""


def public_stream(name: str) -> Stream:
    """Numbers that anyone can work out again from a published name."""
    return lambda purpose: _unit(sha256(f"lab-world/blind/1|public|{name}|{purpose}".encode()).digest())


def keyed_stream(key: bytes) -> Stream:
    """Numbers that only the holder of the key can work out."""
    return lambda purpose: _unit(hmac.new(key, f"lab-world/blind/1|secret|{purpose}".encode(), sha256).digest())


def _unit(raw: bytes) -> float:
    return float((int.from_bytes(raw[:8], "big") >> 11) / 2**53)


def canonical(value: Any) -> str:
    """One written form for one value."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return sha256(canonical(value).encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class Draw:
    """The hidden part of a case that is not the branch."""

    price0: int
    rc0: int
    depth: int
    background_usd_m: tuple[float, ...]
    """One number per day, from day 1."""
    still: bool = False
    """The exact-equivalence case: one flat price that is also every cost basis, and no other flow of any kind."""

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "background_usd_m": list(self.background_usd_m)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Draw":
        return cls(**{**data, "background_usd_m": tuple(data["background_usd_m"])})


def still(days: int) -> Draw:
    """C2 and D leave the same state behind here, in every value of the Lab."""
    return Draw(45_000, 45_000, KNOWN["depth"], (0.0,) * days, still=True)


def drawn(stream: Stream, name: str, tier: int, days: int) -> Draw:
    """One draw from the declared ranges."""

    def pick(what: str, low: int, high: int, steps_per_unit: int = 1) -> float:
        count = (high - low) * steps_per_unit + 1
        return low + int(stream(f"{name}|{what}") * count) / steps_per_unit

    book = {k: int(pick(k, *RANGES[k])) if tier == 1 else known for k, known in KNOWN.items()}
    low, high = RANGES["background_usd_m"]
    flow = tuple(pick(f"background day {day}", low, high, 10) for day in range(1, days + 1))
    return Draw(book["price0"], book["rc0"], book["depth"], flow)


def bank(name: str, tier: int, size: int, days: int) -> tuple[Draw, ...]:
    """The published list of draws. The exact-equivalence case is always the first."""
    stream = public_stream(name)
    return (still(days), *(drawn(stream, f"draw {i}", tier, days) for i in range(1, size)))


def opening(draw: Draw) -> Snapshot:
    """The Lab's state before the first day of a case."""
    quiet = {"miner": 0.0, "feedback": 0.0, "hedge": 0.0} if draw.still else {}
    book = {"price0": draw.price0, "rc0": draw.rc0, "depth": draw.depth}
    return initialize({**DEFAULTS, **book, "noise": 0.0, "leak": 0.0, **quiet})


def alone(draw: Draw, case: str) -> tuple[Snapshot, ...]:
    """The close of every day, from the Lab without a world around it. Fast enough for a whole bank."""
    now, out = opening(draw), []
    for day, flow in enumerate(draw.background_usd_m, start=1):
        extra = ON_GATE_DAY[case] if day == GATE else {}
        now = step(now, DayInputs(day, issuance_btc=ISSUANCE_BTC, active_usd_m=flow, **extra)).snapshot
        out.append(now)
    return tuple(out)


def states(closes: Sequence[Snapshot]) -> list[dict[str, Any]]:
    """The state at each close, as the Lab writes it."""
    return [close.to_dict()["state"] for close in closes]


def in_the_world(draw: Draw, case: str) -> dict[str, dict[str, Any]]:
    """The same case as changes to a fresh paper market.

    The custodian and the holder would agree in every branch, so that their standing orders say nothing about it."""
    flow = {str(day): usd_m for day, usd_m in enumerate(draw.background_usd_m, start=1)}
    same: Changes = {
        "Books": {"snapshot": opening(draw).to_dict(), "background": flow, "issuance_btc": ISSUANCE_BTC},
        "Custodian": {"config": {"confirms": True}},
        "Long-Term Holder": {"config": {"agrees": True}},
    }
    return merged(branch(case), same)


def effect_pct(closes: Sequence[Snapshot], quiet: Sequence[Snapshot]) -> float:
    """How far the gate day's close is from the same draw without the event, in percent."""
    return round(100 * (closes[GATE - 1].state.price_usd / quiet[GATE - 1].state.price_usd - 1), 4)


@cache
def solved(draw: Draw) -> Mapping[str, tuple[Snapshot, ...]]:
    """Every branch of one draw."""
    return {case: alone(draw, case) for case in BRANCHES}
