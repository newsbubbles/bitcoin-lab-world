"""Run a closed list of cases next to each other, and tabulate what each body could tell apart at each cutoff."""

import tempfile
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from lab_world.branches import GATE, Changes
from lab_world.session import DAY, Market
from lab_world.views import History, history, identified

BODIES = ("Fund", "Long-Term Holder", "Custodian", "Active Trader", "Miner", "Market Maker", "Visitor")
HOUR = 3600
_GATE_DAY = (GATE - 1) * DAY

CUTOFFS: Mapping[str, float] = {
    "before the event": _GATE_DAY + 6 * HOUR - 1,
    "at submission": _GATE_DAY + 9 * HOUR,
    "papers and receipts in": _GATE_DAY + 16 * HOUR - 1,
    "public close": _GATE_DAY + 16 * HOUR,
    "own statement in": _GATE_DAY + 16 * HOUR + 600,
    "news wires in": _GATE_DAY + 16 * HOUR + 1800,
    "end of the run": float("inf"),
}
"""The moments of the event day at which something can arrive. Orders go in at 09:00 and the day closes at 16:00."""

Bank = dict[str, dict[str, History]]
"""Case, then body, to history."""


def _one(job: tuple[str, dict[str, Any], tuple[str, ...], int, str]) -> tuple[str, dict[str, History]]:
    case, changes, bodies, days, seed = job
    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        market = Market(Path(folder), seed=seed).configure(changes).run(days)
        return case, {body: history(market, body) for body in bodies}


def histories(
    cases: Mapping[str, Changes], days: int, bodies: Sequence[str] = BODIES, seed: str = "42", workers: int = 6
) -> Bank:
    """Run every case for the same number of days, several at a time. Only the histories are kept."""
    jobs = [(name, {k: dict(v) for k, v in case.items()}, tuple(bodies), days, seed) for name, case in cases.items()]
    with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
        return dict(pool.map(_one, jobs))


def table(actual: str, bank: Bank) -> list[dict[str, Any]]:
    """One row per body and cutoff: what is still open, and what ruled out the rest since the cutoff before."""
    rows = []
    for body in next(iter(bank.values())):
        found = identified(body, bank[actual][body], {case: seen[body] for case, seen in bank.items()})
        since = float("-inf")
        for cutoff, t in CUTOFFS.items():
            new = [row for row in found.ruled if since < row.t <= t]
            rows.append(
                {
                    "body": body,
                    "cutoff": cutoff,
                    "open": sorted(found.at(t)),
                    "ruled_out": [
                        {"case": r.case, "t": r.t, "provenance": r.provenance, "silent": r.silent, "by": r.by}
                        for r in new
                    ],
                }
            )
            since = t
    return rows
