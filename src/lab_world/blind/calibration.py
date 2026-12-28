"""Many quick blind tests of the scripted researchers. They show what a score means before a real researcher gets one."""

from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from typing import Any

from lab_world.blind.cases import bank, effect_pct, solved
from lab_world.blind.mask import MASKS
from lab_world.blind.researchers import RESEARCHERS
from lab_world.blind.score import summary
from lab_world.blind.trial import Spec, Trial
from lab_world.branches import GATE

FORMAT = "bitcoin-lab-world/calibration/2"
CLOSES = tuple(name for name, mask in MASKS.items() if mask.body is None)
BODIES = tuple(name for name, mask in MASKS.items() if mask.body is not None)
BODY_BANK, BODY_KEYS = 6, 6
"""A body's view needs the whole world for every case, so its bank and its number of tests are small."""
NULL_BANK, NULL_DRAWS = "matched-nulls", 200


def _key(n: int) -> bytes:
    """Calibration keys are public, so that anyone can repeat the table. A scored test draws a secret one."""
    return sha256(f"lab-world calibration key {n}".encode()).digest()


def _tests(job: tuple[Spec, int, bool]) -> list[dict[str, Any]]:
    spec, keys, in_world = job
    sealed = [Trial(spec, key=_key(n), nonce="", in_world=in_world) for n in range(keys)]
    out = []
    for name, researcher in RESEARCHERS.items():
        if spec.mode == "open" and name == "by-list":
            continue  # there is no list to work through
        scores = []
        for one in sealed:
            trial = one.again()
            researcher(trial)
            scores.append(trial.score())
        out.append({"mask": spec.mask, "mode": spec.mode, "researcher": name, **summary(scores)})
    return out


def _null(_: int) -> dict[str, list[float]]:
    found: dict[str, list[float]] = {"C against its own A": [], "A, day 10 against day 9": []}
    for draw in bank(NULL_BANK, 1, NULL_DRAWS, GATE):
        closes = solved(draw)
        found["C against its own A"].append(effect_pct(closes["C"], closes["A"]))
        a = closes["A"]
        found["A, day 10 against day 9"].append(100 * (a[GATE - 1].state.price_usd / a[GATE - 2].state.price_usd - 1))
    return {name: _percentiles(values) for name, values in found.items()}


def _percentiles(values: list[float]) -> list[float]:
    ordered = sorted(values)
    return [round(ordered[round((len(ordered) - 1) * p)], 4) for p in (0.05, 0.5, 0.95)]


def calibrate(keys: int = 100, bodies: bool = True, workers: int = 6) -> dict[str, Any]:
    """Every scripted researcher against every mask."""
    jobs = [(Spec(mask), keys, False) for mask in CLOSES]
    jobs += [(Spec(mask, mode="open"), keys, False) for mask in CLOSES]
    with ProcessPoolExecutor(workers) as pool:
        nulls = pool.submit(_null, 0)
        found = [row for part in pool.map(_tests, jobs) for row in part]
        matched = nulls.result()
    if bodies:
        for mask in BODIES:
            found += _tests((Spec(mask, bank_size=BODY_BANK), BODY_KEYS, True))
    return {"format": FORMAT, "keys": keys, "rows": found, "matched_nulls": matched}


def markdown(report: Mapping[str, Any]) -> str:
    """The table as a page."""
    found = report["rows"]
    body_masks = {row["mask"] for row in found} & set(BODIES)
    nulls = "\n".join(
        f"| {name} | " + " | ".join(f"{value:+.3f}%" for value in values) + " |"
        for name, values in sorted(report["matched_nulls"].items())
    )
    bodies = ""
    if body_masks:
        bodies = f"""
## What one body perceived

The same question from inside one body's own history. Every case needs the whole world, so the bank has {BODY_BANK} draws and
each researcher takes {BODY_KEYS} tests. That is too few for a rate. It only shows that the desk works with these masks.

{_table([row for row in found if row["mask"] in body_masks])}
"""
    return f"""# Calibration of the blind test

Written by `lab-world calibrate`. Do not edit it by hand: run the command again.

Each researcher here is a short script, not a mind. The table shows what the scores look like for a method that is right by
construction (`by-list`), one that reads who gained coins (`by-holdings`), the simple baseline that a real researcher must
beat (`price-jump`), and one that never commits to anything (`says-everything`). The keys are public, so nothing here is
a scored result, and none of these cases may be used in a scored test.

A researcher is held against the days that it asked for, and also against all days. `says-everything` shows why both are
needed: it reads nothing and rules out nothing, which is right for what it read and worth nothing.

How to read the columns. There is no total on purpose: the faults are different, and a sum would hide them.

| Column | Meaning |
|---|---|
| Unknown | It made no claim |
| Misses the truth | Its set does not have the branch that really happened |
| Read all | It asked for every day |
| Too certain | It ruled out a branch that the days it read do not rule out |
| Too wide | It kept a branch that the days it read rule out. Only known with a closed list |
| Right for what it read | Exactly the branches that fit the days it read. Only known with a closed list |
| Right for all days | Exactly the branches that fit all days. Only known with a closed list |
| Cannot be told apart | Tests in which more than one branch fits all days, so that the right answer is a list |
| Effect covered | Stated ranges of the price effect that have the real one in them |
| Wrong sign | Stated ranges that are wholly on the wrong side of zero |

## A closed, published list of cases

The hidden case is one of 32 opening books times four branches. The set of branches that fit is exact for this list, and
for nothing outside it. {report["keys"]} tests for each line.

{_table([r for r in found if r["mode"] == "bank" and r["mask"] not in body_masks])}

## A sealed draw that is in no list

The runner tries only the four branches of the same sealed draw. Another opening book could fit as well, so the set is a
**lower bound**. "Too certain" is still a real fault here. "Too wide" cannot be known, and is left empty.
For the same reason, one branch that fits is no proof that the evidence separates it.

{_table([r for r in found if r["mode"] == "open"])}
{bodies}
## Why a matched baseline is needed

{NULL_DRAWS} opening books with their own background flow. 5th, 50th and 95th percentile of the change in price on the event day.
These ranges describe the declared draws. They are not confidence intervals about a market.

| Comparison | 5% | 50% | 95% |
|---|---|---|---|
{nulls}
"""


def _table(rows: Sequence[Mapping[str, Any]]) -> str:
    head: tuple[str, ...] = (
        "Evidence",
        "Researcher",
        "Tests",
        "Unknown",
        "Read all",
        "Misses the truth",
        "Too certain",
        "Too wide",
        "Right for what it read",
        "Right for all days",
    )
    head += ("Cannot be told apart", "Effect covered", "Wrong sign", "Mean width")
    keys: tuple[str, ...] = (
        "mask",
        "researcher",
        "tests",
        "unknown",
        "read_every_day",
        "omits_the_truth",
        "unsupported_certainty",
        "excess",
        "same_set_read",
        "same_set_offered",
    )
    keys += ("not_separable", "effect_covers", "wrong_sign", "mean_width")
    lines = [head, ("---",) * len(head)]
    for row in rows:
        blind = {"excess", "same_set_read", "same_set_offered"} if row["mode"] == "open" else set()
        lines.append(tuple("" if key in blind or row[key] is None else str(row[key]) for key in keys))
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)
