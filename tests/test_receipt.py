"""The truth stays sealed until the researcher has said its receipt back. From a review: a lost reply opened it."""

import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from conftest import DEPTH
from lab_world.blind.trial import Refused, Spec, Trial, receipt_of
from lab_world.blind.verify import checks
from lab_world.reading_room import Chair, ReadingRoom, report
from test_blind import key_for

SMALL = Spec("totals", bank_size=4)
ANSWER = {"branches": ["C2", "D"], "note": "a guess"}


def lose(chair: Chair, room: ReadingRoom, verb: str, **args: Any) -> None:
    """The desk does what was asked, and the call lapses before the reader hears of it."""
    trial, clock = room.trial, room.engine.wall
    does = getattr(trial, verb)

    def slowly(*given: Any) -> Any:
        done = does(*given)
        late = clock() + 61
        room.engine.wall = lambda: late
        return done

    setattr(trial, verb, slowly)
    try:
        chair.session.act(verb, "Desk", params=args)
        assert chair.runner.serve() == 1
    finally:
        delattr(trial, verb)


def seated(folder: Path, n: int = 0) -> tuple[Trial, ReadingRoom, Chair]:
    trial = Trial(SMALL, n.to_bytes(32, "big"), in_world=False)
    room = ReadingRoom(folder, trial)
    return trial, room, Chair(room)


def test_a_lost_receipt_keeps_the_truth_sealed(tmp_path: Path) -> None:
    """The review's own case: the answer is frozen, the reply lapses, and the reader has no receipt."""
    trial, room, chair = seated(tmp_path)
    chair.ask("request", first=1, last=12)
    lose(chair, room, "submit", **ANSWER)
    state = chair.session.perceive()["you"]["state"]
    assert trial.answer is not None
    assert (state["answered"], state["receipt"]) == (False, "")
    assert trial.receipt is not None
    assert trial.receipt not in json.dumps(chair.session.history(limit=500), default=str)
    for opens in (trial.open, trial.score, lambda: report(trial)):
        with pytest.raises(Refused, match="sealed"):
            opens()


def test_the_same_answer_again_gets_the_same_receipt(tmp_path: Path) -> None:
    trial, room, chair = seated(tmp_path)
    chair.ask("request", first=1, last=12)
    lose(chair, room, "submit", **ANSWER)
    kept, log = trial.receipt, json.dumps(trial.log)
    with pytest.raises(Refused, match="frozen"):
        chair.submit({**ANSWER, "branches": ["C"]})
    receipt = chair.submit(ANSWER)["receipt"]
    assert receipt == kept
    assert json.dumps(trial.log) == log, "a second try changes nothing"
    state = chair.session.perceive()["you"]["state"]
    assert (state["answered"], state["receipt"], state["acknowledged"]) == (True, receipt, False)
    chair.acknowledge(receipt)
    assert chair.session.perceive()["you"]["state"]["acknowledged"] is True
    done = json.loads(json.dumps(report(trial)))
    assert done["log"][-1] == {"acknowledged": receipt}
    assert receipt == receipt_of(trial.commitment, done["log"][:-1])
    assert all(checks(done, trial.commitment, receipt).values())


def test_only_the_exact_receipt_opens_the_truth() -> None:
    trial = Trial(SMALL, key_for(SMALL, "C", 2), in_world=False)
    with pytest.raises(Refused, match="no answer"):
        trial.acknowledge("0" * 64)
    receipt = trial.submit({"branches": ["C"]})["receipt"]
    for wrong in (None, "", True, "0" * 64, receipt[:-1], receipt.upper() + " ", [receipt], trial.commitment):
        with pytest.raises(Refused, match="not the receipt"):
            trial.acknowledge(wrong)
        with pytest.raises(Refused, match="sealed"):
            trial.open()
    trial.acknowledge(receipt)
    log = json.dumps(trial.log)
    trial.acknowledge(receipt)
    assert json.dumps(trial.log) == log, "saying it twice is saying it once"
    assert trial.open()["branch"] == "C"
    twin = trial.again()
    twin.submit({"branches": ["C"]})
    with pytest.raises(Refused, match="sealed"):
        twin.open()


def test_a_lost_reply_to_the_receipt_is_no_harm(tmp_path: Path) -> None:
    """Whoever says the receipt has it, so the truth may open even when the reader does not hear the last word."""
    trial, room, chair = seated(tmp_path)
    receipt = chair.submit(ANSWER)["receipt"]
    lose(chair, room, "acknowledge", receipt=receipt)
    assert all(checks(report(trial), trial.commitment, receipt).values())
    chair.acknowledge(receipt)
    assert chair.session.perceive()["you"]["state"]["acknowledged"] is True


def test_a_report_without_the_receipt_said_back_does_not_pass() -> None:
    trial = Trial(SMALL, key_for(SMALL, "C", 2), in_world=False)
    trial.acknowledge(trial.submit({"branches": ["C"]})["receipt"])
    done = json.loads(json.dumps(report(trial)))
    assert all(checks(done).values())
    for log in (done["log"][:-1], [*done["log"], done["log"][-1]], [done["log"][-1], done["log"][0]]):
        assert not checks({**done, "log": log})["the log is in order, and its pages are this case's"]


TRIES = st.lists(
    st.tuples(st.sampled_from(["submit", "other", "acknowledge", "wrong"]), st.booleans()), min_size=1, max_size=7
)


@settings(max_examples=40 * DEPTH)
@given(tries=TRIES, n=st.integers(0, 99))
def test_the_truth_opens_only_for_a_reader_who_has_the_receipt(
    tries: list[tuple[str, bool]], n: int, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Whatever is tried in whatever order, and whichever replies are lost."""
    trial, room, chair = seated(tmp_path_factory.mktemp("room"), n)
    has, said = "", False
    for what, lost in tries:
        verb = "submit" if what in {"submit", "other"} else "acknowledge"
        args: dict[str, Any] = {"receipt": has if what == "acknowledge" else "0" * 64}
        if verb == "submit":
            args = ANSWER if what == "submit" else {"branches": []}
        try:
            if lost:
                lose(chair, room, verb, **args)
            else:
                chair.ask(verb, **args)
        except Refused:
            pass
        chair.session.wait(timeout=0)
        said = said or bool(what == "acknowledge" and has)
        has = chair.session.perceive()["you"]["state"]["receipt"]
        assert has in {"", trial.receipt}
        if said:
            done = json.loads(json.dumps(report(trial)))
            assert all(checks(done, trial.commitment, has).values())
        else:
            with pytest.raises(Refused, match="sealed"):
                report(trial)
