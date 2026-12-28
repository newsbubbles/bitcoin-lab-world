"""Run the paper market: build it, set up one experiment, and answer its clearing house day by day."""

import json
from collections.abc import Callable, Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from embody.testing import built
from embody.world import Rejected

from lab_world.oracle import OFFER, VERB, BadQuestion, clear_day

WORLD = Path(__file__).resolve().parents[2] / "worlds" / "paper-market"
DAY = 86_400
PATIENCE = 200
"""Beats without a settled day after which a run gives up."""

Answer = Callable[[Mapping[str, Any]], dict[str, Any]]
Event = dict[str, Any]


class MarketStuck(RuntimeError):
    """The clearing house gave no usable answer, so the day is still open."""


class ReplayMismatch(RuntimeError):
    """A replayed world asked something that the record has no answer for."""


class Market:
    """One running world with the Lab behind its clearing house."""

    def __init__(self, workspace: Path, answer: Answer = clear_day, seed: str = "42") -> None:
        self.engine, self.gm = built(WORLD, workspace)
        self.answer = answer
        self.seed = seed
        self.changes: dict[str, Any] = {}
        self.answers: list[dict[str, Any]] = []
        """Every question and what was answered, in order. This is all that a replay needs besides the setup."""
        self.deeds: list[dict[str, Any]] = []
        """What someone outside made a body do, and when."""
        self.closes: list[dict[str, Any]] = []
        """The books after each settled day."""
        self.ids: dict[str, str] = {row["name"]: row["id"] for row in self.gm.find(limit=100)}
        self.names = {eid: name for name, eid in self.ids.items()}
        self.opening = deepcopy(self.books)
        self.gm.patch(self.ids["Books"], {"experiment_seed": seed})
        token = self.gm.invite(
            "oracle",
            entity=self.ids["Clearing House"],
            label="bitcoin-lab",
            limits={"per_hour": 3600, "max_open": 1, "max_chars": 20_000, "verbs": [VERB]},
        )["token"]
        oracle = self.engine.session_for_token(token)
        if oracle is None:
            raise MarketStuck("the clearing house's invite does not work")
        self.oracle = oracle
        self.oracle.offer([OFFER])
        self._eyes: dict[str, Any] = {}

    # ---- setting up ----

    def configure(self, changes: Mapping[str, Mapping[str, Any]]) -> "Market":
        """Change the state of things by name, before the first day."""
        self.changes = deepcopy({name: dict(state) for name, state in changes.items()})
        for name, state in self.changes.items():
            self.gm.patch(self.ids[name], deepcopy(state))
        self.opening = deepcopy(self.books)
        return self

    # ---- running ----

    @property
    def now(self) -> float:
        return float(self.gm.summary()["t"])

    def beat(self, until: float | None = None) -> None:
        """Move the clock to the next thing that is due, and answer the clearing house if it asked."""
        waits = [row["in"] for row in self.gm.timers()]
        if until is not None:
            waits.append(until - self.now)
        if not waits:
            raise MarketStuck(f"nothing is due any more: {self.events('day_failed')[-1:]}")
        self.gm.clock(step=max(0.0, min(waits)))
        self.serve()

    def serve(self) -> int:
        """Answer every open question. An answer that cannot be given is said to be so, with its reason."""
        calls = self.oracle.wait(timeout=0)["calls"]
        for call in calls:
            row: dict[str, Any] = {"question": call["args"]}
            try:
                row["data"] = self.answer(call["args"])
            except BadQuestion as error:
                row["error"] = str(error)
            self.answers.append(deepcopy(row))
            self.oracle.answer(call["request"], row.get("error", "settled"), data=row.get("data"), ok="data" in row)
        books = self.books
        if books["settled_day"] > len(self.closes):
            self.closes.append(deepcopy(books))
        return len(calls)

    def run(self, days: int) -> "Market":
        """Run until the books have settled that many days."""
        idle, last = 0, self.settled
        while self.settled < days:
            self.beat()
            idle, last = (0, self.settled) if self.settled != last else (idle + 1, last)
            if idle > PATIENCE:
                raise MarketStuck(f"day {last + 1} did not settle: {self.events('day_failed')[-1:]}")
        return self

    def run_to(self, t: float) -> "Market":
        """Run to a moment of world time."""
        while self.now < t:
            self.beat(until=t)
        return self

    def deed(self, body: str, verb: str, target: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Make a body do something, as someone who holds it would. A refusal comes back as data."""
        self.deeds.append({"t": self.now, "body": body, "verb": verb, "target": target, "params": dict(params or {})})
        try:
            done: dict[str, Any] = self.gm.act_as(
                self.ids[body], verb, self.ids.get(target, target), params=dict(params or {})
            )
        except Rejected as no:
            return {"ok": False, "code": no.code, "reason": no.reason, "hint": no.hint}
        return {**done, "ok": True}

    # ---- reading, with the host's eyes ----

    def eyes(self, body: str) -> Any:
        """A session that sees through one body, for reading only. There is one for each body.

        It has a fixed name. The engine's own names end in four random digits, and many of them in one world collide."""
        if body not in self._eyes:
            eid = self.ids[body]
            token = self.gm.invite("observer", label="views", principal=f"views-{eid}", limits={"as": eid})["token"]
            self._eyes[body] = self.engine.session_for_token(token)
        return self._eyes[body]

    def state(self, name: str) -> dict[str, Any]:
        state: dict[str, Any] = self.gm.inspect(self.ids[name])["state"]
        return state

    @property
    def books(self) -> dict[str, Any]:
        return self.state("Books")

    @property
    def settled(self) -> int:
        return len(self.closes)

    def events(self, *kinds: str) -> list[Event]:
        """Every event of these kinds, oldest first."""
        rows: list[Event] = self.gm.history(kinds=list(kinds), limit=100_000)
        return sorted(rows, key=lambda row: int(row["seq"]))

    # ---- the record, and the replay of one ----

    def record(self) -> dict[str, Any]:
        """Everything needed to run this again without the Lab. Plain JSON."""
        return {
            "format": "bitcoin-lab-world/record/1",
            "seed": self.seed,
            "changes": self.changes,
            "deeds": self.deeds,
            "answers": self.answers,
            "days": self.settled,
            "digests": self.digests(),
        }

    def digests(self) -> list[str]:
        """The state after each settled day, as the Lab's digest."""
        return [row["payload"]["after"] for row in self.events("day_settled")]


def recorded(answers: list[dict[str, Any]]) -> Answer:
    """An oracle that only reads out the recorded answers, in order, to exactly the recorded questions."""
    left = iter(answers)

    def answer(question: Mapping[str, Any]) -> dict[str, Any]:
        row = next(left, None)
        if row is None or row["question"] != question:
            raise ReplayMismatch(f"the record has no answer to {question.get('request')}")
        if "error" in row:
            raise BadQuestion(row["error"])
        data: dict[str, Any] = deepcopy(row["data"])
        return data

    return answer


def replay(record: Mapping[str, Any], workspace: Path) -> Market:
    """Run a record again. The Lab is not called: every answer comes from the record."""
    saved = json.loads(json.dumps(record))
    market = Market(workspace, answer=recorded(saved["answers"]), seed=saved["seed"]).configure(saved["changes"])
    for deed in saved["deeds"]:
        market.run_to(deed["t"])
        market.deed(deed["body"], deed["verb"], deed["target"], deed["params"])
    market.run(saved["days"])
    if market.digests() != saved["digests"]:
        raise ReplayMismatch("the replay ended in other states than the record")
    return market
