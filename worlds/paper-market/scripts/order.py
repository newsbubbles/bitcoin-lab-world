use("common")
use("orders")

# buy, sell, move_custody, pledge, release, set_sales, set_depth and transfer_in_kind, at the desk itself or down a
# line to it. At the desk the answer is at once. Down a line the order travels, and so does the answer.

def check(ctx):
    if ctx.self.type == "desk":
        why = problem(ctx, books_of(ctx), ctx.actor.state.account, ctx.verb, ctx.params or {})
        return True if why is None else why
    if ctx.actor.type != "actor":
        return refuse("no_account", "the line is for those who work here", "", "account")
    if ctx.self.state.ends != "floor":
        return refuse("wrong_line", "this line does not go to the trading floor", "take the one that does", "line")
    if not ctx.self.state.working:
        return refuse("line_down", "the line is dead", "walk to the trading floor, or wait until it is mended", "line")
    return True

def apply(ctx):
    ctx.witnesses(ctx.actor)
    params = dict(ctx.params or {})
    if ctx.self.type == "desk":
        books = books_of(ctx)
        oid = accept(ctx, books, ctx.actor.state.account, ctx.verb, params)
        learn(ctx, ctx.actor, answer_note(ctx, oid, ctx.verb, None))
        ctx.emit("order_handed", target=ctx.self, reach=1, who=ctx.actor.id)
        return {"accepted": True, "order": oid}
    send(ctx, ctx.self, {"type": "order", "who": ctx.actor.id, "account": ctx.actor.state.account,
                         "kind": ctx.verb, "params": params, "back": ctx.self.id})
    ctx.emit("line_used", target=ctx.self, reach=1, who=ctx.actor.id)
    ctx.log("The order is on its way to the floor. The answer comes back on this line.")
    return {"sent": True}
