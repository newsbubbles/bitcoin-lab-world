"""The reading room: a blind test taken from a seat in a second, small world.

The runner holds the trial and the truth, and stands outside that world as the oracle of its one desk. The world gets
the briefing, the observations that the reader asks for and the answer. It never gets the truth, not even at the end.

    room = ReadingRoom(folder, trial)      the world, with the briefing in it
    token = room.seat()                    a player's seat, for any researcher
    room.runner.serve()                    answer what the reader asked
"""

import json
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, Protocol

from embody.testing import built
from embody.world import Rejected

from lab_world.blind.trial import NOTE_CHARS, Refused, Trial

WORLD = Path(__file__).resolve().parents[2] / "worlds" / "reading-room"
WORLD_ID = "reading-room"
OFFER = [
    {
        "verb": "request",
        "doc": "Ask for the observations of one day, or of a row of days. They also go into your notebook",
        "params": {"first": "a day, such as 1", "last": "the last day of the row; leave it out for one day"},
        "timeout": 60,
    },
    {
        "verb": "submit",
        "doc": "Hand in your one answer. It cannot be changed, and the desk closes",
        "params": {
            "branches": "every branch that you cannot rule out, as a list such as ['A', 'C']; an empty one for unknown",
            "effect_pct": "[lowest, highest] effect on the event day's price in percent, against A; or leave it out",
            "note": f"why, in up to {NOTE_CHARS} characters; or leave it out",
        },
        "timeout": 60,
    },
    {
        "verb": "acknowledge",
        "doc": "Say the receipt of your answer back, once you have written it down. Only then can the truth be opened",
        "params": {"receipt": "the 64 characters that came back with your answer"},
        "timeout": 60,
    },
]
LIMITS = {"per_hour": 600, "max_open": 1, "max_chars": 20_000, "verbs": [str(verb["verb"]) for verb in OFFER]}
BROKEN = "the desk cannot read that"


class Line(Protocol):
    """The oracle's side of the desk: a session in this process, or a `Door` to a server."""

    def offer(self, verbs: list[dict[str, Any]]) -> dict[str, Any]: ...

    def wait(self, *, timeout: float) -> dict[str, Any]: ...

    def answer(self, request: int, text: str, data: Any = None, ok: bool = True) -> dict[str, Any]: ...


class Runner:
    """Answers the desk's calls from one trial."""

    def __init__(self, line: Line, trial: Trial) -> None:
        self.line = line
        self.trial = trial
        line.offer(OFFER)

    def serve(self, timeout: float = 0) -> int:
        """Answer every open call. Returns how many there were."""
        calls = self.line.wait(timeout=timeout).get("calls", [])
        for call in calls:
            text, data, ok = self.reply(call["verb"], call["args"])
            try:
                self.line.answer(call["request"], text, data=data, ok=ok)
            except Rejected:
                continue  # it lapsed while we worked: the reader was told so, and may ask again
            if ok and call["verb"] == "request":
                self.trial.handed(data[0]["day"], data[-1]["day"])  # the world took it into the reader's notebook
        return len(calls)

    def reply(self, verb: str, args: Mapping[str, Any]) -> tuple[str, Any, bool]:
        """The words, the observations or the receipt, and whether it worked. The words depend on the call alone."""
        try:
            if verb == "request":
                first, last = _day(args.get("first")), _day(args.get("last", args.get("first")))
                days = self.trial.look_up(first, last)
                return f"days {first} to {last}, also in your notebook (you.state.notebook)", days, True
            if verb == "submit":
                given = self.trial.submit(dict(args))
                says = (
                    "your answer is in, and no more days are handed out. Write this receipt down in notes of your own, "
                )
                return f"{says}then do `acknowledge` with it: {given['receipt']}", given, True
            if verb == "acknowledge":
                self.trial.acknowledge(args.get("receipt"))
                return "your receipt is acknowledged, and the test is over", None, True
        except Refused as no:
            return str(no), None, False
        return BROKEN, None, False


def _day(value: Any) -> Any:
    """A day written as text is the same day."""
    return int(value) if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) < 4 else value


class ReadingRoom:
    """The small world with one trial in it. Its files may be shown to anyone: no truth is in them."""

    def __init__(self, workspace: Path, trial: Trial, url: str | None = None) -> None:
        self.engine, self.gm = built(WORLD, workspace)
        if url is not None:
            self.engine.public_url = url
        self.trial = trial
        self.ids: dict[str, str] = {row["name"]: row["id"] for row in self.gm.find(limit=20)}
        self.gm.patch(self.ids["Reader"], {"brief": words(trial.briefing), "briefing": trial.briefing})
        invite = self.gm.invite("oracle", entity=self.ids["Desk"], label="desk", limits=LIMITS)
        self.desk_token: str = invite["token"]
        self.runner = Runner(self.session(self.desk_token), trial) if url is None else None

    def session(self, token: str) -> Any:
        """The session behind an invite's token, in this process."""
        found = self.engine.session_for_token(token)
        if found is None:
            raise ValueError("this invite does not work")
        return found

    def seat(self, label: str = "reader") -> dict[str, Any]:
        """An invite for the one chair: `token`, and a `link` when the room has an address."""
        invite: dict[str, Any] = self.gm.invite("player", entity=self.ids["Reader"], label=label)
        return invite


class Chair:
    """What a scripted researcher needs, done through a real player's seat and nothing else."""

    def __init__(self, room: ReadingRoom) -> None:
        if room.runner is None:
            raise ValueError("this room is served from another process")
        self.runner = room.runner
        self.session = room.session(room.seat()["token"])
        joined = self.session.join()
        self.session.wait(timeout=0)
        self.briefing: dict[str, Any] = joined["you"]["state"]["briefing"]

    def ask(self, verb: str, **args: Any) -> dict[str, Any]:
        """Do one verb on the desk, let the runner answer, and hear the answer."""
        sent = self.session.act(verb, "Desk", params=args)
        self.runner.serve()
        heard = self.session.wait(timeout=0, kinds=["oracle_answer"])["events"]
        answers = [row["payload"] for row in heard if row["payload"]["request"] == sent["result"]["request"]]
        if len(answers) != 1:
            raise RuntimeError("the desk did not answer")
        found: dict[str, Any] = answers[0]
        if not found["ok"]:
            raise Refused(found["text"])
        return found

    def request(self, day: Any) -> dict[str, Any]:
        page: dict[str, Any] = self.ask("request", first=day)["data"][0]
        return page

    def submit(self, answer: Any) -> dict[str, Any]:
        given: dict[str, Any] = self.ask("submit", **answer)["data"]
        return given

    def acknowledge(self, receipt: Any) -> None:
        self.ask("acknowledge", receipt=receipt)


class Door:
    """The oracle's side of a desk in a world that another process serves."""

    def __init__(self, base: str, token: str) -> None:
        if not base.startswith(("http://", "https://")):
            raise ValueError("an address starts with http:// or https://")
        self.base, self.token = base.rstrip("/"), token

    def op(self, name: str, **args: Any) -> dict[str, Any]:
        """One op. A refusal by the world comes back as `Rejected`, as it does in one process."""
        request = urllib.request.Request(  # noqa: S310  (the address was checked above)
            f"{self.base}/op/{name}",
            data=json.dumps(args).encode(),
            method="POST",
            headers={"Authorization": f"Bearer {self.token}", "content-type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as reply:  # noqa: S310
                out: dict[str, Any] = json.loads(reply.read())
        except urllib.error.HTTPError as error:
            out = {"ok": False, "reason": f"HTTP {error.code}", **json.loads(error.read() or b"{}")}
        if out.get("ok") is False:
            raise Rejected(str(out.get("reason")), hint=str(out.get("hint", "")))
        return out

    def offer(self, verbs: list[dict[str, Any]]) -> dict[str, Any]:
        return self.op("offer", verbs=verbs)

    def wait(self, *, timeout: float) -> dict[str, Any]:
        return self.op("wait", timeout=timeout)

    def answer(self, request: int, text: str, data: Any = None, ok: bool = True) -> dict[str, Any]:
        return self.op("answer", request=request, text=text, data=data, ok=ok)


@contextmanager
def served(workspace: Path, trial: Trial, port: int = 8973) -> Iterator[tuple[Runner, dict[str, Any]]]:
    """Serve the room on this machine for a mind in another process. Gives the runner and the reader's invite.

    The server is a process of its own and knows only the room. The truth stays in the process that calls this."""
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(
                f"port {port} is in use, perhaps by the room of an earlier test. Stop it or take another"
            )
    base = f"http://127.0.0.1:{port}"
    room = ReadingRoom(workspace, trial, url=f"{base}/mcp")
    invite, token = room.seat(), room.desk_token
    file = workspace / "embody.db"
    with closing(sqlite3.connect(file)) as copy:
        room.engine.store.conn.backup(copy)
    room.engine.store.close()
    command = [sys.executable, "-m", "embody.cli", "--db", str(file), "--world", WORLD_ID]
    command += ["serve", "--http", "--port", str(port), "--url", f"{base}/mcp", "--log-level", "error"]
    with (workspace / "server.log").open("wb") as log:
        server = subprocess.Popen(command, cwd=workspace, stdout=log, stderr=log)  # noqa: S603  (our own command)
        try:
            yield Runner(_open(Door(base, token), server), trial), invite
        finally:
            server.terminate()
            server.wait(timeout=20)


def _open(door: Door, server: "subprocess.Popen[bytes]", seconds: float = 40) -> Door:
    """The door, once the server behind it answers."""
    end = time.monotonic() + seconds
    while True:
        try:
            door.wait(timeout=0)
        except (urllib.error.URLError, ConnectionError) as error:
            if server.poll() is not None or time.monotonic() > end:
                raise RuntimeError("the room's server did not start: see server.log in its folder") from error
            time.sleep(0.2)
        else:
            return door


def words(briefing: Mapping[str, Any]) -> str:
    """The briefing in plain words, for the reader's own brief."""
    event, days = briefing["event"], briefing["days"]
    branches = " ".join(f"{name}: {what}." for name, what in briefing["branches"].items())
    listed = (
        f"The hidden case is one of a published list ({briefing['bank_size']} draws of "
        f"{briefing['bank_name']!r}, each with every branch). "
        if briefing["mode"] == "bank"
        else "The opening numbers and the daily background are a sealed draw from the ranges in your briefing. "
    )
    return (
        "You take a blind test about a simulated market. Exactly one of these happened on day "
        f"{event['day']}, with ${event['usd']:,}. {branches} {listed}"
        "Before anything else, write the commitment from you.state.briefing down in notes of your own, outside this "
        "world. "
        f"The desk shows, for each of {days} days: {briefing['shows']}. "
        f"Do `request` on the Desk with first=1 and last={days} to get all of it; it is then in your notebook "
        "(you.state.notebook). Work out which branches the evidence cannot rule out. "
        "Then do `submit` on the Desk, once, with that list. A list with every branch that fits is right, even when "
        "it is long: a shorter one claims more than the evidence shows. An empty list means unknown. "
        "You get a receipt for your answer, also in you.state.receipt. Write it down in the same notes. "
        "Then do `acknowledge` on the Desk with the receipt. The test only "
        "counts after that. If no receipt comes, do `submit` again with exactly the same answer. "
        "The exact rules are in you.state.briefing. Its commitment is the digest of the sealed truth, which is not in "
        "this world."
    )


def report(trial: Trial) -> dict[str, Any]:
    """Everything about a finished test, with the truth opened. For the runner's files, never for the room."""
    return {**unscored(trial), "truth": trial.open(), "score": trial.score()}


def unscored(trial: Trial) -> dict[str, Any]:
    """What there is to show of a test while its truth is sealed. Nothing in it says anything about the case."""
    return {
        "briefing": trial.briefing,
        "commitment": trial.commitment,
        "log": trial.log,
        "answer": trial.answer,
        "receipt": trial.receipt,
    }
