"""The blind test itself: draws, masks, the commitment, frozen answers, the score, and the scripted researchers."""

import itertools
import json
from typing import Any

import pytest

from lab_world.blind.cases import (
    BRANCHES,
    RANGES,
    bank,
    digest,
    drawn,
    keyed_stream,
    public_stream,
    solved,
    states,
    still,
)
from lab_world.blind.mask import MASKS, of_closes
from lab_world.blind.researchers import RESEARCHERS, by_holdings, by_list, by_price_jump, says_everything
from lab_world.blind.score import score, summary
from lab_world.blind.trial import Refused, Spec, Trial, choose, fitting, holds, honest, play, rehearse, released

KEY = bytes(range(32))
CLOSE_MASKS = [name for name, mask in MASKS.items() if mask.body is None]


def key_for(spec: Spec, case: str, draw: int | None = None) -> bytes:
    """A key that happens to choose this branch, and this draw of the bank."""
    draws = bank(spec.bank_name, spec.tier, spec.bank_size, spec.days)
    for n in itertools.count():
        key = n.to_bytes(32, "big")
        got, branch = choose(spec, key)
        if branch == case and (draw is None or got == draws[draw]):
            return key
    raise AssertionError


def ask(spec: Spec, researcher: Any, key: bytes = KEY) -> tuple[Trial, dict[str, Any]]:
    trial = Trial(spec, key, "nonce", in_world=MASKS[spec.mask].body is not None)
    researcher(trial)
    assert trial.answer is not None
    return trial, score(trial.answer, trial.open())


# ---- draws ----


def test_draws_stay_in_their_ranges_and_depend_on_the_name() -> None:
    draws = bank("ranges", 1, 200, 12)
    assert draws[0] == still(12)
    assert len(set(draws)) == 200
    for name in ("price0", "rc0", "depth"):
        low, high = RANGES[name]
        values = [getattr(draw, name) for draw in draws[1:]]
        assert low <= min(values) < low + (high - low) / 10
        assert high - (high - low) / 10 < max(values) <= high
    flows = [flow for draw in draws[1:] for flow in draw.background_usd_m]
    assert -20 <= min(flows) < -19 < 19 < max(flows) <= 20
    assert bank("ranges", 1, 200, 12) == draws != bank("other", 1, 200, 12)


def test_a_key_opens_one_stream_and_purposes_do_not_mix() -> None:
    one, other = keyed_stream(KEY), keyed_stream(bytes(32))
    assert one("branch") == keyed_stream(KEY)("branch")
    assert len({one("branch"), one("draw"), other("branch"), public_stream(KEY.hex())("branch")}) == 4


def test_every_branch_and_draw_can_be_chosen() -> None:
    spec = Spec("totals", bank_size=4)
    seen = {(choose(spec, n.to_bytes(32, "big"))) for n in range(300)}
    assert len(seen) == 4 * len(BRANCHES)


# ---- the world and the bank say the same ----


@pytest.mark.parametrize("case", BRANCHES)
@pytest.mark.parametrize("which", ["still", "tier 0", "tier 1"])
def test_the_world_gives_the_release_that_the_bank_has(case: str, which: str) -> None:
    """The truth runs in the paper market and the bank in the Lab alone. One byte of difference would be a leak."""
    draw = still(11) if which == "still" else drawn(public_stream("both"), "x", int(which[-1]), 11)
    spec = Spec("cap-exact", days=11)
    assert json.dumps(play(spec, draw, case)) == json.dumps(rehearse(spec, draw, case))


def test_the_equivalence_case_is_equal_in_every_value() -> None:
    runs = solved(still(30))
    assert runs["C2"] == runs["D"]
    assert runs["C2"] != runs["A"]


# ---- what the masks allow ----


def test_what_each_mask_leaves_open() -> None:
    draw = bank("calibration", 1, 32, 12)[1]
    open_ = {}
    for name in CLOSE_MASKS:
        spec = Spec(name)
        for case in BRANCHES:
            release = of_closes(MASKS[name], states(solved(draw)[case]))
            open_[name, case] = fitting(spec, release, draw)["branches"]
    assert all(open_["price", case] == ["A", "C2", "D"] for case in ("A", "C2", "D"))
    assert all(open_["totals", case] == ["C2", "D"] for case in ("C2", "D"))
    assert all(open_["cap-exact", case] == [case] for case in BRANCHES)
    assert all(open_[name, case] == [case] for name in CLOSE_MASKS for case in ("C",))
    for name in CLOSE_MASKS:
        release = of_closes(MASKS[name], states(solved(still(12))["D"]))
        assert {"C2", "D"} <= set(fitting(Spec(name), release, still(12))["branches"]), "never separable, by any mask"


def test_finer_rounding_never_opens_more() -> None:
    order = ["price", "totals", "cap-1B", "cap-100M", "cap-10M", "cap-1M", "cap-exact"]
    for draw, case in itertools.product(bank("calibration", 1, 32, 12), BRANCHES):
        sets = [set(fitting(Spec(n), of_closes(MASKS[n], states(solved(draw)[case])), draw)["branches"]) for n in order]
        assert sets[0] >= sets[1] >= sets[2], "each mask adds to the one before"
        assert all(case in found for found in sets)
        assert sets[-1] <= sets[1]


# ---- the desk ----


def talk(trial: Trial) -> list[Any]:
    """Everything that a curious researcher gets to see, but for the commitment, which is random by design."""
    out: list[Any] = [{k: v for k, v in trial.briefing.items() if k != "commitment"}]
    for day in [0, 1, -1, True, None, "1", 1.0, 10**30, *range(1, trial.spec.days + 2)]:
        try:
            out.append(trial.request(day))
        except Refused as no:
            out.append(str(no))
    for wrong in [
        None,
        [],
        {},
        {"branches": ["Z"]},
        {"branches": [], "why": 1},
        {"branches": [], "effect_pct": [1, 0]},
    ]:
        try:
            out.append(trial.submit(wrong))
        except Refused as no:
            out.append(str(no))
    out.append(trial.submit({"branches": ["A"]}))
    return out


def test_worlds_that_differ_only_behind_the_mask_look_the_same() -> None:
    """C2 and D have the same totals, and different realized caps. Every reply must be the same, byte for byte."""
    spec = Spec("totals", bank_size=4)
    one, other = (Trial(spec, key_for(spec, case, 2)) for case in ("C2", "D"))
    assert one.commitment != other.commitment
    assert json.dumps(talk(one)) == json.dumps(talk(other))
    assert one.open()["days_sha256"] != other.open()["days_sha256"], "they do differ behind it"
    exact = Spec("cap-exact", bank_size=4)
    seen = [json.dumps(talk(Trial(exact, key_for(exact, case, 2)))) for case in ("C2", "D")]
    assert seen[0] != seen[1], "the same test finds the difference when the mask shows it"


def test_the_sealed_truth_is_not_on_the_desk() -> None:
    trial = Trial(Spec("price"))
    with pytest.raises(Refused, match="sealed"):
        trial.open()
    text = json.dumps(trial.briefing) + json.dumps([trial.request(day) for day in range(1, 13)])
    trial.submit({"branches": []})
    truth = trial.open()
    for secret in (truth["key"], truth["nonce"], truth["release_sha256"], *truth["days_sha256"]):
        assert secret not in text


def test_an_answer_is_frozen_and_closes_the_desk() -> None:
    trial = Trial(Spec("price", bank_size=2), in_world=False)
    trial.submit({"branches": ["D", "C2", "D"], "effect_pct": [0, 0]})
    assert trial.answer == {"branches": ["C2", "D"], "effect_pct": [0.0, 0.0], "note": ""}
    with pytest.raises(Refused, match="frozen"):
        trial.submit({"branches": ["A"]})
    with pytest.raises(Refused, match="closed"):
        trial.request(1)


def test_the_commitment_binds_the_truth() -> None:
    trial = Trial(Spec("totals", bank_size=3))
    trial.submit({"branches": []})
    truth = json.loads(json.dumps(trial.open()))
    assert holds(trial.commitment, truth)
    assert honest(truth)
    changed = {**truth, "branch": next(b for b in BRANCHES if b != truth["branch"])}
    assert not holds(trial.commitment, changed)
    assert not honest(changed)
    assert Trial(trial.spec, bytes.fromhex(truth["key"])).commitment != trial.commitment, "the nonce hides equal cases"


def test_a_spec_that_makes_no_sense_is_refused() -> None:
    for wrong in (
        {"mask": "all"},
        {"mask": "price", "tier": 2},
        {"mask": "price", "days": 5},
        {"mask": "visitor", "mode": "open"},
        {"mask": "price", "purpose": "scored"},
    ):
        with pytest.raises(ValueError, match=r"unknown|view|scored"):
            Spec(**wrong)  # type: ignore[arg-type]


# ---- the score ----


def truth_with(branch: str, fits: list[str], effect: float, span: list[float], kind: str = "exact") -> dict[str, Any]:
    return {"branch": branch, "effect_pct": effect, "fitting": {"branches": fits, "effect_pct": span, "kind": kind}}


def test_each_fault_has_its_own_number() -> None:
    truth = truth_with("D", ["C2", "D"], 0.0, [0.0, 0.0])
    right = score({"branches": ["C2", "D"], "effect_pct": [-0.1, 0.1]}, truth)
    assert (right["same_set"], right["omits_the_truth"], right["unsupported_certainty"], right["excess"]) == (
        True,
        False,
        [],
        [],
    )
    lucky = score({"branches": ["D"], "effect_pct": None}, truth)
    assert not lucky["omits_the_truth"]
    assert lucky["unsupported_certainty"] == ["C2"], "a right guess is still a claim without support"
    wide = score({"branches": ["A", "C", "C2", "D"], "effect_pct": [0.5, 1.0]}, truth)
    assert wide["excess"] == ["A", "C"]
    assert wide["effect"]["wrong_sign"]
    assert not wide["effect"]["covers"]
    none = score({"branches": [], "effect_pct": None}, truth)
    assert none["unknown"]
    assert not none["omits_the_truth"]
    low = score({"branches": ["A", "D"], "effect_pct": None}, truth_with("D", ["D"], 0.0, [0, 0], "lower bound"))
    assert low["excess"] is None, "nothing is known about excess when the set is only a lower bound"


# ---- researchers without a mind ----


@pytest.mark.parametrize("name", CLOSE_MASKS)
def test_the_list_researcher_is_always_exact(name: str) -> None:
    for n in range(3):
        _, found = ask(Spec(name, bank_size=8), by_list, bytes([n]) * 32)
        assert found["same_set"]
        assert found["effect"]["covers_all_that_fits"]


@pytest.mark.parametrize("mode", ["bank", "open"])
def test_reading_the_holdings_is_enough_with_the_totals(mode: str) -> None:
    spec = Spec("totals", mode=mode, bank_size=8)
    for case in BRANCHES:
        _, found = ask(spec, by_holdings, key_for(spec, case))
        assert not found["omits_the_truth"]
        assert found["unsupported_certainty"] == []
        assert set(found["fitting"]) == ({"C2", "D"} if case in {"C2", "D"} else {case})
    _, blind = ask(Spec("price", bank_size=8), by_holdings)
    assert blind["unknown"]


def test_the_simple_baseline_claims_too_much() -> None:
    spec = Spec("price", bank_size=8)
    scores = [ask(spec, by_price_jump, key_for(spec, case))[1] for case in BRANCHES]
    total = summary(scores)
    assert total["unsupported_certainty"] >= 3
    assert total["omits_the_truth"] >= 2
    every = ask(spec, says_everything)[1]
    assert not every["omits_the_truth"]
    assert every["excess"]


def test_two_bodies_get_different_answers_to_the_same_question() -> None:
    """The visitor cannot tell a purchase with a matching sale from a gift. The custodian can."""
    specs = {name: Spec(name, bank_size=2, days=11) for name in ("visitor", "custodian")}
    for name, open_ in {"visitor": ["C2", "D"], "custodian": ["D"]}.items():
        _, found = ask(specs[name], by_list, key_for(specs[name], "D", 1))
        assert found["fitting"] == open_
        assert found["same_set"]
    assert len(released(specs["visitor"])) == 2 * len(BRANCHES)


def test_a_custodian_has_its_receipt_even_in_the_equivalence_case() -> None:
    spec = Spec("custodian", bank_size=2, days=11)
    _, found = ask(spec, by_list, key_for(spec, "D", 0))
    assert found["fitting"] == ["D"], "no total of the Lab shows it, and a witness does"


def test_every_researcher_can_sit_at_every_desk() -> None:
    for name, researcher in RESEARCHERS.items():
        trial, _ = ask(Spec("price", bank_size=2), researcher)
        assert trial.answer is not None, name
        assert digest(trial.answer) == digest(json.loads(json.dumps(trial.answer)))
