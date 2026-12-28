use("common")
use("orders")

# Coins in kind: asked for down the fund's line to the custodian, agreed by the holder, confirmed by the custodian.
# Only then does the word go to the floor. Each hand has its own verb, and nobody can do another's.

def check(ctx):
    books = books_of(ctx)
    p = ctx.params or {}
    if ctx.verb == "transfer_in_kind":
        if ctx.self.state.ends != "custody":
            return refuse("wrong_line", "this line does not go to the custodian", "the fund's office has one that does", "line")
        if not ctx.self.state.working:
            return refuse("line_down", "the line is dead", "wait until it is mended", "line")
        dollars = whole(p.get("usd"))
        if dollars is None or int(round(dollars * 100)) < 1:
            return refuse("bad_amount", "a transfer needs a value in dollars, above zero", "give params usd", "usd")
        return True
    # Who may ask comes first, so a stranger does not learn here whether a paper exists.
    if ctx.verb in ["agree", "decline"]:
        if ctx.actor.state.role != "holder":
            return refuse("not_the_giver", "only the one who gives the coins can answer that", "", "account")
    elif ctx.actor.state.role != "custodian":
        return refuse("not_custodian", "only the custodian can speak for the coins", "", "account")
    r = (books.state.requests or {}).get(str(p.get("request")))
    if r is None:
        return refuse("no_such_request", "no request of that name lies on this desk", "read your papers for its name", "request")
    me = ctx.actor.state.account
    if ctx.verb in ["agree", "decline"]:
        if r["giver"] != me:
            return refuse("not_the_giver", "only the one who gives the coins can answer that", "", "account")
        if r["stage"] != "asked":
            return refuse("already_answered", "that request has its answer", "", "request")
        return True
    if r["stage"] not in ["asked", "agreed"]:
        return refuse("already_answered", "that request has its answer", "", "request")
    if ctx.verb == "refuse":
        return True
    if r["stage"] != "agreed":
        return refuse("not_agreed", "the holder has not agreed", "wait for the holder's word", "approval")
    line = thing(ctx, "Custody floor line")
    if not line.state.working:
        return refuse("line_down", "the line to the floor is dead", "wait until it is mended", "line")
    price = books.state.snapshot["state"]["price_usd"]
    if free_sats(books, r["giver"]) < sats_for(r["cents"], price):
        return refuse("not_enough_coins", "the coins are not all there and free", "refuse it, or wait", "usd")
    return True

def tell_parties(ctx, rid, r, stage):
    note = observation(ctx, "request", {"request": rid, "usd": r["cents"] / 100, "giver": r["giver"], "taker": r["taker"],
                                        "stage": stage}, "USD", "claim", "one transfer in kind", "reported",
                       "Transfer Desk", int(ctx.t // 86400) + 1, "check", ctx.t, [], None)
    for b in ctx.children(ctx.actor.parent, "actor"):
        if b.state.account == r["giver"] or b.state.role == "custodian":
            learn(ctx, b, note)
            think_soon(ctx, b, 600)
    taker = body_of(ctx, r["taker"])
    send(ctx, thing(ctx, "Fund custody line"), {"type": "private", "who": taker.id, "note": note, "out": "Fund custody line"})

def apply(ctx):
    ctx.witnesses(ctx.actor)
    books = books_of(ctx)
    p = ctx.params or {}
    if ctx.verb == "transfer_in_kind":
        send(ctx, ctx.self, {"type": "request", "who": ctx.actor.id, "account": ctx.actor.state.account,
                             "cents": int(round(p["usd"] * 100))})
        ctx.emit("line_used", target=ctx.self, reach=1, who=ctx.actor.id)
        ctx.log("The request is on its way to the custodian.")
        return {"sent": True}
    rid = str(p["request"])
    r = books.state.requests[rid]
    stage = {"agree": "agreed", "decline": "declined", "confirm": "confirmed", "refuse": "refused"}[ctx.verb]
    ctx.patch(books, {"requests": {rid: {"stage": stage}}})
    if stage == "confirmed":
        sats = sats_for(r["cents"], books.state.snapshot["state"]["price_usd"])
        held = books.state.accounts[r["giver"]]["promised"]
        ctx.patch(books, {"accounts": {r["giver"]: {"promised": held + sats}}, "requests": {rid: {"promised": sats}}})
        send(ctx, thing(ctx, "Custody floor line"), {"type": "dispatch", "request": rid})
    ctx.emit("paper_signed", target=ctx.self, reach=1, who=ctx.actor.id)
    tell_parties(ctx, rid, r, stage)
    return {"request": rid, "stage": stage}
