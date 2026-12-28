"""The reading room: one place, one desk and one reader. A blind test of the paper market is taken here.

Nothing about the hidden case is in this world, so there is nothing here to hide and nothing to find. The desk is an
oracle: a program outside the world gives the observations and takes the one answer. It writes the briefing into the
reader's own state before the reader sits down.

  scripts/keep.py  copies what the desk handed over, and the receipt, into the reader's own notebook
"""

WORLD = {
    "id": "reading-room",
    "name": "The Reading Room",
    "seed": 1,
    "description": "A quiet room with one desk. Ask it for observations of a paper market, then hand in one answer.",
}

POLICY = {
    "fixed": [
        "everything here is about a simulated paper market: nothing in it is a real price, a forecast or advice",
        "the desk hands over what the briefing says it shows, and nothing else",
        "one answer can be handed in, and it cannot be changed after that",
        "an answer gets a receipt, and the test counts once the reader has said that receipt back to the desk",
        "what really happened is not in this world, before or after the answer",
    ],
    "fill": False,
    "voice": True,
}

READER = {"brief": "", "briefing": {}, "notebook": {}, "answered": False, "receipt": "",
          "acknowledged": False, "secret": ["briefing", "notebook", "answered", "receipt", "acknowledged"]}


def define(s):
    s.define_schema("reader", extends="creature", doc="Someone who takes a blind test.", state=READER,
                    glance=["description"])
    s.define_schema("reading_desk", extends="thing", doc="Hands over observations and takes one answer.",
                    glance=["description"])


def populate(s):
    root = s.summary()["root"]
    s.patch(root, {"policy": POLICY})
    room = s.spawn("place", root, "Reading Room", state={"description": "A quiet room with one desk and one chair."})["id"]
    s.spawn("reading_desk", room, "Desk", state={"description": "Ask it for days with `request`. Hand in one answer with "
                                                                "`submit`, and say its receipt back with "
                                                                "`acknowledge`."})
    s.spawn("reader", room, "Reader", state={"description": "Reads what the desk hands over."})
    s.set_rule(root, "keep", kinds=["oracle_answer"])
    s.clock(run=False, turn=0, catch_up=True)
    return s.summary()


def upgrade(s):
    return s.summary()
