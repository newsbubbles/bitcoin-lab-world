"""The paper market: five places, seven actors and one clearing house that asks the Bitcoin Systems Lab.

A paper simulation. Nothing here is connected to a market, and no order leaves the world.

The Lab owns the price, the depth, the futures book and the totals of each kind of owner. This world owns the named
accounts, the cash, the approvals and the custody. One world day is one Lab day. The clearing house is an oracle: a
program outside the world that answers one verb, `clear_day`. Without it the day stays open and nothing settles.

  scripts/     one file per script; a name that starts with _ is shared code
  SHOWS        the only state others can see, for each type. Everything else is secret.
  opening.json the Lab's opening state (written by `lab-world opening`, checked by a test)
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

WORLD = {
    "id": "paper-market",
    "name": "The Paper Market",
    "seed": 1,
    "description": "A small paper market for one coin: a square, a trading floor, a custodian, a fund and a mine. "
                   "Everything in it is a simulation.",
}

# What others can see of each type. A key that is not here is in the type's `secret` list, and a test fails when any
# entity carries a key that is in neither.
SHOWS = {
    "actor": ["description"],
    "clerk": ["description"],
    "board": ["description"],
    "wire": ["description"],
    "phone": ["description"],
    "desk": ["description"],
    "transfer_desk": ["description"],
    "switchboard": ["description"],
    "clearing_house": ["description"],
    "books": ["description"],
}
SECRET = {
    "actor": ["account", "role", "seen", "learned", "plan", "config"],
    "clerk": [],
    "board": ["latest", "waiting"],
    "wire": ["place_key", "delay_s", "working", "latest", "waiting"],
    "phone": ["ends", "delay_s", "working", "latest", "waiting"],
    "desk": ["delay_s", "working", "latest", "waiting"],
    "transfer_desk": ["latest", "waiting"],
    "switchboard": [],
    "clearing_house": ["oracle", "programmed"],
    "books": ["accounts", "orders", "requests", "pledges", "gate", "phase", "day", "settled_day",
              "snapshot", "experiment_seed", "background", "question", "rest_of_market", "issuance_btc"],
}
DEFAULTS = {
    "actor": {"account": None, "role": "visitor", "seen": {}, "learned": 0, "plan": {}, "config": {}},
    "board": {"latest": {}, "waiting": []},
    "wire": {"place_key": "", "delay_s": 1800, "working": True, "latest": {}, "waiting": []},
    "phone": {"ends": "", "delay_s": 600, "working": True, "latest": {}, "waiting": []},
    "desk": {"delay_s": 0, "working": True, "latest": {}, "waiting": []},
    "transfer_desk": {"latest": {}, "waiting": []},
    "books": {"accounts": {}, "orders": {}, "requests": {}, "pledges": {}, "gate": {},
              "phase": "closed", "day": 0, "settled_day": 0, "snapshot": None, "experiment_seed": "", "background": {},
              "question": None, "rest_of_market": 0, "issuance_btc": 450.0},
}

READ = {"script": "read", "doc": "Read what is on it, and any paper that waits there for you"}
ORDERS = {
    "buy": ("Order the desk to buy coins, at the day's price, for an amount in dollars", {"usd": "dollars, such as 500000"}),
    "sell": ("Order the desk to sell coins, at the day's price, for an amount in dollars", {"usd": "dollars, such as 500000"}),
    "move_custody": ("Move your coins onto the exchange, or off it. The owner does not change",
                     {"btc": "coins, above zero onto the exchange, below zero off it"}),
    "pledge": ("Set coins aside for another account. They cannot be sold until it releases them",
               {"btc": "coins", "to": "the account it is for"}),
    "release": ("Give up a pledge that is in your favour", {"pledge": "its name"}),
    "set_sales": ("For a miner: the share of the day's new coins to sell, from today on", {"pct": "0 to 100"}),
    "set_depth": ("For the market maker: the depth to aim for, from today on", {"usd_m": "millions of dollars, 100 to 2000"}),
}
CHECK_FUEL, FUEL = 200_000, 400_000


def verb(script, doc, params=None, **more):
    return {"script": script, "doc": doc, "params": params or {}, "fuel": FUEL, "check_fuel": CHECK_FUEL,
            "secret_params": True, **more}


def orders(*names):
    return {n: verb("order", ORDERS[n][0], ORDERS[n][1]) for n in names}


def kind(s, name, extends, doc, actions=None, **more):
    state = {**DEFAULTS.get(name, {}), "secret": SECRET[name]}
    s.define_schema(name, extends=extends, doc=doc, state=state, actions=actions or {}, glance=SHOWS[name], **more)


def define(s):
    transfer = verb("transfer", "Ask the custodian for coins in kind: they change owner without a purchase",
                    {"usd": "the value to ask for, in dollars"})
    paper = {"request": "the name on the paper"}
    kind(s, "actor", "creature", "Someone who works in the paper market, or visits it.", {
        "go": {"script": "go", "doc": "Walk to a place next to this one. It takes an hour", "targets": "place",
               "scope": "exits", "duration": 3600},
        "tell": verb("tell", "Tell one person here something, quietly", {"claim": "what you want them to know"},
                     targets="actor", scope="here"),
    })
    kind(s, "clerk", "creature", "Carries the day's question to the clearing house.")
    kind(s, "board", "thing", "The notice board in the square.", {
        "read": READ,
        "announce": verb("notice", "For the policy office: put up a notice", {"text": "the words of it"}),
        "open_gate": verb("notice", "For the policy office: settlement is open"),
        "close_gate": verb("notice", "For the policy office: settlement is closed"),
    })
    kind(s, "wire", "thing", "A news wire. What goes up in the square comes out here later.", {"read": READ})
    kind(s, "phone", "thing", "A line to one other place. What you send arrives later, and so does the answer.",
         {"read": READ, **orders(*ORDERS), "transfer_in_kind": transfer})
    kind(s, "desk", "thing", "The dealing desk on the floor.",
         {"read": READ, **orders(*ORDERS), "transfer_in_kind": verb("order", "Ask the desk to move coins in kind", {"usd": "dollars"})})
    kind(s, "transfer_desk", "thing", "Where transfers in kind are agreed and confirmed.", {
        "read": READ,
        "agree": verb("transfer", "For the holder: agree to give the coins", paper),
        "decline": verb("transfer", "For the holder: say no", paper),
        "confirm": verb("transfer", "For the custodian: confirm it and send word to the floor", paper),
        "refuse": verb("transfer", "For the custodian: refuse it", paper),
    })
    kind(s, "switchboard", "thing", "Where the lines meet.")
    kind(s, "clearing_house", "thing", "Where a day is settled.")
    kind(s, "books", "thing", "The books of the market.")


POLICY = {
    "fixed": [
        "this is a paper market: nothing in it is a real price, a forecast or advice, and no order leaves it",
        "the price, the depth and the totals come from the clearing house alone, once a day",
        "nobody tells a body the totals of a group of owners, the depth or the futures book",
        "a fact reaches a body only in its own place, down a line that ends there, or from someone who stands there",
        "a transfer in kind is a synthetic gift: no money is paid for the coins",
        "one day opens at 06:00, takes orders until 16:00 and settles before the next one opens",
    ],
    "fill": False,
    "voice": True,
}

PLACES = {
    "Public Square": "A paved square with a notice board. The policy office has its door here. Streets go to the "
                     "trading floor, the custodian, the fund and the road to the mine.",
    "Trading Floor": "A long room with one dealing desk, open from six until four. A wire on the wall brings the news "
                     "from the square.",
    "Custodian's Office": "Quiet, with a vault behind it. A transfer desk, a wire, and a line to the trading floor.",
    "Fund's Office": "Two desks, a wire, and two lines: one to the trading floor and one to the custodian.",
    "Mine": "Machines in rows, and a small office with a wire and a line to the trading floor.",
}

CAST = {
    "Policy Office": ("Public Square", "policy", None, "Someone from the policy office, with the key to the notice board.",
                      "You speak for the policy office. You announce the policy and later say that settlement is open. "
                      "Only you can write on the notice board. You hold no account and place no orders. You do not know "
                      "what others own or plan."),
    "Fund": ("Fund's Office", "fund", "fund", "Works for a fund that is about to buy.",
             "You run the fund's account. New money is on its way to you, and it cannot be spent until settlement is "
             "open. You can buy on the floor with cash, or ask the custodian for coins in kind. You see your own "
             "statement and the public news, and nothing of what others hold."),
    "Long-Term Holder": ("Custodian's Office", "holder", "holder", "Has kept coins here for years.",
                         "You have kept your coins for years, in the custodian's vault. You can sell some, pledge some, or "
                         "agree to give some in kind. Nobody can move them without you."),
    "Custodian": ("Custodian's Office", "custodian", None, "Keeps the vault and the transfer desk.",
                  "You keep other people's coins and own none of them. You confirm a transfer only when the holder has "
                  "agreed and settlement is open. You see the requests on your desk, and not why people make them."),
    "Active Trader": ("Trading Floor", "trader", "trader", "Trades small sizes, every day.",
                      "You trade small sizes with your own cash and coins. You see each day's closing price and your own "
                      "statement. You do not see who else traded, or how much."),
    "Miner": ("Mine", "miner", "miner", "Runs the machines and pays the power bill.",
              "You run the mine. Each day brings new coins and a bill. You choose what share of the day's new coins to "
              "sell. Older coins are not sold by you."),
    "Market Maker": ("Trading Floor", "maker", "maker", "Quotes a price to anyone who asks.",
                     "You quote both sides on the floor, and you choose how much depth to aim for. Less depth is safer for "
                     "you and moves the price more."),
    "Visitor": ("Public Square", "visitor", None, "Has come to see how this works.",
                "You are visiting. You have no account here. You can walk around, read what is public in a place, and "
                "talk to the people you meet."),
}

# Type, place, where it comes from or goes to, description. A wire brings news to its own place; a phone ends at one.
LINES = {
    "Trading Floor wire": ("wire", "Trading Floor", "floor", "A news wire from the square."),
    "Custody wire": ("wire", "Custodian's Office", "custody", "A news wire from the square."),
    "Fund wire": ("wire", "Fund's Office", "fund", "A news wire from the square."),
    "Mine wire": ("wire", "Mine", "mine", "A news wire from the square."),
    "Fund floor line": ("phone", "Fund's Office", "floor", "A line to the trading floor."),
    "Fund custody line": ("phone", "Fund's Office", "custody", "A line to the custodian."),
    "Custody floor line": ("phone", "Custodian's Office", "floor", "A line to the trading floor."),
    "Mine floor line": ("phone", "Mine", "floor", "A line to the trading floor."),
}

SAT = 100_000_000


def account(cohort, btc=0, usd=0, **more):
    """One row of the books. Money in whole cents, coins in whole satoshis."""
    return {"cohort": cohort, "sats": btc * SAT, "on_exchange": 0, "pledged": 0, "promised": 0, "available": usd * 100,
            "reserved": 0, "credited": 0, "transit": {}, "funding": {}, "daily_cost": 0, "unpaid": 0, "needs_gate": False,
            "papers": 0,             **more}


# The miner and the market maker stand for their whole group, so their coins are read from the Lab's totals.
ACCOUNTS = {
    "fund": account("inst", btc=5_000, needs_gate=True, funding={"10": 600_000_000 * 100}),
    "holder": account("sticky", btc=40_000),
    "trader": account("active", btc=100, usd=5_000_000),
    "miner": account("miner", usd=50_000_000, daily_cost=14_000_000 * 100),
    "maker": account("dealer"),
}


def populate(s):
    root = s.summary()["root"]
    s.patch(root, {"policy": POLICY})
    place = {name: s.spawn("place", root, name, state={"description": text})["id"] for name, text in PLACES.items()}
    for name in ["Trading Floor", "Custodian's Office", "Fund's Office", "Mine"]:
        s.connect(place["Public Square"], place[name])
    for name, (where, role, acc, seen, brief) in CAST.items():
        s.spawn("actor", place[where], name, state={"role": role, "account": acc, "description": seen, "brief": brief})
    s.spawn("board", place["Public Square"], "Notice Board",
            state={"description": "Policy notices, whether settlement is open, and the last closing price."})
    s.spawn("desk", place["Trading Floor"], "Dealing Desk", state={"description": "Takes orders until four."})
    s.spawn("transfer_desk", place["Custodian's Office"], "Transfer Desk",
            state={"description": "Papers for coins that change owner in kind."})
    for name, (type_, where, key, text) in LINES.items():
        s.spawn(type_, place[where], name, state={"description": text, ("place_key" if type_ == "wire" else "ends"): key})

    back = s.spawn("place", root, "Back Room", state={"description": "Where the market is settled.", "hidden": True})["id"]
    s.spawn("switchboard", back, "Switchboard", state={"description": "Where the lines meet.", "hidden": True})
    house = s.spawn("clearing_house", back, "Clearing House", state={"description": "Settles the day."})["id"]
    s.spawn("clerk", back, "Clerk", state={"description": "Carries the day's question."})
    s.spawn("books", back, "Books", state={
        "description": "The books of the market.", "hidden": True, "accounts": ACCOUNTS,
        "snapshot": json.loads((HERE / "opening.json").read_text(encoding="utf-8"))})
    s.set_rule(root, "stages", kinds=["stage"], fuel=1_000_000)
    s.set_rule(root, "clearing", kinds=["oracle_answer", "oracle_lapsed"], fuel=1_000_000)
    s.set_rule(root, "switch", kinds=["deliver"], fuel=1_000_000)
    s.set_rule(root, "think", kinds=["think"], fuel=1_000_000)
    s.schedule(21600, "stage", entity=house, payload={"stage": "publish", "day": 1})
    s.clock(run=False, turn=0, catch_up=True)
    return s.summary()


def upgrade(s):
    return s.summary()
