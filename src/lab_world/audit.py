"""Independent checks of a finished run. They read the log and the books after each day, and trust no script."""

from collections.abc import Mapping
from typing import Any

from lab_world.oracle import clear_day
from lab_world.session import Market

SAT = 100_000_000
COUNTS = ("sats", "on_exchange", "pledged", "promised", "available", "reserved", "credited", "unpaid")


def money(books: Mapping[str, Any]) -> int:
    """All cash of everybody, in cents. The rest of the market is one signed number."""
    total = int(books["rest_of_market"])
    for account in books["accounts"].values():
        total += account["available"] + account["reserved"] + account["credited"]
        total += sum(account["transit"].values()) + sum(account["funding"].values())
    return total


def problems(market: Market) -> list[str]:
    """Everything that is wrong with a run. An empty list is the only good answer."""
    found: list[str] = []
    settled = [row["payload"] for row in market.events("day_settled")]
    if [row["day"] for row in settled] != list(range(1, len(market.closes) + 1)):
        found.append("the days did not settle once each, in order")
    before = market.opening
    for day, (now, event) in enumerate(zip(market.closes, settled, strict=True), start=1):
        found += [f"day {day}: {text}" for text in _day(before, now, event)]
        before = now
    good = [row for row in market.answers if "data" in row]
    for row in good:
        if clear_day(row["question"]) != row["data"]:
            found.append(f"day {row['question']['day']}: the Lab gives another answer to the same question")
    return found


def _day(before: Mapping[str, Any], now: Mapping[str, Any], event: Mapping[str, Any]) -> list[str]:
    found = []
    if money(before) != money(now):
        found.append(f"cash changed by {money(now) - money(before)} cents")
    for name, account in now["accounts"].items():
        if any(account[key] < 0 for key in COUNTS):
            found.append(f"{name} is below zero")
        if account["on_exchange"] > account["sats"]:
            found.append(f"{name} has more on the exchange than it owns")
    for cohort, held in now["snapshot"]["state"]["holdings_btc"].items():
        named = sum(a["sats"] for a in now["accounts"].values() if a["cohort"] == cohort)
        if named > held * SAT + 1000:
            found.append(f"named owners of {cohort} hold more than all of {cohort}")
    found += _coins(before, now, event)
    for flow in event["flows"]:
        if (flow["usd_m"] != 0) != bool(flow["by"]):
            found.append(f"nobody is named for the flow {flow['label']}")
    return found


def _coins(before: Mapping[str, Any], now: Mapping[str, Any], event: Mapping[str, Any]) -> list[str]:
    """Every change of a named account's coins needs a fill or a transfer behind it."""
    found = []
    moved = dict.fromkeys(now["accounts"], 0)
    for fill in event["fills"].values():
        sign = {"buy": 1, "sell": -1}[fill["kind"]]
        moved[fill["account"]] += sign * fill["sats"]
        if fill["matched"] + fill["executed"] + fill["not_filled"] != fill["requested"]:
            found.append("the four amounts of a fill do not add up")
    for gift in event["in_kind"].values():
        moved[gift["giver"]] -= gift["sats"]
        moved[gift["taker"]] += gift["sats"]
        if gift["consideration"] != "none, synthetic gift":
            found.append("a transfer in kind does not say what was given for it")
    for name in now["accounts"]:
        if now["accounts"][name]["sats"] - before["accounts"][name]["sats"] != moved[name]:
            found.append(f"the coins of {name} changed without a fill")
    return found
