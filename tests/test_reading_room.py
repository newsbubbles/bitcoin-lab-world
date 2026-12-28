"""The blind test through a real seat: what the reader can do, and that nothing about the hidden case is in the room."""

import json
import re
import socket
from pathlib import Path
from typing import Any

import pytest
from embody.world import Rejected

from lab_world.blind.cases import digest
from lab_world.blind.researchers import RESEARCHERS
from lab_world.blind.trial import Refused, Spec, Trial, holds, honest
from lab_world.reading_room import OFFER, Chair, Door, ReadingRoom, Runner, report, served
from test_blind import key_for

SMALL = Spec("totals", bank_size=4)
WRONG: list[tuple[str, dict[str, Any]]] = [
    ("request", {}),
    ("request", {"first": 0}),
    ("request", {"first": "ten"}),
    ("request", {"first": 5, "last": 3}),
    ("request", {"first": 1, "last": 10**12}),
    ("request", {"first": [1], "last": None}),
    ("submit", {}),
    ("submit", {"branches": "C"}),
    ("submit", {"branches": ["E"]}),
    ("submit", {"branches": ["A"], "effect_pct": [2, 1]}),
    ("submit", {"branches": ["A"], "note": "x" * 1600}),
    ("submit", {"branches": ["A"], "truth": True}),
]


def quick(case: str = "D", draw: int = 2, spec: Spec = SMALL) -> Trial:
    return Trial(spec, key_for(spec, case, draw), in_world=False)


def everything(room: ReadingRoom) -> str:
    """The room's whole database as text."""
    return "\n".join(room.engine.store.conn.iterdump())


@pytest.mark.parametrize("name", RESEARCHERS)
def test_a_researcher_gets_the_same_through_the_seat(name: str, tmp_path: Path) -> None:
    spec = Spec("totals", bank_size=2)
    here, there = quick("C2", 1, spec), quick("C2", 1, spec)
    RESEARCHERS[name](here)
    chair = Chair(ReadingRoom(tmp_path, there))
    RESEARCHERS[name](chair)
    assert here.answer == there.answer
    assert here.log == there.log
    assert chair.session.perceive()["you"]["state"]["answered"] is True


def test_a_row_of_days_comes_at_once_and_stays_in_the_notebook(tmp_path: Path) -> None:
    trial = quick()
    chair = Chair(ReadingRoom(tmp_path, trial))
    pages = chair.ask("request", first="1", last=12)["data"]
    assert pages == quick().days(1, 12)
    assert trial.log == [{"request": [1, 12]}]
    notebook = chair.session.perceive()["you"]["state"]["notebook"]
    assert [notebook[str(day)] for day in range(1, 13)] == pages


def visit(case: str, folder: Path) -> tuple[str, str, Trial]:
    """One curious visit. Gives everything that the seat was shown, and the whole database after it."""
    trial = quick(case)
    room = ReadingRoom(folder, trial)
    chair, seen = Chair(room), list[Any]()
    for verb, args in WRONG:
        try:
            seen.append(chair.ask(verb, **args))
        except Refused as no:
            seen.append(str(no))
    for day in range(1, 13):
        seen.append(chair.request(day))
    seen.append(chair.submit({"branches": ["A"], "note": "a guess"}))
    try:
        seen.append(chair.request(1))
    except Refused as no:
        seen.append(str(no))
    seat = chair.session
    seen += [seat.perceive(), seat.history(limit=500), seat.find(limit=100), seat.summary(), seat.inspect("Desk")]
    return _plain(json.dumps(seen, default=str), trial), _plain(everything(room), trial), trial


def _plain(text: str, trial: Trial) -> str:
    """Without what is random or a time by design: the commitment, the two grants and their tokens, clocks."""
    text = text.replace(trial.commitment, "<commitment>")
    text = re.sub(r"\b(desk|reader)-[0-9a-f]{4}\b", r"\1", text)
    text = re.sub(r"\bg[0-9a-f]{8}\b", "<grant>", text)
    text = re.sub(r'("wall": |"lapses_in": )[0-9.e+-]+', r"\1<time>", text)
    lines = [line for line in text.split("\n") if not re.match(r'INSERT INTO "?(grant|grants|invite|invites)"?', line)]
    return re.sub(r"\b1[6-9]\d{8}\.\d+", "<time>", "\n".join(lines))


def test_two_cases_that_differ_only_behind_the_mask_leave_the_same_room(tmp_path: Path) -> None:
    seen, kept, one = visit("C2", tmp_path / "one")
    other_seen, other_kept, other = visit("D", tmp_path / "other")
    assert one.commitment != other.commitment
    assert seen == other_seen
    assert kept == other_kept
    assert visit("C", tmp_path / "third")[1] != kept, "the same comparison finds a case that the mask does show"


def test_nothing_sealed_is_ever_in_the_room(tmp_path: Path) -> None:
    trial = Trial(SMALL)
    room = ReadingRoom(tmp_path, trial)
    chair = Chair(room)
    before = everything(room)
    RESEARCHERS["by-list"](chair)
    text = before + everything(room)
    truth = report(trial)["truth"]
    sealed = [truth["key"], truth["nonce"], truth["release_sha256"], digest(truth["draw"]), *truth["days_sha256"]]
    assert not [secret for secret in sealed if secret in text]
    assert trial.commitment in text


def test_the_reader_cannot_do_the_desks_part(tmp_path: Path) -> None:
    trial = quick()
    chair = Chair(ReadingRoom(tmp_path, trial))
    seat = chair.session
    call = seat.act("request", "Desk", params={"first": 1})["result"]["request"]
    tries: list[Any] = [
        lambda: seat.answer(call, "C2"),
        lambda: seat.offer(OFFER),
        lambda: seat.patch("Reader", {"notebook": {"1": "mine"}}),
        lambda: seat.patch("Desk", {"oracle": None}),
        lambda: seat.set_rule("Desk", "keep"),
        lambda: seat.invite("oracle", entity="Desk", label="me"),
        lambda: seat.act_as("Desk", "submit", "Desk"),
        lambda: seat.create_world("Another"),
    ]
    for one in tries:
        with pytest.raises(Rejected):
            one()
    assert chair.runner.serve() == 1, "the real desk still answers"
    assert trial.log == [{"request": [1, 1]}]


def test_the_same_wrong_call_always_gets_the_same_words() -> None:
    class Silent:
        def offer(self, verbs: Any) -> Any: ...

        def wait(self, *, timeout: float) -> Any: ...

        def answer(self, request: int, text: str, data: Any = None, ok: bool = True) -> Any: ...

    runners = [Runner(Silent(), quick(case, draw)) for case in ("A", "C", "D") for draw in (0, 3)]
    for verb, args in [*WRONG, ("open", {}), ("", {"first": 1})]:
        replies = [runner.reply(verb, args) for runner in runners]
        assert all(reply == replies[0] and reply[2] is False and reply[1] is None for reply in replies), verb
    assert all(runner.trial.log == [] and runner.trial.answer is None for runner in runners)


def test_a_call_that_lapses_can_be_made_again(tmp_path: Path) -> None:
    trial = quick()
    room = ReadingRoom(tmp_path, trial)
    chair, start = Chair(room), room.engine.wall()
    chair.session.act("request", "Desk", params={"first": 1})
    room.engine.wall = lambda: start + 61
    assert chair.runner.serve() == 0
    kinds = [row["kind"] for row in chair.session.wait(timeout=0)["events"]]
    assert "oracle_lapsed" in kinds
    assert chair.request(1)["day"] == 1


def test_an_answer_that_was_taken_but_not_confirmed_is_still_frozen(tmp_path: Path) -> None:
    """The desk takes the answer, and the line fails before the reader hears of it. The second try must not count."""
    trial = quick()
    room = ReadingRoom(tmp_path, trial)
    chair = Chair(room)
    chair.session.act("submit", "Desk", params={"branches": ["A"]})
    call = chair.runner.line.wait(timeout=0)["calls"][0]
    chair.runner.reply(call["verb"], call["args"])
    assert chair.runner.serve() == 1
    assert trial.answer is not None
    with pytest.raises(Refused, match="frozen"):
        chair.submit({"branches": ["C", "C2", "D"]})
    assert trial.answer["branches"] == ["A"]


def test_the_report_opens_the_truth_only_after_the_answer(tmp_path: Path) -> None:
    trial = Trial(SMALL)
    with pytest.raises(Refused, match="sealed"):
        report(trial)
    RESEARCHERS["by-list"](Chair(ReadingRoom(tmp_path, trial)))
    done = json.loads(json.dumps(report(trial)))
    assert holds(done["commitment"], done["truth"])
    assert honest(done["truth"])
    assert done["score"]["same_set"] is True


def test_a_room_never_opens_on_a_taken_port(tmp_path: Path) -> None:
    """Else the reader could end up in the room of another test."""
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        with pytest.raises(RuntimeError, match="in use"), served(tmp_path, quick("C"), port=other.getsockname()[1]):
            pass


def test_a_mind_in_another_process_can_take_the_test(tmp_path: Path) -> None:
    trial = quick("C")
    with served(tmp_path, trial, port=8974) as (runner, invite):
        reader = Door("http://127.0.0.1:8974", invite["token"])
        assert reader.op("join")["you"]["state"]["briefing"]["commitment"] == trial.commitment
        for verb, args in (("request", {"first": 1, "last": 12}), ("submit", {"branches": ["C"]})):
            assert reader.op("act", verb=verb, target="Desk", params=args)["ok"]
            assert runner.serve(timeout=5) == 1
            answers = reader.op("wait", timeout=5, kinds=["oracle_answer"])["events"]
            assert answers[-1]["payload"]["ok"] is True
        with pytest.raises(Rejected):
            reader.answer(1, "C2")
    assert report(trial)["score"]["same_set"] is True
