use("common")
use("orders")

# The switchboard: whatever travels on a line comes out here, in a room nobody can enter, and is handed over in the
# place where the line ends. Nothing reaches a room by any other way than its own line, and nothing is seen before.

def hand_over(ctx, who, line, note):
    # To a body if it stands by the line, else it waits on the line until the body comes and reads it.
    body = ctx.get(who)
    if body.parent.id == line.parent.id:
        learn(ctx, body, note)
        return True
    waiting = list(line.state.waiting or [])
    waiting.append({"who": who, "note": note})
    ctx.patch(line, {"waiting": waiting[-50:]})
    return False

def news(ctx, wire, note):
    if note["key"] == "gate":
        ctx.patch(books_of(ctx), {"gate": {wire.state.place_key: note["value"]}})
    ctx.patch(wire, {"latest": {note["key"]: None}})
    ctx.patch(wire, {"latest": {note["key"]: note}})
    ctx.emit("news_came", target=wire, reach=1, about=note["key"])
    room_learns(ctx, wire.parent, note)
    if note["key"] == "gate" and wire.state.place_key == "floor" and note["value"] == "open":
        clear_credit(ctx)

def clear_credit(ctx):
    # Approved cash that has arrived becomes money that can be spent.
    books = books_of(ctx)
    for name in sorted(books.state.accounts):
        a = books.state.accounts[name]
        if a["credited"] > 0:
            ctx.patch(books, {"accounts": {name: {"available": a["available"] + a["credited"], "credited": 0}}})

def order_arrives(ctx, m, line):
    books = books_of(ctx)
    why = problem(ctx, books, m["account"], m["kind"], m["params"])
    oid = accept(ctx, books, m["account"], m["kind"], m["params"]) if why is None else None
    note = answer_note(ctx, oid, m["kind"], why)
    if why is not None:
        ctx.emit("order_refused", target=books, reach=0, account=m["account"], order_kind=m["kind"], code=why["code"],
                 field=why["field"], hint=why["hint"], day=books.state.day)
    send(ctx, line, {"type": "private", "who": m["who"], "note": note})

def request_arrives(ctx, m, line):
    books = books_of(ctx)
    accounts = books.state.accounts
    taker = m["account"]
    why = None
    if taker is None or accounts[taker]["cohort"] != "inst":
        why = refuse("bad_party", "coins in kind go from a long-term holder to a fund, and nowhere else", "", "account")
    elif gate_word(books, "custody") != "open":
        why = refuse("gate_closed", "the custodian has no word that settlement is open",
                     "the policy office opens it at the notice board", "approval")
    if why is not None:
        ctx.emit("order_refused", target=books, reach=0, account=taker, order_kind="transfer_in_kind", code=why["code"],
                 field=why["field"], hint=why["hint"], day=books.state.day)
        send(ctx, line, {"type": "private", "who": m["who"], "note": answer_note(ctx, None, "transfer_in_kind", why)})
        return None
    giver = [n for n in sorted(accounts) if accounts[n]["cohort"] == "sticky"][0]
    count = books.state.order_count + 1
    rid = "request-" + str(count)
    ctx.patch(books, {"order_count": count, "requests": {rid: {"giver": giver, "taker": taker, "cents": m["cents"],
                                                               "stage": "asked", "day": books.state.day}}})
    note = observation(ctx, "request", {"request": rid, "usd": m["cents"] / 100, "giver": giver, "taker": taker,
                                        "stage": "asked"}, "USD", "claim", "one transfer in kind", "reported",
                       ctx.get(m["who"]).name, int(ctx.t // 86400) + 1, "check", ctx.t, [], None)
    desk = thing(ctx, "Transfer Desk")
    for b in ctx.children(desk.parent, "actor"):
        if b.state.account == giver or b.state.role == "custodian":
            learn(ctx, b, note)
            think_soon(ctx, b, 600)
    send(ctx, line, {"type": "private", "who": m["who"], "note": answer_note(ctx, rid, "transfer_in_kind", None)})

def on(ctx, event):
    if event.kind != "deliver":
        return None
    m = event.payload["message"]
    line = ctx.get(event.payload["line"])
    if m["type"] == "news":
        news(ctx, line, m["note"])
    elif m["type"] == "order":
        order_arrives(ctx, m, line)
    elif m["type"] == "request":
        request_arrives(ctx, m, line)
    elif m["type"] == "private":
        hand_over(ctx, m["who"], line, m["note"])
    elif m["type"] == "dispatch":
        ctx.patch(books_of(ctx), {"requests": {m["request"]: {"stage": "dispatched"}}})
