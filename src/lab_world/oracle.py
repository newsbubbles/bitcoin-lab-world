"""The clearing house's outside half: one verb, `clear_day`, answered by the Lab. It keeps nothing between calls."""

from collections.abc import Mapping
from dataclasses import fields, replace
from math import isfinite
from typing import Any

from bitcoin_lab.domain.errors import LabError
from bitcoin_lab.domain.state import DayInputs, Snapshot
from bitcoin_lab.engine.step import step
from bitcoin_lab.receipts import step_receipt

VERB = "clear_day"
OFFER: dict[str, Any] = {
    "verb": VERB,
    "doc": "Clear one day: yesterday's state and the day's totals in, the new state and its receipt out",
    "params": {
        "request": "the day's own name",
        "day": "the day to clear",
        "snapshot": "the state at the last close",
        "settings": "settings that change today, by name",
        "inputs": "the day's totals",
    },
    "timeout": 120,
}
SETTINGS = {"miner_sell_pct": (0.0, 100.0), "reference_depth_usd_m": (100.0, 2000.0)}
"""The only settings that someone in the world decides, and how far each one goes."""


class BadQuestion(ValueError):
    """The question cannot be answered. The day must stay open."""


def clear_day(args: Mapping[str, Any]) -> dict[str, Any]:
    """The Lab's answer to one day's question. The same question always gets the same answer."""
    if set(args) != set(OFFER["params"]):
        raise BadQuestion(f"a question has exactly these parts: {', '.join(OFFER['params'])}")
    settings, inputs = args["settings"], args["inputs"]
    if not isinstance(settings, dict) or not isinstance(inputs, dict):
        raise BadQuestion("settings and inputs are objects")
    for name, value in settings.items():
        if name not in SETTINGS:
            raise BadQuestion(f"{name} is not a setting that the world can change")
        low, high = SETTINGS[name]
        if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value):
            raise BadQuestion(f"{name} is not a number")
        if not low <= value <= high:
            raise BadQuestion(f"{name} is outside {low:g} to {high:g}")
    if set(inputs) != {f.name for f in fields(DayInputs)}:
        raise BadQuestion("the day's totals are incomplete")
    try:
        old = Snapshot.from_dict(args["snapshot"])
        changed = {name: float(value) for name, value in settings.items()}
        old = replace(old, mechanism=replace(old.mechanism, **changed))
        if inputs["day"] != args["day"]:
            raise BadQuestion("the totals are for another day")
        result = step(old, DayInputs(**inputs))
    except LabError as error:
        raise BadQuestion(f"{error.code}: {error.message}") from error
    return {
        "request": args["request"],
        "day": args["day"],
        "snapshot": result.snapshot.to_dict(),
        "receipt": step_receipt(old, result),
    }
