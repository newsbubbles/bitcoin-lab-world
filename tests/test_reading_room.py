"""The blind test through a real seat: what the reader can do, and that nothing about the hidden case is in the room."""

import json
import re
import socket
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from embody.world import Rejected
from hypothesis import given, settings
from hypothesis import strategies as st

from conftest import DEPTH
from lab_world.blind.cases import digest
from lab_world.blind.researchers import RESEARCHERS
from lab_world.blind.trial import Refused, Spec, Trial
from lab_world.blind.verify import checks
from lab_world.reading_room import OFFER, Chair, Door, ReadingRoom, Runner, report, served
from test_blind import hand_in, key_for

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
    ("acknowledge", {}),
    ("acknowledge", {"receipt": "0" * 64}),
]


def quick(case: str = "D", draw: int = 2, spec: Spec = SMALL) -> Trial:
    return Trial(spec, key_for(spec, case, draw), in_world=False)


def everything(room: ReadingRoom) -> str:
    """The room's whole database as text."""
    return "\n".join(room.engine.store.conn.iterdump())


@pytest.mark.parametrize("name", RESEARCHERS)
def test_a_researcher_gets_the_same_through_the_seat(name: str, tmp_path: Path) -> None:
    spec = Spec("totals", bank_size=2)
    here, there = (Trial(spec, key_for(spec, "C2", 1), "nonce", in_world=False) for _ in range(2))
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
    assert trial.log == [{"request": [1, 12]}, {"handed": [1, 12], "sha256": digest(pages)}]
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
    after: list[tuple[str, dict[str, Any]]] = [
        ("request", {"first": 1}),
        ("submit", {"branches": ["C"]}),
        ("submit", {"branches": ["A"], "note": "a guess"}),
        ("acknowledge", {"receipt": "0" * 64}),
        ("acknowledge", {"receipt": trial.receipt}),
    ]
    for verb, args in after:
        try:
            seen.append(chair.ask(verb, **args))
        except Refused as no:
            seen.append(str(no))
    assert trial.acknowledged
    seat = chair.session
    seen += [seat.perceive(), seat.history(limit=500), seat.find(limit=100), seat.summary(), seat.inspect("Desk")]
    return _plain(json.dumps(seen, default=str), trial), _plain(everything(room), trial), trial


def _plain(text: str, trial: Trial) -> str:
    """Without what is random or a time by design: commitment, receipt, the two grants and their tokens, clocks."""
    text = text.replace(trial.commitment, "<commitment>")
    if trial.receipt is not None:
        text = text.replace(trial.receipt, "<receipt>")
    text = re.sub(r"\b(desk|reader)-[0-9a-f]{4}\b", r"\1", text)
    text = re.sub(r"\bg[0-9a-f]{8}\b", "<grant>", text)
    text = re.sub(r'("wall": |"lapses_in": )[0-9.e+-]+', r"\1<time>", text)
    lines = [line for line in text.split("\n") if not re.match(r'INSERT INTO "?(grant|grants|invite|invites)"?', line)]
    # Some versions of SQLite write a clock as 1798470942.677, and others as 1.798470942677e+09.
    return re.sub(r"\b1([6-9]\d{8}\.\d+|\.[6-9]\d+e\+09)\b", "<time>", "\n".join(lines))


@pytest.mark.parametrize("clock", ["1798470942.6774297", "1.79847094267742967e+09", "1.798470939438835145e+09"])
def test_a_clock_is_left_out_however_sqlite_writes_it(clock: str) -> None:
    """The comparison below may leave out clocks, and nothing else: a price or a total has to stay."""
    trial = quick()
    assert _plain(f"VALUES('desk',{clock},0.0);", trial) == "VALUES('desk',<time>,0.0);"
    for number in ("45250.87", "906026265000.0", "9.0602626500000003e+11", "1.7984709426774297e+08"):
        assert number in _plain(f"VALUES({number});", trial)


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
    assert [list(row) for row in trial.log] == [["request"], ["handed", "sha256"]]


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
    assert trial.log == [], "the call never came to the desk"
    assert chair.request(1)["day"] == 1
    assert trial.log[-1]["handed"] == [1, 1]


def test_an_answer_that_comes_too_late_hands_nothing_over(tmp_path: Path) -> None:
    """The desk looks the pages up, and the call lapses before the world takes them."""
    trial = quick("C")
    room = ReadingRoom(tmp_path, trial)
    chair, start, look_up = Chair(room), room.engine.wall(), trial.look_up

    def slowly(first: int, last: int) -> list[dict[str, Any]]:
        room.engine.wall = lambda: start + 61
        return look_up(first, last)

    trial.look_up = slowly  # type: ignore[method-assign]
    chair.session.act("request", "Desk", params={"first": 1, "last": 12})
    assert chair.runner.serve() == 1
    assert [list(row) for row in trial.log] == [["request"]], "asked, and never handed over"
    assert chair.session.perceive()["you"]["state"]["notebook"] == {}
    hand_in(chair, {"branches": ["C"]})
    done = report(trial)
    assert done["score"]["days"]["read"] == []
    assert all(checks(done).values())


def test_pages_that_never_arrived_are_no_evidence(tmp_path: Path) -> None:
    trial = quick("C")
    room = ReadingRoom(tmp_path, trial)
    chair, start = Chair(room), room.engine.wall()
    chair.session.act("request", "Desk", params={"first": 1, "last": 12})
    room.engine.wall = lambda: start + 61
    chair.runner.serve()
    hand_in(chair, {"branches": ["C"]})
    done = report(trial)
    assert chair.session.perceive()["you"]["state"]["notebook"] == {}
    assert done["score"]["days"]["read"] == []
    assert done["score"]["read"]["unsupported_certainty"] == ["A", "C2", "D"]
    assert done["score"]["offered"]["same_set"], "right, and it could not know"
    assert all(checks(done).values())


STEPS = st.lists(
    st.tuples(st.sampled_from(["taken", "taken", "lapsed", "wrong"]), st.integers(1, 12), st.integers(0, 11)),
    max_size=5,
)


@settings(max_examples=8 * DEPTH)
@given(steps=STEPS, branches=st.sets(st.sampled_from(["A", "C", "C2", "D"])), n=st.integers(0, 99))
def test_the_evidence_is_what_stands_in_the_notebook(
    steps: list[tuple[str, int, int]], branches: set[str], n: int, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Whatever a reader asks for and whatever fails on the way, it is judged by the pages that it has."""
    trial = Trial(SMALL, n.to_bytes(32, "big"), in_world=False)
    room = ReadingRoom(tmp_path_factory.mktemp("room"), trial)
    chair = Chair(room)
    for how, first, more in steps:
        if how == "wrong":
            with pytest.raises(Refused):
                chair.ask("request", first=first, last=first - 1)
            continue
        chair.session.act("request", "Desk", params={"first": first, "last": min(12, first + more)})
        if how == "lapsed":
            late = room.engine.wall() + 61
            room.engine.wall = lambda late=late: late
        chair.runner.serve()
        chair.session.wait(timeout=0)
    receipt = hand_in(chair, {"branches": sorted(branches)})
    notebook = chair.session.perceive()["you"]["state"]["notebook"]
    done = json.loads(json.dumps(report(trial)))
    assert done["score"]["days"]["read"] == sorted(int(day) for day in notebook)
    assert all(checks(done, trial.commitment, receipt).values())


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
    assert all(checks(done).values())
    assert done["score"]["read"]["same_set"] is True


@pytest.fixture(scope="module")
def finished() -> dict[str, Any]:
    trial = Trial(SMALL, key_for(SMALL, "C", 2), "nonce", in_world=False)
    trial.days(1, 9)
    trial.request(10)
    hand_in(trial, {"branches": ["C"], "effect_pct": [0, 2], "note": "a purchase"})
    done: dict[str, Any] = json.loads(json.dumps(report(trial)))
    assert all(checks(done, trial.commitment, trial.receipt).values())
    return done


def test_a_changed_answer_does_not_pass_the_check(finished: dict[str, Any]) -> None:
    """From a review: the answer and its line in the log became A, the old score stayed, and the check said yes."""
    changed = deepcopy(finished)
    changed["answer"]["branches"] = changed["log"][-2]["submit"]["branches"] = ["A"]
    failed = {name for name, good in checks(changed).items() if not good}
    assert failed == {"the receipt is for this log and this answer", "the score follows from all this"}


def test_a_report_that_was_rewritten_as_a_whole_needs_the_kept_receipt(finished: dict[str, Any]) -> None:
    """No report can prove by itself when it was written. The copy that the reader holds can."""
    forger = Trial(SMALL, bytes.fromhex(finished["truth"]["key"]), "nonce", in_world=False)
    forger.days(1, 12)
    hand_in(forger, {"branches": ["A"]})
    forged = json.loads(json.dumps(report(forger)))
    assert all(checks(forged).values())
    assert not all(checks(forged, receipt=finished["receipt"]).values())
    other = Trial(SMALL, bytes.fromhex(finished["truth"]["key"]), "another nonce", in_world=False)
    hand_in(other, {"branches": []})
    assert not all(checks(json.loads(json.dumps(report(other))), commitment=finished["commitment"]).values())


def leaves(value: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """The path of every part of a report, the branches of the tree included."""
    rows = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, item in rows:
        yield (*path, key)
        yield from leaves(item, (*path, key))


@given(data=st.data())
def test_no_part_of_a_report_can_be_changed(data: st.DataObject, finished: dict[str, Any]) -> None:
    changed = deepcopy(finished)
    *way, last = data.draw(st.sampled_from(list(leaves(finished))))
    spot: Any = changed
    for key in way:
        spot = spot[key]
    if data.draw(st.booleans()):
        del spot[last]
    else:
        spot[last] = data.draw(ANYTHING.filter(lambda new: json.dumps(new) != json.dumps(spot[last])))
    assert not all(checks(changed).values()), (way, last)


ANYTHING = st.one_of(
    st.sampled_from([None, True, False, "", "A", [], {}, 0, -1, 1.5, float("nan"), [1, 1], ["A"], [0, 10**9]]),
    st.integers(-3, 14),
    st.text(max_size=5),
)


@given(rubbish=st.recursive(ANYTHING, lambda part: st.lists(part) | st.dictionaries(st.text(max_size=4), part)))
def test_rubbish_is_no_report(rubbish: Any, finished: dict[str, Any]) -> None:
    assert not all(checks(rubbish).values())
    assert not all(checks({**finished, "log": rubbish}).values())
    assert not all(checks({**finished, "truth": rubbish}).values())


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
        steps: list[tuple[str, dict[str, Any]]] = [
            ("request", {"first": 1, "last": 12}),
            ("submit", {"branches": ["C"]}),
            ("acknowledge", {}),
        ]
        for verb, args in steps:
            if verb == "acknowledge":
                args["receipt"] = reader.op("perceive")["you"]["state"]["receipt"]
            assert reader.op("act", verb=verb, target="Desk", params=args)["ok"]
            assert runner.serve(timeout=5) == 1
            answers = reader.op("wait", timeout=5, kinds=["oracle_answer"])["events"]
            assert answers[-1]["payload"]["ok"] is True
        with pytest.raises(Rejected):
            reader.answer(1, "C2")
    assert report(trial)["score"]["read"]["same_set"] is True
