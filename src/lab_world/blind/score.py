"""The score of one frozen answer. Each fault has its own number, and there is no total: they are different faults."""

from collections.abc import Mapping, Sequence
from typing import Any


def score(answer: Mapping[str, Any], truth: Mapping[str, Any]) -> dict[str, Any]:
    """Compare an answer with the truth, and with everything that the released evidence allows."""
    said, fits, case = set(answer["branches"]), set(truth["fitting"]["branches"]), truth["branch"]
    exact = truth["fitting"]["kind"].startswith("exact")
    out: dict[str, Any] = {
        "unknown": not said,
        "separable": len(fits) == 1,
        "omits_the_truth": bool(said) and case not in said,
        "unsupported_certainty": sorted(fits - said) if said else [],
        "excess": sorted(said - fits) if exact else None,
        "same_set": said == fits if exact else None,
        "fitting": sorted(fits),
        "fitting_kind": truth["fitting"]["kind"],
    }
    return {**out, "effect": _effect(answer["effect_pct"], truth)}


def _effect(said: list[float] | None, truth: Mapping[str, Any]) -> dict[str, Any] | None:
    if said is None:
        return None
    (low, high), real = said, truth["effect_pct"]
    fit = truth["fitting"]["effect_pct"]
    claims = _sign(low, high)
    return {
        "covers": low <= real <= high,
        "width": round(high - low, 6),
        "fitting": fit,
        "covers_all_that_fits": low <= fit[0] and fit[1] <= high,
        "claims_sign": claims,
        "wrong_sign": claims != 0 and claims * real <= 0,
    }


def _sign(low: float, high: float) -> int:
    """1 or -1 when the whole range is on one side of zero, else 0."""
    return (low > 0) - (high < 0)


def summary(scores: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Counts over many tests of one researcher."""
    effects = [s["effect"] for s in scores if s["effect"] is not None]
    known = [s for s in scores if s["same_set"] is not None]
    return {
        "tests": len(scores),
        "unknown": sum(s["unknown"] for s in scores),
        "omits_the_truth": sum(s["omits_the_truth"] for s in scores),
        "unsupported_certainty": sum(bool(s["unsupported_certainty"]) for s in scores),
        "same_set": f"{sum(s['same_set'] for s in known)} of {len(known)}",
        "excess": sum(bool(s["excess"]) for s in known),
        "not_separable": sum(not s["separable"] for s in scores),
        "effect_covers": f"{sum(e['covers'] for e in effects)} of {len(effects)}",
        "wrong_sign": sum(e["wrong_sign"] for e in effects),
        "mean_width": round(sum(e["width"] for e in effects) / len(effects), 4) if effects else None,
    }
