"""What one body could know at one moment, and which branches that leaves open.

A body's history is what reached it: what it witnessed where it stood, the papers it was handed, the claims it heard and
its own deeds. The engine works it out with the same rules that a seat gets. The identified set of a body at a time is
every case of a closed list whose history for that body is, up to that time, the same as the one observed.

The set is exact for that list of cases, at their hidden draws, and says nothing about cases that are not in it. When no
case fits, the answer is "unknown": the list does not hold what happened.

These are normalized observations. The engine's event numbers and ids are left out, and the plan that a body starts with
is put in. A raw seat of the paper market also shows the event numbers, and those tell a little more.
"""

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from lab_world.session import DAY, Market

SETUP = {"spawned", "linked"}
"""How the world was built. The same in every case."""
OWN = {"act", "decided"}
RECEIPTS = {"Dealing Desk", "Transfer Desk"}
PLAN = "own plan"
UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Observation:
    """One thing that reached a body."""

    t: float
    provenance: str
    """own plan, own deed, witnessed event, receipt, public report, public claim, passed on, or told claim."""
    what: str
    """The whole content as canonical text, with names in place of the world's ids."""

    @property
    def day(self) -> int:
        return int(self.t // DAY) + 1

    @property
    def told(self) -> bool:
        """Someone said so. It shows what was said, and rules out nothing by itself."""
        return self.provenance == "told claim"


@dataclass(frozen=True, slots=True)
class Ruled:
    """One case that a body could rule out, when, and by what."""

    case: str
    t: float
    provenance: str
    by: str
    silent: bool
    """True when nothing came where the case would have shown something by then."""


@dataclass(frozen=True, slots=True)
class Identified:
    """What one body could tell apart, over a whole run."""

    body: str
    cases: tuple[str, ...]
    ruled: tuple[Ruled, ...]

    def at(self, t: float) -> frozenset[str]:
        """The cases that are still open once everything up to `t` has arrived. Empty means unknown."""
        return frozenset(self.cases) - {row.case for row in self.ruled if row.t <= t}

    def outcome(self, t: float) -> str:
        """The set in words: the one case, `unknown`, or the cases that cannot be told apart."""
        return " or ".join(sorted(self.at(t))) or UNKNOWN


History = tuple[Observation, ...]


def history(market: Market, body: str) -> History:
    """Everything that reached a body so far, oldest first."""
    rows = sorted(market.eyes(body).history(limit=100_000), key=lambda row: int(row["seq"]))
    # What a body wants from the start is in its own head. It is the one thing that no event carries.
    before = market.changes.get(body, {})
    plan = {"plan": before.get("plan", {}), "config": before.get("config", {})}
    seen = [Observation(0.0, PLAN, _text(plan))]
    names = {**market.names}
    for row in rows:
        if row["kind"] not in SETUP:
            seen.append(_observation(row, names, body))
    return tuple(seen)


def _observation(row: Mapping[str, Any], names: Mapping[str, str], body: str) -> Observation:
    actor = names.get(row["actor"], row["actor"])
    # The event's number and its cause count what happens elsewhere, so they are left out.
    content = {
        "kind": row["kind"],
        "actor": actor,
        "target": names.get(row["target"], row["target"]),
        "payload": _named(row["payload"], names),
    }
    kind, note = row["kind"], row["payload"].get("note")
    if kind == "learned" and note is not None:
        provenance = _provenance(note)
        content = {"note": _named({k: v for k, v in note.items() if k != "n"}, names)}
    elif kind in OWN:
        provenance = "own deed" if actor == body or kind == "decided" else "witnessed event"
        if kind == "decided":
            # The rule's own numbers of its papers are not news, and a claim heard would shift them.
            content["payload"] = {
                k: v for k, v in content["payload"].items() if k not in {"evidence", "learned_through"}
            }
    elif kind == "said" or (kind == "act" and row["payload"].get("verb") == "tell"):
        provenance = "told claim"
    else:
        provenance = "witnessed event"
    if kind == "act" and row["payload"].get("verb") == "tell" and actor != body:
        provenance = "told claim"
    return Observation(float(row["t"]), provenance, _text(content))


def _provenance(note: Mapping[str, Any]) -> str:
    if str(note["key"]).startswith("told by"):
        return "told claim"
    if note["source"] in RECEIPTS:
        return "receipt"
    if note["source"] == "Notice Board":
        return "public claim" if note["kind"] == "claim" else "public report"
    return "passed on"


def _named(value: Any, names: Mapping[str, str]) -> Any:
    if isinstance(value, str) and re.fullmatch(r"e\d+", value):
        return names.get(value, value)
    if isinstance(value, dict):
        return {key: _named(item, names) for key, item in value.items()}
    if isinstance(value, list):
        return [_named(item, names) for item in value]
    return value


def _text(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def first_difference(observed: Sequence[Observation], other: Sequence[Observation], case: str) -> Ruled | None:
    """The first moment at which two histories of one body part, and the observation or the silence that shows it."""
    mine = [row for row in observed if not row.told]
    theirs = [row for row in other if not row.told]
    for index in range(max(len(mine), len(theirs))):
        here = mine[index] if index < len(mine) else None
        there = theirs[index] if index < len(theirs) else None
        if here == there:
            continue
        if here is not None and (there is None or here.t <= there.t):
            return Ruled(case, here.t, here.provenance, here.what, silent=False)
        if there is not None:
            return Ruled(case, there.t, there.provenance, there.what, silent=True)
    return None


def identified(body: str, observed: Sequence[Observation], bank: Mapping[str, Sequence[Observation]]) -> Identified:
    """Which cases of the bank a body could rule out, with the first ground for each.

    Every history must run to the same moment. A shorter one would look like silence."""
    ruled = [row for case in bank if (row := first_difference(observed, bank[case], case)) is not None]
    return Identified(body, tuple(bank), tuple(sorted(ruled, key=lambda row: (row.t, row.case))))
