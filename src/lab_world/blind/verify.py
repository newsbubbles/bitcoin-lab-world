"""Check a finished test from its report alone, as anyone can.

Everything that can be worked out again is worked out again, and nothing that the report says about itself is believed.
A report cannot show when it was written. For that, the commitment and the receipt have to be in someone else's hands
from before the truth was opened."""

from collections.abc import Callable, Mapping
from typing import Any

from lab_world.blind.cases import Draw, canonical, digest
from lab_world.blind.score import score
from lab_world.blind.trial import Spec, checked, evidence_of, page_digest, receipt_of, truth_of

PARTS = {"briefing", "commitment", "log", "answer", "receipt", "truth", "score"}


def checks(report: Any, commitment: str | None = None, receipt: str | None = None) -> dict[str, bool]:
    """Every check by its name. `commitment` and `receipt` are the copies that somebody else kept."""
    if not isinstance(report, Mapping) or set(report) != PARTS or not isinstance(report["truth"], Mapping):
        return {"the report has all of its parts, and no others": False}
    truth, log, answer = report["truth"], report["log"], report["answer"]

    def again() -> tuple[Spec, dict[str, Any], Any]:
        spec = Spec(**{name: truth["spec"][name] for name in Spec.__dataclass_fields__})
        return spec, *truth_of(spec, bytes.fromhex(truth["key"]), truth["nonce"], truth["in_world"])

    try:
        spec, real, release = again()
    except (ArithmeticError, LookupError, TypeError, ValueError, AttributeError):
        return {"the case can be drawn again from its key": False}

    def in_order() -> bool:
        """Questions, what was handed over for them, one answer, and its receipt said back at the end."""
        asked: list[Any] = []
        for row in log[:-2]:
            if set(row) == {"request"}:
                asked.append(row["request"])
            elif set(row) == {"handed", "sha256"} and row["handed"] in asked:
                asked.remove(row["handed"])
                if row["sha256"] != page_digest(release, *row["handed"]):
                    return False
            else:
                return False
        ended = set(log[-2]) == {"submit"} and log[-1] == {"acknowledged": report["receipt"]}
        return ended and all(_is_row_of_days(row, spec.days) for row in _rows(log))

    found = {
        "the opened truth is the one that was committed to": lambda: digest(truth) == report["commitment"],
        "the case, and what fits it, follow from the key": lambda: canonical(truth) == canonical(real),
        "the briefing is the one for this test": lambda: (
            canonical(report["briefing"]) == canonical({**spec.public(), "commitment": report["commitment"]})
        ),
        "the log is in order, and its pages are this case's": in_order,
        "the answer is the one in the log": lambda: (
            canonical(answer) == canonical(checked(answer)) == canonical(log[-2]["submit"])
        ),
        "the receipt is for this log and this answer": lambda: report["receipt"] == receipt_of(digest(real), log[:-1]),
        "the score follows from all this": lambda: (
            canonical(report["score"])
            == canonical(score(checked(answer), real, evidence_of(spec, release, Draw.from_dict(real["draw"]), log)))
        ),
    }
    if commitment is not None:
        found["the commitment is the one that was kept"] = lambda: report["commitment"] == commitment
    if receipt is not None:
        found["the receipt is the one that was kept"] = lambda: report["receipt"] == receipt
    return {name: _holds(one) for name, one in found.items()}


def _holds(one: Callable[[], bool]) -> bool:
    """A part of the wrong shape is a failed check and no crash."""
    try:
        return bool(one())
    except (ArithmeticError, LookupError, TypeError, ValueError, AttributeError):
        return False


def _rows(log: list[Any]) -> list[Any]:
    return [row[key] for row in log for key in ("request", "handed") if key in row]


def _is_row_of_days(row: Any, days: int) -> bool:
    return len(row) == 2 and all(type(day) is int for day in row) and 1 <= row[0] <= row[1] <= days
