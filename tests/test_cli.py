"""Every command, as somebody at a terminal runs it. The written reports must be what the code gives today."""

import json
import re
import subprocess
import sys
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from lab_world import acceptance, oracle
from lab_world.blind import calibration
from lab_world.blind.trial import Refused, Spec, Trial
from lab_world.branches import BRANCHES
from lab_world.cli import main
from lab_world.reading_room import Door
from lab_world.session import WORLD

DOCS = Path(__file__).parents[1] / "docs"


def test_the_opening_command_writes_the_opening_file(tmp_path: Path) -> None:
    assert main(["opening", "--out", str(tmp_path / "o.json")]) == 0
    made = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    assert made == json.loads((WORLD / "opening.json").read_text(encoding="utf-8"))


def test_a_saved_run_replays_without_the_lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file = tmp_path / "c.json"
    assert main(["run", "C", "--lively", "--days", "11", "--out", str(file)]) == 0

    def gone(*_: Any) -> None:
        raise AssertionError("the replay asked the Lab")

    monkeypatch.setattr(oracle, "step", gone)
    assert main(["replay", str(file)]) == 0
    record = json.loads(file.read_text(encoding="utf-8"))
    record["digests"][-1] = "0" * 64
    file.write_text(json.dumps(record), encoding="utf-8")
    assert main(["replay", str(file)]) == 1


def test_the_four_refusals_each_have_their_own_reason() -> None:
    found = acceptance.refusals()
    assert len(found) == 4
    for row in found:
        assert row["refused_with"] == row["must_be"], row["what"]
        assert row["anything_changed"] is False, row["what"]


@pytest.fixture(scope="module")
def written() -> dict[str, Any]:
    done: dict[str, Any] = json.loads((DOCS / "acceptance.json").read_text(encoding="utf-8"))
    return done


@pytest.mark.parametrize("name", BRANCHES)
def test_the_written_report_is_what_the_code_gives(name: str, written: dict[str, Any]) -> None:
    for lively, kind in ((False, "quiet"), (True, "lively")):
        _, _, fresh = acceptance._run((name, lively, written["days"]))
        assert json.loads(json.dumps(fresh)) == written[kind][name]


def test_the_written_pages_belong_to_their_data(written: dict[str, Any]) -> None:
    assert (DOCS / "acceptance.md").read_text(encoding="utf-8") == acceptance.markdown(written)
    table = json.loads((DOCS / "calibration.json").read_text(encoding="utf-8"))
    assert (DOCS / "calibration.md").read_text(encoding="utf-8") == calibration.markdown(table)


def test_one_bad_line_fails_the_report(written: dict[str, Any]) -> None:
    def broken(change: Any) -> bool:
        copy = json.loads(json.dumps(written))
        change(copy)
        return acceptance.passed(copy)

    assert broken(lambda r: None)
    assert not broken(lambda r: r["quiet"]["D"]["problems"].append("a coin is missing"))
    assert not broken(lambda r: r["lively"]["B"]["replay"].update(same_digests=False))
    assert not broken(lambda r: r["quiet"]["C"]["flows"]["ETF spot"].update(nobody=1))
    assert not broken(lambda r: r["refusals"][0].update(refused_with="no_target"))
    assert not broken(lambda r: r["refusals"][1].update(anything_changed=True))
    assert not broken(lambda r: r["refusals"].pop())
    assert not broken(lambda r: r["lively"].pop("E"))


def test_a_scored_case_is_used_once() -> None:
    trial = Trial(Spec("price", bank_size=2), in_world=False)
    twin = trial.again()
    twin.submit({"branches": []})
    assert trial.answer is None
    assert trial.log == []
    with pytest.raises(Refused, match="once"):
        Trial(Spec("price", bank_name="mine", bank_size=2, purpose="scored")).again()


@contextmanager
def runner_of(folder: Path, port: int, *more: str) -> Iterator[tuple[Any, Door]]:
    """The runner in one process, the room in a second, and the test as the reader in a third."""
    command = [sys.executable, "-m", "lab_world.cli", "test", "--mask", "totals", "--folder", str(folder)]
    command += ["--port", str(port), *more]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as runner:  # noqa: S603  (our own command)
        try:
            assert runner.stdout is not None
            line = next(line for line in runner.stdout if line.startswith("invite"))
            with urllib.request.urlopen(line.split()[1], timeout=20) as page:  # noqa: S310  (our own room)
                token = re.search(rb"Bearer ([\w-]+)", page.read())
            assert token is not None
            yield runner, Door(f"http://127.0.0.1:{port}", token[1].decode())
        finally:
            runner.kill()


def test_a_blind_test_from_the_terminal(tmp_path: Path) -> None:
    folder = tmp_path / "test"
    with runner_of(folder, 8975) as (runner, reader):
        briefing = reader.op("join")["you"]["state"]["briefing"]
        assert briefing == json.loads((folder / "commitment.json").read_text(encoding="utf-8"))
        assert reader.op("act", verb="submit", target="Desk", params={"branches": ["C2", "D"], "note": "a guess"})["ok"]
        heard = reader.op("wait", timeout=10, kinds=["oracle_answer"])["events"][-1]["payload"]["data"]["receipt"]
        assert not (folder / "report.json").exists()
        assert reader.op("act", verb="acknowledge", target="Desk", params={"receipt": heard})["ok"]
        assert runner.wait(timeout=60) == 0
    done = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    assert done["answer"]["branches"] == ["C2", "D"]
    kept = json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
    assert heard == kept["receipt"]
    check = ["check", str(folder / "report.json")]
    assert main(check) == 0
    assert main([*check, "--commitment", briefing["commitment"], "--receipt", kept["receipt"]]) == 0
    assert main([*check, "--receipt", "0" * 64]) == 1
    done["truth"]["branch"] = "A" if done["truth"]["branch"] != "A" else "C"
    (folder / "report.json").write_text(json.dumps(done), encoding="utf-8")
    assert main(["check", str(folder / "report.json")]) == 1
    assert main(["test", "--mask", "totals", "--folder", str(folder)]) == 2, "a used folder is never used again"


def test_without_the_receipt_said_back_there_is_no_score(tmp_path: Path) -> None:
    folder = tmp_path / "test"
    with runner_of(folder, 8976, "--patience", "0.05") as (runner, reader):
        reader.op("join")
        assert reader.op("act", verb="submit", target="Desk", params={"branches": ["A"]})["ok"]
        assert runner.wait(timeout=60) == 1
    assert not (folder / "report.json").exists()
    left = json.loads((folder / "unscored.json").read_text(encoding="utf-8"))
    assert set(left) == {"briefing", "commitment", "log", "answer", "receipt"}, "no truth, and no score"
    assert [list(row) for row in left["log"]] == [["submit"]]
    assert main(["check", str(folder / "unscored.json")]) == 1
