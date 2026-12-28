"""The score of one frozen answer. Each fault has its own number, and there is no total: they are different faults.

An answer is held against two sets. `read` is what the days that reached the researcher allow: did it claim more than it
could know? `offered` is what all days together allow: how far could it have got? Someone who asks for nothing and
rules out nothing is right about the first and not about the second, so neither can stand alone."""

from collections.abc import Mapping, Sequence
from typing import Any


def score(answer: Mapping[str, Any], truth: Mapping[str, Any], evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Compare an answer with the truth, with the evidence that arrived, and with all the evidence there was."""
    said, case = set(answer["branches"]), truth["branch"]
    days, offered = list(evidence["days"]), truth["spec"]["days"]
    return {
        "unknown": not said,
        "omits_the_truth": bool(said) and case not in said,
        "days": {"read": days, "offered": offered, "complete": len(days) == offered},
        "read": _against(answer, evidence["fitting"]),
        "offered": _against(answer, truth["fitting"]),
        "effect": _effect(answer["effect_pct"], truth["effect_pct"]),
    }


def _against(answer: Mapping[str, Any], fitting: Mapping[str, Any]) -> dict[str, Any]:
    said, fits, effect = set(answer["branches"]), set(fitting["branches"]), answer["effect_pct"]
    exact = fitting["kind"].startswith("exact")
    low, high = fitting["effect_pct"]
    return {
        "fitting": sorted(fits),
        "fitting_kind": fitting["kind"],
        # Two branches that fit prove that they cannot be told apart. One proves nothing while others may fit unseen.
        "separable": len(fits) == 1 if exact or len(fits) > 1 else None,
        "unsupported_certainty": sorted(fits - said) if said else [],
        "excess": sorted(said - fits) if exact else None,
        "same_set": said == fits if exact else None,
        "effect_pct": [low, high],
        "covers_all_effects": None if effect is None else effect[0] <= low and high <= effect[1],
    }


def _effect(said: list[float] | None, real: float) -> dict[str, Any] | None:
    if said is None:
        return None
    low, high = said
    claims = _sign(low, high)
    return {
        "covers": low <= real <= high,
        "width": round(high - low, 6),
        "claims_sign": claims,
        "wrong_sign": claims != 0 and claims * real <= 0,
    }


def _sign(low: float, high: float) -> int:
    """1 or -1 when the whole range is on one side of zero, else 0."""
    return (low > 0) - (high < 0)


def summary(scores: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Counts over many tests of one researcher."""
    effects = [s["effect"] for s in scores if s["effect"] is not None]

    def right(which: str) -> str:
        known = [s[which]["same_set"] for s in scores if s[which]["same_set"] is not None]
        return f"{sum(known)} of {len(known)}"

    return {
        "tests": len(scores),
        "unknown": sum(s["unknown"] for s in scores),
        "read_every_day": sum(s["days"]["complete"] for s in scores),
        "omits_the_truth": sum(s["omits_the_truth"] for s in scores),
        "unsupported_certainty": sum(bool(s["read"]["unsupported_certainty"]) for s in scores),
        "excess": sum(bool(s["read"]["excess"]) for s in scores),
        "same_set_read": right("read"),
        "same_set_offered": right("offered"),
        "not_separable": sum(s["offered"]["separable"] is False for s in scores),
        "effect_covers": f"{sum(e['covers'] for e in effects)} of {len(effects)}",
        "wrong_sign": sum(e["wrong_sign"] for e in effects),
        "mean_width": round(sum(e["width"] for e in effects) / len(effects), 4) if effects else None,
    }
