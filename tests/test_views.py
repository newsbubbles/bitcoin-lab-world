"""What a body can get to know. The world knows a lot; each body sees its own part, and little of the others.

The main test hides a mark in every secret of every thing, puts each body in each room as a player, and looks for the
marks through every door that a player has. A mark may only come out for the body that owns it."""

import json
import re
import runpy
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from embody.ops import Session
from embody.testing import built
from embody.world import Rejected

from lab_world.branches import branch
from lab_world.session import WORLD, Market
from lab_world.views import history

BUILD = runpy.run_path(str(WORLD / "build.py"))
BODIES, ROOMS = list(BUILD["CAST"]), [*BUILD["PLACES"], "Back Room"]
ENGINE_KEYS = {"secret", "hidden", "hp", "max_hp", "brief"}
MARKED = {
    "actor": ["config", "plan"],
    "books": ["background", "gate"],
    "wire": [],
    "phone": [],
    "desk": [],
    "transfer_desk": [],
    "board": [],
}


def test_every_key_is_listed_as_shown_or_secret(tmp_path: Path) -> None:
    """A new value has to be put on one of the two lists before anything runs with it."""
    market = Market(tmp_path).configure(branch("D", lively=True)).run(11)
    for name, eid in market.ids.items():
        thing = market.gm.inspect(eid)
        if thing["type"] in BUILD["SHOWS"]:
            shown, secret = BUILD["SHOWS"][thing["type"]], BUILD["SECRET"][thing["type"]]
            assert not set(shown) & set(secret)
            assert set(thing["state"]) - ENGINE_KEYS <= {*shown, *secret}, name
            assert set(thing["state"].get("secret", secret)) >= set(secret), name


def player(market: Market, body: str) -> Session:
    token = market.gm.invite("player", entity=market.ids[body], label=body)["token"]
    seat = market.engine.session_for_token(token)
    assert seat is not None
    seat.join()
    return seat


def doors(market: Market, seat: Session) -> Iterator[Any]:
    """Everything that a player can ask for without changing the world."""
    ids = market.ids.values()
    asks: list[Any] = [
        seat.join,
        seat.perceive,
        seat.summary,
        seat.recall,
        seat.guide,
        seat.handbook,
        seat.seats,
        seat.timers,
        seat.schemas,
        seat.scripts,
        seat.programs,
        seat.grants,
        seat.chronicle,
        seat.minds,
        seat.requests,
        seat.worlds,
        seat.map,
        lambda: seat.wait(timeout=0),
        lambda: seat.history(limit=5000),
        lambda: seat.find(limit=100),
        *(lambda i=i: seat.inspect(i) for i in ids),
        *(lambda i=i: seat.looks(i) for i in ids),
        *(lambda i=i: seat.history(touching=i, limit=5000) for i in ids),
        *(lambda i=i: seat.history(actor=i, limit=5000) for i in ids),
        *(lambda i=i: seat.recall(about=i) for i in ids),
        *(lambda i=i: seat.perceive(from_entity=i) for i in ids),
        *(lambda i=i: seat.find(parent=i, limit=100) for i in ids),
        *(lambda i=i: seat.map(under=i, depth=3) for i in ids),
        *(lambda i=i: seat.script_source(i) for i in ("order", "_rules", "clearing")),
    ]
    for ask in asks:
        try:
            yield ask()
        except Rejected as no:
            yield no.to_dict()


def mark(name: str) -> str:
    return f"MARK-{name.replace(' ', '-')}-END"


@pytest.mark.parametrize("body", BODIES)
def test_no_door_shows_a_secret_of_another(body: str, market: Market) -> None:
    market.run(1)
    for name, eid in market.ids.items():
        kind = market.gm.inspect(eid)["type"]
        for key in MARKED.get(kind, []):
            market.gm.patch(eid, {key: {"mark": mark(name)}})
        if kind == "actor":
            market.gm.patch(eid, {"brief": mark(name)})
        if kind in {"wire", "phone", "desk", "transfer_desk", "board"}:
            market.gm.patch(eid, {"waiting": [{"who": "nobody", "note": {"key": "x", "value": mark(name)}}]})
    market.run(2)
    seat, found = player(market, body), False
    for room in ROOMS:
        market.gm.move(market.ids[body], market.ids[room])
        for thing in ("Notice Board", "Dealing Desk", "Transfer Desk", "Fund floor line", "Fund wire", "Mine wire"):
            try:
                seat.act("read", market.ids[thing])
            except Rejected:
                continue
        for seen in doors(market, seat):
            text = json.dumps(seen, default=str)
            for name in market.ids:
                assert name == body or mark(name) not in text, f"{body} in {room} sees a secret of {name}"
        found |= any(mark(body) in json.dumps(seen, default=str) for seen in doors(market, seat))
        seen_here = {row["name"] for row in seat.perceive()["present"]}
        assert not seen_here & {"Books", "Switchboard"}
    assert found, "the body does not even see its own mark, so this test looks at the wrong doors"


def test_the_search_finds_a_secret_that_is_let_out(market: Market) -> None:
    """The control for the test above: the same doors, and one thing whose secrets are open."""
    board = market.ids["Notice Board"]
    market.gm.patch(board, {"secret": [], "waiting": [{"who": "nobody", "note": {"value": mark("Notice Board")}}]})
    seat = player(market, "Visitor")
    assert any(mark("Notice Board") in json.dumps(seen, default=str) for seen in doors(market, seat))


def test_nobody_can_walk_to_the_back_room(market: Market) -> None:
    for body in BODIES:
        assert not market.deed(body, "go", "Back Room")["ok"]


@pytest.mark.parametrize("how", [{"reach": 1}, {"reach": 9}, {"loud": True}, {"reach": 9, "loud": True}])
def test_speech_stays_in_its_room(how: dict[str, Any], market: Market) -> None:
    speaker, far, near = player(market, "Active Trader"), player(market, "Fund"), player(market, "Market Maker")
    speaker.say("the fund buys on day ten", **how)
    assert "day ten" in json.dumps(near.history(limit=5000))
    assert "day ten" not in json.dumps([far.history(limit=5000), far.perceive()], default=str)


def test_what_is_told_quietly_reaches_one(market: Market) -> None:
    assert market.deed("Active Trader", "tell", "Market Maker", {"claim": "a secret word"})["ok"]
    note = market.state("Market Maker")["seen"]["told by Active Trader"]
    assert (note["value"], note["kind"], note["evidence"]) == ("a secret word", "claim", "reported")
    market.gm.move(market.ids["Visitor"], market.ids["Trading Floor"])
    assert "secret word" not in json.dumps(player(market, "Visitor").history(limit=5000))


def test_news_reaches_each_room_by_its_own_line(market: Market) -> None:
    """The square knows at once, the others when their wire brings it, and a dead wire brings nothing."""
    market.gm.patch(market.ids["Mine wire"], {"working": False})
    market.gm.patch(market.ids["Fund wire"], {"delay_s": 7200})
    market.run(1)
    closed = market.now
    knows = lambda name: market.state(name)["seen"].get("price", {}).get("available_at")  # noqa: E731
    assert (knows("Visitor"), knows("Active Trader"), knows("Fund")) == (closed, None, None)
    market.run_to(closed + 7200)
    assert knows("Active Trader") == closed + 1800
    assert knows("Fund") == closed + 7200
    assert knows("Miner") is None


def test_a_line_goes_to_one_place(market: Market) -> None:
    market.run_to(7 * 3600)
    assert market.deed("Miner", "transfer_in_kind", "Mine floor line", {"usd": 5})["code"] == "wrong_line"
    assert market.deed("Fund", "buy", "Fund custody line", {"usd": 5})["code"] == "wrong_line"


def test_a_stranger_learns_nothing_at_the_transfer_desk(market: Market) -> None:
    """The refusal is the same whether the paper exists or not."""
    market.gm.patch(
        market.ids["Books"],
        {"requests": {"request-1": {"giver": "holder", "taker": "fund", "cents": 5, "stage": "agreed", "day": 1}}},
    )
    market.gm.move(market.ids["Visitor"], market.ids["Custodian's Office"])
    for verb in ("agree", "decline", "confirm", "refuse"):
        real = market.deed("Visitor", verb, "Transfer Desk", {"request": "request-1"})
        none = market.deed("Visitor", verb, "Transfer Desk", {"request": "request-2"})
        assert real == none
        assert not real["ok"]


def test_looking_again_and_again_changes_nothing(market: Market) -> None:
    """Each look once made a new pass with four random digits in its name, and now and then two were the same."""
    market.run(1)
    first = history(market, "Visitor")
    passes = len(market.engine.store.query("principal"))
    for _ in range(1000):
        assert history(market, "Visitor") == first
    assert len(market.engine.store.query("principal")) == passes


def test_the_handbook_page_is_there_and_true(tmp_path: Path) -> None:
    """A seat can read the page, and every verb, place and thing that it names is in the world."""
    home = tmp_path / "worlds" / "paper-market"
    shutil.copytree(WORLD, home)
    engine, gm = built(home, tmp_path)
    ids = {row["name"]: row["id"] for row in gm.find(limit=100)}
    seat = engine.session_for_token(gm.invite("player", entity=ids["Visitor"], label="reader")["token"])
    assert seat is not None
    seat.join()
    assert "paper-market.md" in json.dumps(seat.handbook())
    assert "A seat in the paper market" in json.dumps(seat.handbook("paper-market.md"))

    page = (WORLD / "handbook" / "paper-market.md").read_text(encoding="utf-8")
    params = {"usd", "btc", "to", "pct", "usd_m"}
    verbs = {"go", "tell", "read", "agree", "decline", "confirm", "refuse", "transfer_in_kind", *BUILD["ORDERS"]}
    engine_words = {"perceive()", "say"}
    named = set(re.findall(r"`([^`]+)`", page))
    assert named == verbs | params | engine_words
    actions = {verb for kind in ("actor", "board", "desk", "phone", "transfer_desk") for verb in actions_of(gm, kind)}
    assert verbs <= actions
    for name in ("Notice Board", "Dealing Desk", "Transfer Desk", *BUILD["PLACES"]):
        assert name in page and name in ids, name


def actions_of(gm: Session, kind: str) -> set[str]:
    return set(next(row for row in gm.schemas() if row["id"] == kind)["actions"])
