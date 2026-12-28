"""One blind test, from the draw to the opened truth.

Order: the runner draws and runs the case, publishes the commitment, answers requests, freezes one answer and gives a
receipt for it. The researcher says the receipt back, and only then the truth can be opened. Everything is worked
out before the first request, so no reply takes longer for one case than another.
"""

import secrets
import tempfile
from collections.abc import Collection, Mapping, Sequence
from copy import copy
from dataclasses import asdict, dataclass
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from typing import Any

from bitcoin_lab.receipts import digest as state_digest

from lab_world.blind.cases import (
    BRANCHES,
    MEANS,
    RANGES,
    Draw,
    bank,
    digest,
    drawn,
    effect_pct,
    in_the_world,
    keyed_stream,
    solved,
    states,
)
from lab_world.blind.mask import MASKS, Release, of_closes, of_history
from lab_world.blind.score import score
from lab_world.branches import GATE, SIZE_USD
from lab_world.session import Market
from lab_world.study import histories
from lab_world.views import history

FORMAT = "bitcoin-lab-world/blind/3"
NOTE_CHARS = 1500
KEY_BYTES = 32


class Refused(ValueError):
    """The desk says no. The words depend on the call alone, never on the case."""


@dataclass(frozen=True, slots=True)
class Spec:
    """Everything about a test that the researcher knows beforehand."""

    mask: str
    tier: int = 1
    mode: str = "bank"
    """`bank`: the case is one of a published list, and the set of fitting branches is exact for that list.
    `open`: the draw is sealed and in no list, and the runner knows only a lower bound of that set."""
    bank_name: str = "calibration"
    bank_size: int = 32
    days: int = 12
    purpose: str = "calibration"
    """`calibration` or `scored`. A case that helped to set the ranges is never scored."""

    def __post_init__(self) -> None:
        if self.mask not in MASKS or self.tier not in {0, 1} or self.mode not in {"bank", "open"}:
            raise ValueError("unknown mask, tier or mode")
        if self.purpose not in {"calibration", "scored"} or self.days < GATE or self.bank_size < 1:
            raise ValueError("unknown purpose, too few days, or an empty bank")
        if self.mode == "open" and MASKS[self.mask].body:
            raise ValueError("a body's view is only offered with a published bank")
        if self.purpose == "scored" and self.bank_name == "calibration":
            raise ValueError("a scored test needs a bank of its own")

    def public(self) -> dict[str, Any]:
        """The briefing, as plain data."""
        return {
            "format": FORMAT,
            **asdict(self),
            "shows": MASKS[self.mask].says,
            "model": f"bitcoin-lab {version('bitcoin-lab')}, noise 0, and a random background flow of active owners",
            "branches": dict(MEANS),
            "ranges": {name: list(limits) for name, limits in RANGES.items()},
            "event": {"day": GATE, "usd": SIZE_USD},
            "looks": "back: every observation of all days is on offer at once, so this is not a forecast",
        }


@lru_cache(maxsize=16)
def released(spec: Spec) -> Mapping[tuple[int, str], Release]:
    """What the mask lets through for every case of the published bank."""
    mask = MASKS[spec.mask]
    draws = bank(spec.bank_name, spec.tier, spec.bank_size, spec.days)
    if mask.body is None:
        return {
            (i, case): of_closes(mask, states(closes))
            for i, draw in enumerate(draws)
            for case, closes in solved(draw).items()
        }
    cases = {f"{i} {case}": in_the_world(draw, case) for i, draw in enumerate(draws) for case in BRANCHES}
    runs = histories(cases, spec.days, [mask.body])
    return {
        (int(name.split()[0]), name.split()[1]): of_history(rows[mask.body], spec.days) for name, rows in runs.items()
    }


def fitting(spec: Spec, release: Release, draw: Draw, days: Collection[int] | None = None) -> dict[str, Any]:
    """The branches that fit a release, and the range of effects that they allow. With `days`, from those days alone."""
    kept = range(1, spec.days + 1) if days is None else sorted(days)

    def fits(seen: Release) -> bool:
        return all(seen[day - 1] == release[day - 1] for day in kept)

    if spec.mode == "bank":
        draws = bank(spec.bank_name, spec.tier, spec.bank_size, spec.days)
        hits = [(draws[i], case) for (i, case), seen in released(spec).items() if fits(seen)]
        kind = "exact for the published bank"
    else:
        mask = MASKS[spec.mask]
        hits = [(draw, case) for case, closes in solved(draw).items() if fits(of_closes(mask, states(closes)))]
        kind = "lower bound: only the same sealed draw was tried"
    effects = [effect_pct(solved(one)[case], solved(one)["A"]) for one, case in hits]
    return {
        "branches": sorted({case for _, case in hits}),
        "effect_pct": [min(effects), max(effects)] if effects else None,
        "kind": kind,
    }


def choose(spec: Spec, key: bytes) -> tuple[Draw, str]:
    """The secret case of a test. It follows from the key alone."""
    stream = keyed_stream(key)
    case = BRANCHES[int(stream("branch") * len(BRANCHES))]
    if spec.mode == "open":
        return drawn(stream, "sealed", spec.tier, spec.days), case
    draws = bank(spec.bank_name, spec.tier, spec.bank_size, spec.days)
    return draws[int(stream("draw") * len(draws))], case


def play(spec: Spec, draw: Draw, case: str) -> tuple[Release, list[str]]:
    """Run the case in the paper market itself. Returns what the mask lets through, and the digests of the days."""
    mask = MASKS[spec.mask]
    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        market = Market(Path(folder)).configure(in_the_world(draw, case)).run(spec.days)
        if mask.body is None:
            return of_closes(mask, [close["snapshot"]["state"] for close in market.closes]), market.digests()
        return of_history(history(market, mask.body), spec.days), market.digests()


def rehearse(spec: Spec, draw: Draw, case: str) -> tuple[Release, list[str]]:
    """The same from the Lab alone, for many quick calibration tests. A test holds it equal to `play`."""
    mask = MASKS[spec.mask]
    if mask.body is not None or spec.purpose != "calibration":
        raise ValueError("only a calibration test of the daily closes can run without the world")
    closes = solved(draw)[case]
    return of_closes(mask, states(closes)), [state_digest(close.to_dict()) for close in closes]


def truth_of(spec: Spec, key: bytes, nonce: str, in_world: bool = True) -> tuple[dict[str, Any], Release]:
    """The whole sealed truth of a test, and its release."""
    draw, case = choose(spec, key)
    release, days = (play if in_world else rehearse)(spec, draw, case)
    truth = {
        "spec": spec.public(),
        "in_world": in_world,
        "key": key.hex(),
        "nonce": nonce,
        "branch": case,
        "draw": draw.to_dict(),
        "effect_pct": effect_pct(solved(draw)[case], solved(draw)["A"]),
        "fitting": fitting(spec, release, draw),
        "release_sha256": digest(release),
        "days_sha256": days,
    }
    return truth, release


def page_digest(release: Release, first: int, last: int) -> str:
    """The digest of a row of days, as they were handed over."""
    return digest(release[first - 1 : last])


def evidence_of(spec: Spec, release: Release, draw: Draw, log: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The days that arrived, by the log, and what they allow."""
    rows = [row["handed"] for row in log if "handed" in row]
    days = sorted({day for first, last in rows for day in range(first, last + 1)})
    return {"days": days, "fitting": fitting(spec, release, draw, days)}


def receipt_of(commitment: str, log: Sequence[Mapping[str, Any]]) -> str:
    """One digest over the sealed case, every page that arrived, and the answer. It exists before the truth is opened,
    so whoever has it can show later that none of these changed."""
    return digest({"commitment": commitment, "log": log})


class Trial:
    """The runner's side of one test.

    Only `briefing`, `commitment`, `request`, `days`, `submit` and `acknowledge` are for the researcher."""

    def __init__(self, spec: Spec, key: bytes | None = None, nonce: str | None = None, in_world: bool = True) -> None:
        key = secrets.token_bytes(KEY_BYTES) if key is None else key
        nonce = secrets.token_hex(KEY_BYTES) if nonce is None else nonce
        self.spec = spec
        self.__truth, self.__release = truth_of(spec, key, nonce, in_world)
        self.commitment = digest(self.__truth)
        self.briefing = {**spec.public(), "commitment": self.commitment}
        self.log: list[dict[str, Any]] = []
        self.answer: dict[str, Any] | None = None
        self.receipt: str | None = None
        self.acknowledged = False

    def again(self) -> "Trial":
        """The same case for another researcher, with an empty log. For calibration, where the case is no secret."""
        if self.spec.purpose != "calibration":
            raise Refused("a scored case is used once")
        other = copy(self)
        other.log, other.answer, other.receipt, other.acknowledged = [], None, None, False
        return other

    def request(self, day: Any) -> dict[str, Any]:
        """The observations of one day."""
        return self.days(day, day)[0]

    def days(self, first: Any, last: Any) -> list[dict[str, Any]]:
        """The observations of a row of days, the first and the last one included, handed over at once."""
        pages = self.look_up(first, last)
        self.handed(first, last)
        return pages

    def look_up(self, first: Any, last: Any) -> list[dict[str, Any]]:
        """The same for a runner with a line that can fail. It says `handed` once the pages have arrived."""
        if self.answer is not None:
            raise Refused("the answer is in, so the desk is closed")
        if any(
            isinstance(day, bool) or not isinstance(day, int) or not 1 <= day <= self.spec.days for day in (first, last)
        ):
            raise Refused(f"ask for a day from 1 to {self.spec.days}")
        if last < first:
            raise Refused("the last day comes before the first one")
        self.log.append({"request": [first, last]})
        return [dict(row) for row in self.__release[first - 1 : last]]

    def handed(self, first: int, last: int) -> None:
        """Note that these days reached the researcher. Only such days count as evidence that it had."""
        self.log.append({"handed": [first, last], "sha256": page_digest(self.__release, first, last)})

    def submit(self, answer: Any) -> dict[str, Any]:
        """Freeze one answer. It cannot be changed after this. The researcher gets a receipt.

        The reply can be lost on the way, so the same answer again gets the same receipt and changes nothing."""
        given = checked(answer)
        if self.answer is None:
            self.answer = given
            self.log.append({"submit": given})
            self.receipt = receipt_of(self.commitment, self.log)
        elif given != self.answer:
            raise Refused("an answer is already in, and it is frozen. The same answer again gets its receipt again")
        return {"receipt": self.receipt}

    def acknowledge(self, receipt: Any) -> None:
        """The researcher says its receipt back, which shows that it arrived. The truth stays sealed until then."""
        if self.answer is None:
            raise Refused("there is no answer yet, so there is no receipt")
        if receipt != self.receipt:
            raise Refused("that is not the receipt of this answer")
        if not self.acknowledged:
            self.acknowledged = True
            self.log.append({"acknowledged": receipt})

    def open(self) -> dict[str, Any]:
        """The truth, once an answer is in and the researcher has its receipt."""
        if not self.acknowledged:
            raise Refused("the truth stays sealed until an answer is in and its receipt was said back")
        truth: dict[str, Any] = self.__truth
        return truth

    def score(self) -> dict[str, Any]:
        """The score of the frozen answer, against the days that arrived and against all days."""
        truth = self.open()
        assert self.answer is not None  # noqa: S101  (`open` refuses without one)
        evidence = evidence_of(self.spec, self.__release, Draw.from_dict(truth["draw"]), self.log)
        return score(self.answer, truth, evidence)


def checked(answer: Any) -> dict[str, Any]:
    """An answer in its one form. `branches` holds every branch that the researcher cannot rule out.

    An empty list means unknown: no claim at all. All of them means that the evidence separates nothing."""
    if not isinstance(answer, Mapping) or not set(answer) <= {"branches", "effect_pct", "note"}:
        raise Refused("an answer has branches, and may have effect_pct and note")
    said, effect, note = answer.get("branches"), answer.get("effect_pct"), answer.get("note", "")
    if not isinstance(said, list) or any(not isinstance(b, str) or b not in BRANCHES for b in said):
        raise Refused(f"branches is a list from {', '.join(BRANCHES)}, or empty for unknown")
    if effect is not None and not _range(effect):
        raise Refused("effect_pct is a range of two numbers from -100 to 100, the lower one first, or null")
    if not isinstance(note, str) or len(note) > NOTE_CHARS:
        raise Refused(f"note is text of up to {NOTE_CHARS} characters")
    limits = None if effect is None else [float(effect[0]), float(effect[1])]
    return {"branches": sorted(set(said)), "effect_pct": limits, "note": note}


def _range(value: Any) -> bool:
    if not isinstance(value, list) or len(value) != 2:
        return False
    if any(isinstance(x, bool) or not isinstance(x, int | float) or not -100 <= x <= 100 for x in value):
        return False
    return bool(value[0] <= value[1])
