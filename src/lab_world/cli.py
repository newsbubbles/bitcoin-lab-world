"""The command line: run a branch, replay a record, write the reports, and hold a blind test."""

import argparse
import json
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from bitcoin_lab.domain.parameters import DEFAULTS
from bitcoin_lab.engine.scenario import initialize

from lab_world import acceptance
from lab_world.audit import problems
from lab_world.blind import calibration
from lab_world.blind.mask import MASKS
from lab_world.blind.trial import Spec, Trial
from lab_world.blind.verify import checks
from lab_world.branches import BRANCHES, DAYS, branch
from lab_world.reading_room import report, served, unscored
from lab_world.session import Market, ReplayMismatch, replay

SEED = 42


def opening() -> dict[str, Any]:
    """The state before day 1 of the paper market, made by the Lab.

    Nothing leaks from a transfer in kind here: in this world, a coin only reaches the market when somebody sells it."""
    start = initialize({**DEFAULTS, "seed": SEED})
    return replace(start, mechanism=replace(start.mechanism, otc_leak_pct=0.0)).to_dict()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {path}")


def _json(value: Any) -> str:
    return json.dumps(value, indent=1, sort_keys=True) + "\n"


def _opening(args: argparse.Namespace) -> int:
    text = _json(opening())
    if args.out is None:
        print(text, end="")
    else:
        _write(args.out, text)
    return 0


def _run(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        market = Market(Path(folder), seed=args.seed).configure(branch(args.branch, args.lively)).run(args.days)
        for close in market.closes:
            state = close["snapshot"]["state"]
            line = f"day {state['day']:3}  ${state['price_usd']:>12,.2f}  depth {state['depth_usd_m']:7.1f}"
            fund = close["accounts"]["fund"]["sats"] / 1e8
            print(f"{line}  fund {fund:,.4f}")
        found = problems(market)
        _write(
            args.out or Path("runs") / f"{args.branch}{'-lively' if args.lively else ''}.json", _json(market.record())
        )
    print("\n".join(found) or "no problem found")
    return int(bool(found))


def _replay(args: argparse.Namespace) -> int:
    record = json.loads(args.record.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        try:
            market = replay(record, Path(folder))
        except ReplayMismatch as error:
            print(f"the replay went another way: {error}")
            return 1
    print(f"{market.settled} days again, with the same digests and without the Lab")
    return 0


def _report(args: argparse.Namespace) -> int:
    done = acceptance.build(workers=args.workers)
    _write(args.out / "acceptance.md", acceptance.markdown(done))
    _write(args.out / "acceptance.json", _json(done))
    good = acceptance.passed(done)
    print("every check passed" if good else "SOMETHING FAILED: read the report")
    return int(not good)


def _calibrate(args: argparse.Namespace) -> int:
    done = calibration.calibrate(keys=args.keys, bodies=not args.no_bodies, workers=args.workers)
    _write(args.out / "calibration.md", calibration.markdown(done))
    _write(args.out / "calibration.json", _json(done))
    return 0


def _test(args: argparse.Namespace) -> int:
    spec = Spec(args.mask, tier=args.tier, mode=args.mode, bank_name=args.bank, purpose=args.purpose)
    if args.folder.exists() and any(args.folder.iterdir()):
        print(f"{args.folder} is not empty. Give every test a folder of its own")
        return 2
    room = args.folder / "room"
    room.mkdir(parents=True)
    print("working out the case. This happens before the desk opens, so that no answer takes longer for one case")
    trial = Trial(spec)
    _write(args.folder / "commitment.json", _json(trial.briefing))
    with served(room, trial, port=args.port) as (runner, invite):
        print(f"commitment  {trial.commitment}")
        print(f"invite      {invite['link']}")
        print("waiting for one answer. Stopping now loses the test, because the truth is only in this process")
        sys.stdout.flush()
        while trial.answer is None:
            runner.serve(timeout=20)
        _write(args.folder / "receipt.json", _json({"commitment": trial.commitment, "receipt": trial.receipt}))
        print(f"receipt     {trial.receipt}")
        print(f"the truth stays sealed until the reader says this receipt back, for up to {args.patience:g} minutes")
        sys.stdout.flush()
        end = time.monotonic() + 60 * args.patience
        while not trial.acknowledged and (left := end - time.monotonic()) > 0:
            runner.serve(timeout=min(20, left))
    if not trial.acknowledged:
        _write(args.folder / "unscored.json", _json(unscored(trial)))
        print(
            "NOT SCORED: nobody said the receipt back, so nothing shows that the reader has it. The truth stayed sealed"
        )
        return 1
    done = report(trial)
    _write(args.folder / "report.json", _json(done))
    print(_json(done["score"]), end="")
    return 0


def _check(args: argparse.Namespace) -> int:
    done = checks(json.loads(args.report.read_text(encoding="utf-8")), args.commitment, args.receipt)
    for name, good in done.items():
        print(f"{'yes' if good else 'NO ':3}  {name}")
    if args.commitment is None or args.receipt is None:
        print("The report agrees with itself." if all(done.values()) else "Do not trust this report.")
        print("It cannot show that it was not rewritten as a whole. For that, give the commitment and the receipt that")
        print("somebody kept from before the truth was opened, with --commitment and --receipt.")
    return int(not all(done.values()))


def parser() -> argparse.ArgumentParser:
    """Every command and its options."""
    top = argparse.ArgumentParser(
        prog="lab-world", description="A paper market in Embody with the Bitcoin Lab inside it."
    )
    commands = top.add_subparsers(required=True, metavar="COMMAND")

    def command(name: str, does: Any, says: str) -> argparse.ArgumentParser:
        one = commands.add_parser(name, help=says, description=says)
        one.set_defaults(does=does)
        return one

    one = command("opening", _opening, "write the state before day 1, as the Lab makes it")
    one.add_argument("--out", type=Path, help="a file; without it, the state is printed")

    one = command("run", _run, "run one branch, check it and save its record")
    one.add_argument("branch", choices=BRANCHES)
    one.add_argument("--lively", action="store_true", help="let the trader and the miner decide for themselves")
    one.add_argument("--seed", default=str(SEED), help="seed of the trader's small orders")
    one.add_argument("--days", type=int, default=DAYS)
    one.add_argument("--out", type=Path, help="the record's file; without it, in runs/")

    one = command("replay", _replay, "run a saved record again without the Lab")
    one.add_argument("record", type=Path)

    for name, does, says in (
        ("report", _report, "run every branch and write the acceptance report"),
        ("calibrate", _calibrate, "give the scripted researchers many blind tests and write the table"),
    ):
        one = command(name, does, says)
        one.add_argument("--out", type=Path, default=Path("docs"), help="folder for the page and its JSON file")
        one.add_argument("--workers", type=int, default=6, help="how many processes")
    one.add_argument("--keys", type=int, default=100, help="tests for each researcher and mask")
    one.add_argument("--no-bodies", action="store_true", help="leave out the slow masks that need the whole world")

    one = command("test", _test, "hold one blind test: serve the reading room on this machine and wait for an answer")
    one.add_argument("--mask", choices=MASKS, required=True)
    one.add_argument("--folder", type=Path, required=True, help="a new folder that the researcher cannot read")
    one.add_argument("--mode", choices=("bank", "open"), default="bank")
    one.add_argument("--tier", type=int, choices=(0, 1), default=1)
    one.add_argument("--purpose", choices=("calibration", "scored"), default="calibration")
    one.add_argument("--bank", default="calibration", help="name of the published list. A scored test needs a new one")
    one.add_argument("--port", type=int, default=8973)
    one.add_argument(
        "--patience", type=float, default=60, help="minutes to wait for the receipt after the answer. Then no score"
    )

    one = command("check", _check, "work out a finished test again and compare all of it, as anyone can")
    one.add_argument("report", type=Path)
    one.add_argument("--commitment", help="the commitment that was published before the test")
    one.add_argument("--receipt", help="the receipt that the reader got for its answer")
    return top


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command. The exit code is 0 only when everything was right."""
    args = parser().parse_args(argv)
    done: int = args.does(args)
    return done


if __name__ == "__main__":
    raise SystemExit(main())
