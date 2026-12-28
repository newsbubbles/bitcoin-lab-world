"""The acceptance experiment as one report: run every branch, check it, replay it, and write down what came out."""

import json
import tempfile
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from typing import Any

from lab_world.audit import problems
from lab_world.branches import BRANCHES, DAYS, GATE, branch, merged
from lab_world.session import WORLD, Market, replay
from lab_world.study import CUTOFFS, histories, table

FORMAT = "bitcoin-lab-world/acceptance/1"
COHORTS = ("sticky", "active", "inst", "miner", "dealer")
SHOWN_DAYS = (GATE, DAYS)
VIEW_DAYS = 12
VIEWED = ("C", "C2", "D")
"""The branches whose identified sets are printed. The JSON file has all of them."""
POSITIONS = 12
"""Positions of the Lab's random generator for the matched comparison."""
MORNING = 6 * 3600 + 60
ACCEPTED = "accepted"

Json = dict[str, Any]


def _run(job: tuple[str, bool, int]) -> tuple[str, bool, Json]:
    name, lively, days = job
    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        market = Market(Path(folder) / "run").configure(branch(name, lively)).run(days)
        wrong = problems(market)
        again = replay(market.record(), Path(folder) / "again")
        settled = [row["payload"] for row in market.events("day_settled")]
        states = {str(day): _state(market.closes[day - 1]) for day in SHOWN_DAYS if day <= days}
        return (
            name,
            lively,
            {
                "states": states,
                "days_checked": len(settled),
                "problems": wrong,
                "replay": {"same_digests": again.digests() == market.digests(), "last": market.digests()[-1]},
                "flows": _flows(settled),
                "refused": [
                    {k: row["payload"].get(k) for k in ("day", "account", "order_kind", "code")}
                    for row in market.events("order_refused")
                ],
                "fund_btc": [close["accounts"]["fund"]["sats"] / 1e8 for close in market.closes],
            },
        )


def _state(close: Mapping[str, Any]) -> Json:
    state = close["snapshot"]["state"]
    return {key: state[key] for key in ("price_usd", "depth_usd_m", "holdings_btc", "realized_cap_usd")}


def _flows(settled: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, int]]:
    """For each flow, who was behind it and on how many days it was not zero."""
    out: dict[str, dict[str, int]] = {}
    for day in settled:
        for flow in day["flows"]:
            if flow["usd_m"] == 0:
                continue
            for one in flow["by"] or ["nobody"]:
                who = one.rsplit("-", 1)[0]
                names = out.setdefault(flow["label"], {})
                names[who] = names.get(who, 0) + 1
    return out


def _start(n: int) -> Json:
    """The usual opening at another position of the generator. Spread with SHA-256, because nearby seeds begin alike."""
    word = int.from_bytes(sha256(f"lab-world position {n}".encode()).digest()[:4], "big")
    opening: Json = json.loads((WORLD / "opening.json").read_text(encoding="utf-8"))
    return {**opening, "rng_word": word}


def _null(job: tuple[str, int]) -> tuple[str, int, float, float]:
    name, n = job
    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        market = Market(Path(folder), seed=str(n)).configure(
            merged(branch(name, lively=True), {"Books": {"snapshot": _start(n)}})
        )
        market.run(GATE)
        before, after = (close["snapshot"]["state"]["price_usd"] for close in market.closes[-2:])
        return name, n, before, after


def refusals() -> list[Json]:
    """The four orders that must not go through. Each one must fail for its own reason, not for just any."""
    out = []

    def tried(what: str, must_be: str, said: str, before: Any, after: Any) -> None:
        out.append({"what": what, "must_be": must_be, "refused_with": said, "anything_changed": before != after})

    with tempfile.TemporaryDirectory(prefix="lab-world-", ignore_cleanup_errors=True) as folder:
        floor = Market(Path(folder) / "floor").run_to(MORNING)
        before = floor.books
        no = floor.deed("Active Trader", "buy", "Dealing Desk", {"usd": 5_000_000})
        tried("a purchase without the cash", "not_enough_cash", no.get("code", ACCEPTED), before, floor.books)

        floor.deed("Fund", "transfer_in_kind", "Fund custody line", {"usd": 100})
        floor.deed("Policy Office", "go", "Trading Floor")
        floor.run_to(floor.now + 3600)
        note = floor.state("Fund")["seen"]["order transfer_in_kind"]["value"]
        code = ACCEPTED if note["accepted"] else note["code"]
        tried("a transfer before the gate", "gate_closed", code, before, floor.books)

        no = floor.deed("Policy Office", "buy", "Dealing Desk", {"usd": 100})
        tried("an order by the policy office", "no_account", no.get("code", ACCEPTED), before, floor.books)

        plans = branch("D")
        plans["Custodian"] = {"config": {"confirms": False}}
        alone = Market(Path(folder) / "alone").configure(plans).run(GATE - 1)
        before = _coins(alone)
        while not alone.books["requests"]:
            alone.beat()
        alone.run(GATE)
        code = "still waiting at the close" if not alone.events("day_settled")[-1]["payload"]["in_kind"] else ACCEPTED
        what = "a transfer that the custodian does not confirm"
        tried(what, "still waiting at the close", code, before, _coins(alone))
    return out


def _coins(market: Market) -> dict[str, int]:
    return {name: account["sats"] for name, account in market.books["accounts"].items()}


def build(days: int = DAYS, workers: int = 6) -> Json:
    """Run everything. About a minute on an ordinary computer."""
    jobs = [(name, lively, days) for lively in (False, True) for name in BRANCHES]
    with ProcessPoolExecutor(workers) as pool:
        runs, nulls = (
            pool.map(_run, jobs),
            pool.map(_null, [(name, n) for n in range(POSITIONS) for name in ("A", "C")]),
        )
        refused = pool.submit(refusals)
        done: dict[bool, Json] = {False: {}, True: {}}
        for name, lively, row in runs:
            done[lively][name] = row
        prices = {(name, n): (before, after) for name, n, before, after in nulls}
        no = refused.result()
    bank = histories({name: branch(name) for name in BRANCHES}, VIEW_DAYS, workers=workers)
    return {
        "format": FORMAT,
        "days": days,
        "gate_day": GATE,
        "quiet": done[False],
        "lively": done[True],
        "refusals": no,
        "matched": [
            {
                "position": n,
                "effect_pct": 100 * (prices["C", n][1] / prices["A", n][1] - 1),
                "day_over_day_pct": 100 * (prices["C", n][1] / prices["C", n][0] - 1),
                "null_day_over_day_pct": 100 * (prices["A", n][1] / prices["A", n][0] - 1),
            }
            for n in range(POSITIONS)
        ],
        "views": {name: table(name, bank) for name in BRANCHES},
    }


def passed(report: Mapping[str, Any]) -> bool:
    """Whether every check of the report came out as it must."""
    runs = [*report["quiet"].values(), *report["lively"].values()]
    whole = all(set(report[kind]) == set(BRANCHES) for kind in ("quiet", "lively")) and len(report["refusals"]) == 4
    return (
        whole
        and all(not run["problems"] and run["replay"]["same_digests"] for run in runs)
        and all("nobody" not in who for run in runs for who in run["flows"].values())
        and all(row["refused_with"] == row["must_be"] and not row["anything_changed"] for row in report["refusals"])
    )


# ---- the page ----


def rows(head: Sequence[str], body: Sequence[Sequence[str]]) -> str:
    """A Markdown table."""
    lines = [head, ["---"] * len(head), *body]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def _change(value: float, form: str, unit: str = "") -> str:
    """A plain 0 means exactly equal, and not only small."""
    return "0" if value == 0 else format(value, form) + unit


def _against_a(runs: Mapping[str, Any], day: int) -> str:
    base = runs["A"]["states"][str(day)]
    body = []
    for name in BRANCHES:
        run = runs[name]
        now = run["states"][str(day)]
        coins = [round(now["holdings_btc"][who] - base["holdings_btc"][who]) for who in COHORTS]
        body.append(
            [
                name,
                _change(100 * (now["price_usd"] / base["price_usd"] - 1), "+.3f", "%"),
                *(f"{c:+,}" if c else "0" for c in coins),
                _change((now["realized_cap_usd"] - base["realized_cap_usd"]) / 1e6, "+,.1f"),
                f"{now['depth_usd_m']:.1f}",
            ]
        )
    return rows(["Branch", "Price", *(f"{who} BTC" for who in COHORTS), "Realized cap ($M)", "Depth ($M)"], body)


def _checks(report: Mapping[str, Any]) -> str:
    body = []
    for name in BRANCHES:
        for kind in ("quiet", "lively"):
            run = report[kind][name]
            body.append(
                [
                    name,
                    kind,
                    str(run["days_checked"]),
                    "none" if not run["problems"] else "; ".join(run["problems"]),
                    "same digests" if run["replay"]["same_digests"] else "DIFFERENT",
                ]
            )
    return rows(["Branch", "Bodies", "Days checked", "Problems found", "Replay without the Lab"], body)


def _behind(report: Mapping[str, Any]) -> str:
    who: dict[str, dict[str, int]] = {}
    for kind in ("quiet", "lively"):
        for run in report[kind].values():
            for label, names in run["flows"].items():
                for name, days in names.items():
                    found = who.setdefault(label, {})
                    found[name] = found.get(name, 0) + days
    body = [
        [label, ", ".join(f"{name} ({n:,})" for name, n in sorted(names.items()))]
        for label, names in sorted(who.items())
    ]
    return rows(["Flow", "Who was behind it (days, all branches together)"], body)


def _refused_in_f(report: Mapping[str, Any]) -> str:
    body = []
    for name in ("F-gate-late", "F-gate-never", "F-cash-late"):
        run = report["quiet"][name]
        first = run["fund_btc"][0]
        got = next((str(day) for day, btc in enumerate(run["fund_btc"], start=1) if btc > first), "never")
        codes = sorted({row["code"] for row in run["refused"]})
        body.append([name, str(len(run["refused"])), ", ".join(codes) or "none", got])
    return rows(["Branch", "Refused orders", "Reasons", "Day on which the fund got coins"], body)


def _sets(found: Sequence[Mapping[str, Any]]) -> str:
    bodies: dict[str, list[str]] = {}
    for row in found:
        bodies.setdefault(row["body"], []).append(
            "all" if len(row["open"]) == len(BRANCHES) else "none" if not row["open"] else ", ".join(row["open"])
        )
    return rows(["Body", *CUTOFFS], [[body, *cells] for body, cells in bodies.items()])


def markdown(report: Mapping[str, Any]) -> str:
    """The report as a page. Every number on it comes from the runs."""
    matched = rows(
        ["Start", "C against its own A", "C, day 10 against day 9", "A, day 10 against day 9"],
        [
            [
                str(r["position"]),
                *(f"{r[k]:+.3f}%" for k in ("effect_pct", "day_over_day_pct", "null_day_over_day_pct")),
            ]
            for r in report["matched"]
        ],
    )
    refused = rows(
        ["Tried", "What the desk said", "Did it change anything"],
        [[r["what"], f"`{r['refused_with']}`", "YES" if r["anything_changed"] else "no"] for r in report["refusals"]],
    )
    differences = "\n\n".join(
        f"**Day {day}**, bodies {kind}:\n\n{_against_a(report[kind], day)}"
        for kind in ("quiet", "lively")
        for day in SHOWN_DAYS
        if day <= report["days"]
    )
    sets = "\n\n".join(f"**What really happened: {name}**\n\n{_sets(report['views'][name])}" for name in VIEWED)
    return f"""# Acceptance report

Written by `lab-world report`. Do not edit it by hand: run the command again.

Result: **{"every check passed" if passed(report) else "SOMETHING FAILED, see below"}**. These numbers describe a synthetic
model with chosen settings. They are not findings about a real market, and passing checks do not make them so.

## What the branches change

All branches start from one snapshot, one seed and the same Lab draws. Each value is the difference from A **on the same
day**, except depth, which is the value itself. A plain 0 is exactly equal. In the quiet runs the trader and the miner do nothing of their own, so the
market does exactly what the Lab does alone with the same inputs. In the lively runs they decide for themselves.

{differences}

## Orders that must not go through

{refused}

In the F branches the fund places the order of C, but the gate or the cash is late or never comes:

{_refused_in_f(report)}

## Checks of every day

After each day an independent check reads the books and the log. It looks at cash to the cent, the coins of every named
account to the satoshi, balances below zero, and a named cause behind every flow. It also asks the Lab each question again.
Then the saved run is replayed, with every answer from the record and none from the Lab.

{_checks(report)}

## Who was behind each flow

"Lab mechanism" is written where the Lab makes a flow by its own rule and no body decided it.

{_behind(report)}

## Matched and unmatched comparison

The lively bodies again, up to the event day, from {POSITIONS} positions of the Lab's random generator and with other small orders of the
trader. The first column compares each run with its own twin that had no purchase. The other two compare a day with the day
before, as somebody would who has no twin. The calibration page does the same for 200 opening books.

{matched}

## What each body could tell apart

The branches as one closed list, and the last question for each body: which of them fit everything that it has perceived so
far? The moments are those of day {GATE}. The sets are exact for this list of {len(BRANCHES)} runs and for nothing else. The JSON file has the
table for every branch, and the observation that ruled out each one.

These are normalized observations, without the engine's own event numbers. A raw seat of this world shows those as well, and they
can tell a little more: see [the world's page](world.md).

{sets}
"""
