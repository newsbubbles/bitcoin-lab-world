"""The world must do what the same inputs do in the Lab alone, on every day of every branch."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from bitcoin_lab.domain.parameters import DEFAULTS
from bitcoin_lab.domain.state import DayInputs, Snapshot
from bitcoin_lab.engine.scenario import initialize
from bitcoin_lab.engine.step import step

from conftest import Runs
from lab_world.audit import problems
from lab_world.branches import BRANCHES, DAYS, GATE, LATE
from lab_world.session import WORLD, replay

BUY = {"etf_usd_m": 500.0}
ON_ITS_OWN: dict[str, tuple[int, dict[str, float], bool]] = {
    "A": (0, {}, False),
    "B": (0, {}, False),
    "C": (GATE, BUY, False),
    "C2": (GATE, {**BUY, "sticky_usd_m": -500.0}, False),
    "D": (GATE, {"otc_usd_m": 500.0}, False),
    "E": (GATE, BUY, True),
    "E0": (0, {}, True),
    "F-gate-late": (LATE, BUY, False),
    "F-gate-never": (0, {}, False),
    "F-cash-late": (LATE, BUY, False),
}
"""The day of the market action, its input, and whether depth is halved from the gate day."""


def opening() -> Snapshot:
    start = initialize({**DEFAULTS, "seed": 42})
    return replace(start, mechanism=replace(start.mechanism, otc_leak_pct=0.0))


def alone(name: str) -> list[Snapshot]:
    """The Lab without any world around it."""
    on, inputs, thin = ON_ITS_OWN[name]
    now, out = opening(), []
    for day in range(1, DAYS + 1):
        if thin and day == GATE:
            now = replace(now, mechanism=replace(now.mechanism, reference_depth_usd_m=275.0))
        now = step(now, DayInputs(day, issuance_btc=450.0, **(inputs if day == on else {}))).snapshot
        out.append(now)
    return out


def test_opening_file_is_the_labs_opening_state() -> None:
    assert json.loads((WORLD / "opening.json").read_text(encoding="utf-8")) == opening().to_dict()


@pytest.mark.parametrize("name", BRANCHES)
def test_branch(name: str, runs: Runs, tmp_path: Path) -> None:
    market = runs(name)
    assert [close["snapshot"] for close in market.closes] == [state.to_dict() for state in alone(name)]
    assert problems(market) == []
    again = replay(market.record(), tmp_path)
    assert again.closes == market.closes


@pytest.mark.parametrize("name", ["A", "C", "D"])
def test_lively_branch_is_sound_and_replays(name: str, runs: Runs, tmp_path: Path) -> None:
    market = runs(f"{name} lively")
    assert problems(market) == []
    assert any(row["payload"]["fills"] for row in market.events("day_settled"))
    assert replay(market.record(), tmp_path).closes == market.closes


def test_nothing_runs_before_its_gate(runs: Runs) -> None:
    for name, code in {"F-gate-late": "gate_closed", "F-cash-late": "not_enough_cash"}.items():
        market = runs(name)
        filled = [row["payload"]["day"] for row in market.events("day_settled") if row["payload"]["fills"]]
        assert filled == [LATE]
        refused = [row["payload"] for row in market.events("order_refused")]
        assert [(row["day"], row["code"]) for row in refused] == [(day, code) for day in range(GATE, LATE)]
