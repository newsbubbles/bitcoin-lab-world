"""What each body could tell apart, from runs of the world itself: the three controls of the reviewer and the table."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from lab_world.audit import problems
from lab_world.branches import GATE, branch, merged
from lab_world.session import DAY, Market
from lab_world.study import BODIES, CUTOFFS, Bank, histories, table
from lab_world.views import UNKNOWN, History, Observation, history, identified

GATE_DAY = (GATE - 1) * DAY
CLOSE = GATE_DAY + 16 * 3600
CASES = ("A", "B", "C", "C2", "D", "E", "E0")


@pytest.fixture(scope="module")
def bank() -> Mapping[str, Mapping[str, History]]:
    """Body, then case, to history."""
    runs = histories({case: branch(case) for case in CASES}, days=30)
    return {body: {case: runs[case][body] for case in CASES} for body in BODIES}


def test_who_can_tell_a_purchase_from_a_gift(bank: Mapping[str, Mapping[str, History]]) -> None:
    """C2 and D give the same price on every day. Only those who had a part in it can tell them apart."""
    pair = lambda body: identified(body, bank[body]["C2"], {k: bank[body][k] for k in ("C2", "D")})  # noqa: E731
    for body in ("Visitor", "Active Trader", "Miner", "Market Maker"):
        assert pair(body).at(30 * DAY) == {"C2", "D"}, body
    assert pair("Fund").ruled[0].provenance == "own plan"
    assert pair("Long-Term Holder").ruled[0].provenance == "own plan"
    # The custodian's rule is set to confirm in D alone, so its own standing orders tell it.
    assert pair("Custodian").ruled[0].provenance == "own plan"


def test_a_raw_seat_shows_more_than_the_sets_allow(tmp_path: Path) -> None:
    """A known limit of the engine. The sets are about normalized observations, and a raw seat here is no blind test.

    The engine numbers all events of a world in one row. The visitor sees the same in both cases, and the numbers on it
    differ. If this test fails, the engine may have changed: then the limit in `docs/world.md` can perhaps go."""
    raw, seen = [], []
    for case in ("C2", "D"):
        market = Market(tmp_path / case).configure(branch(case)).run(GATE + 1)
        seen.append(history(market, "Visitor"))
        token = market.gm.invite("player", entity=market.ids["Visitor"], label="visitor")["token"]
        seat = market.engine.session_for_token(token)
        assert seat is not None
        seat.join()
        raw.append([row["seq"] for row in seat.history(limit=1000)])
    assert seen[0] == seen[1]
    assert len(raw[0]) == len(raw[1])
    assert raw[0] != raw[1]


def test_the_price_tells_a_visitor_only_after_the_close(bank: Mapping[str, Mapping[str, History]]) -> None:
    found = identified("Visitor", bank["Visitor"]["C"], bank["Visitor"])
    assert found.at(GATE_DAY) == {"B", "C", "C2", "D", "E", "E0"}, "the notice on day 3 rules out A and no more"
    assert found.at(CLOSE - 1) == {"B", "C", "C2", "D", "E", "E0"}
    assert found.at(CLOSE) == {"C"}
    assert {row.provenance for row in found.ruled if row.t == CLOSE} == {"public report"}


def test_a_body_without_a_wire_in_time_learns_the_price_from_its_own_statement(
    bank: Mapping[str, Mapping[str, History]],
) -> None:
    """The mine's statement comes 20 minutes before its news wire. What its sale paid shows the day's price."""
    late = identified("Miner", bank["Miner"]["C"], bank["Miner"])
    assert late.at(CLOSE + 599) == {"B", "C", "C2", "D", "E", "E0"}
    assert late.at(CLOSE + 600) == {"C"}
    assert {row.provenance for row in late.ruled if row.t == CLOSE + 600} == {"receipt"}


def test_some_things_stay_open_for_good(bank: Mapping[str, Mapping[str, History]]) -> None:
    found = identified("Visitor", bank["Visitor"]["B"], bank["Visitor"])
    assert found.at(30 * DAY) == {"B", "C2", "D"}


SAME: Any = {"Custodian": {"config": {"confirms": True}}, "Long-Term Holder": {"config": {"agrees": True}}}
"""The custodian always would confirm. So its own standing orders do not tell it which case it is in."""
SLOW: Any = {"Fund custody line": {"delay_s": 7200}}


def test_a_receipt_separates_equivalent_cases_when_it_arrives() -> None:
    """Control one. B and D have the same price and depth on every day. The paper on the desk differs, once it comes."""
    cases = {
        "B": merged(branch("B"), SAME),
        "D": merged(branch("D"), SAME),
        "B, slow line": merged(branch("B"), SAME, SLOW),
        "D, slow line": merged(branch("D"), SAME, SLOW),
    }
    seen = {case: rows["Custodian"] for case, rows in histories(cases, GATE + 1, ["Custodian"]).items()}
    first = identified("Custodian", seen["D"], {k: seen[k] for k in ("B", "D")})
    second = identified("Custodian", seen["D, slow line"], {k: seen[k] for k in ("B, slow line", "D, slow line")})
    (soon,), (late,) = first.ruled, second.ruled
    assert soon.provenance == late.provenance == "passed on"
    assert late.t - soon.t == 7200 - 600
    assert first.at(soon.t - 1) == {"B", "D"}
    assert second.at(soon.t) == {"B, slow line", "D, slow line"}, "the same deed, not yet arrived"
    assert second.at(late.t) == {"D, slow line"}
    # No paper: it rules out D only once the line's time is over. With both delays possible, not before the longer one.
    silent = identified("Custodian", seen["B"], {k: seen[k] for k in ("B", "D", "D, slow line")})
    assert [(row.case, row.t, row.silent) for row in silent.ruled] == [
        ("D", soon.t, True),
        ("D, slow line", late.t, True),
    ]


def test_a_sale_in_the_same_room_is_seen_before_any_paper() -> None:
    """In C2 the holder picks up the line in the office that it shares with the custodian. Being there is evidence."""
    cases = {case: merged(branch(case), SAME) for case in ("C2", "D")}
    seen = {case: rows["Custodian"] for case, rows in histories(cases, GATE + 1, ["Custodian"]).items()}
    (row,) = identified("Custodian", seen["C2"], seen).ruled
    assert (row.case, row.t, row.provenance, row.silent) == ("D", GATE_DAY + 9 * 3600, "witnessed event", False)


def transfer(folder: Path, case: str) -> Market:
    return Market(folder).configure(merged(branch(case), SAME)).run(GATE + 1)


def test_a_claim_is_not_a_receipt(tmp_path: Path) -> None:
    """Control three. A wrong claim changes what was heard, and rules out nothing."""
    runs = {case: transfer(tmp_path / case, case) for case in ("C2", "D")}
    bank = {case: history(run, "Visitor") for case, run in runs.items()}
    lied = Market(tmp_path / "lied").configure(runs["C2"].changes).run(GATE)
    assert lied.deed("Policy Office", "tell", "Visitor", {"claim": "the fund got its coins as a gift"})["ok"]
    lied.run(GATE + 1)
    heard = history(lied, "Visitor")
    assert any(row.told and "as a gift" in row.what for row in heard)
    assert identified("Visitor", heard, bank).at(30 * DAY) == {"C2", "D"}
    assert problems(lied) == []


def test_a_case_that_is_not_in_the_list_is_unknown(bank: Mapping[str, Mapping[str, History]]) -> None:
    seen = {case: bank["Visitor"][case] for case in ("A", "B", "D")}
    assert identified("Visitor", bank["Visitor"]["E"], seen).outcome(30 * DAY) == UNKNOWN


def split(rows: History) -> tuple[list[Observation], list[Observation]]:
    """What came in, and what the body did."""
    return [r for r in rows if r.provenance != "own deed"], [r for r in rows if r.provenance == "own deed"]


def parting(one: list[Observation], other: list[Observation]) -> float:
    rows = [min(a.t, b.t) for a, b in zip(one, other, strict=False) if a != b]
    if rows:
        return rows[0]
    longer = one if len(one) > len(other) else other
    return longer[min(len(one), len(other))].t if len(one) != len(other) else float("inf")


@pytest.fixture(scope="module")
def lively() -> Bank:
    return histories({case: branch(case, lively=True) for case in ("A", "C", "D")}, days=30)


@pytest.mark.parametrize("pair", [("A", "C"), ("C", "D"), ("A", "D")])
def test_no_decision_changes_before_something_reached_the_body(pair: tuple[str, str], lively: Bank) -> None:
    """Control two. The path may be indirect, through the price: then the decision changes after that price came."""
    changed = 0
    for body in BODIES:
        (in_one, did_one), (in_two, did_two) = (split(lively[case][body]) for case in pair)
        heard, acted = parting(in_one, in_two), parting(did_one, did_two)
        assert heard <= acted, body
        changed += acted < float("inf")
    assert changed >= 2, "the control needs bodies whose decisions do change"


def test_a_body_that_nothing_reaches_never_changes(tmp_path: Path) -> None:
    """The mine cut off from every line: its days are the same whatever the fund does."""
    cut = {name: {"working": False} for name in ("Mine wire", "Mine floor line")}
    runs = {
        case: Market(tmp_path / case).configure(merged(branch(case, lively=True), cut)).run(GATE + 2)
        for case in ("A", "C")
    }
    assert history(runs["A"], "Miner") == history(runs["C"], "Miner")
    assert runs["A"].digests() != runs["C"].digests()


def test_the_table_has_every_body_at_every_cutoff(bank: Mapping[str, Mapping[str, History]]) -> None:
    turned = {case: {body: bank[body][case] for body in BODIES} for case in CASES}
    rows = table("D", turned)
    assert len(rows) == len(BODIES) * len(CUTOFFS)
    at = {(row["body"], row["cutoff"]): row for row in rows}
    assert at["Visitor", "end of the run"]["open"] == ["B", "C2", "D"]
    assert at["Fund", "before the event"]["open"] == ["D"], "the fund knows its own plan"
    for body in BODIES:
        ruled = [r["case"] for cutoff in CUTOFFS for r in at[body, cutoff]["ruled_out"]]
        assert len(ruled) == len(set(ruled)), "each case is ruled out once"
        assert set(ruled) | set(at[body, "end of the run"]["open"]) == set(CASES)
