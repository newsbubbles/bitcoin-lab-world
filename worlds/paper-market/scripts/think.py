use("common")
use("orders")
use("rules")

# One body decides. Its rule sees its own view and nothing else, and the record says what was known and by when.
# A body that someone holds decides for itself, so its rule stays silent.

def draw_for(ctx, account, purpose, day):
    text = "|".join([books_of(ctx).state.experiment_seed, "actor", account, str(day), purpose])
    return int(sha256(text)[:13], 16) / 4503599627370496

def on(ctx, event):
    if event.kind != "think":
        return None
    body = ctx.get(event.payload["body"])
    if ctx.embodied(body):
        return None
    day = int(ctx.t // 86400) + 1
    cutoff = ctx.t
    seen = body.state.seen or {}
    view = {"day": day, "plan": body.state.plan or {}, "config": body.state.config or {}, "seen": seen,
            "draw": draw_for(ctx, body.state.account or body.state.role, "order", day)}
    for d in decide(body.state.role, view):
        used = [seen[k] for k in d["rests_on"] if k in seen]
        for note in used:
            if note["available_at"] > cutoff:
                ctx.reject("a decision used something that was not known yet")
        done = ctx.act(body, d["verb"], thing(ctx, d["on"]), d["params"])
        if not done["ok"]:
            why = {"code": done.get("code") or "refused", "reason": done.get("reason"), "hint": done.get("hint")}
            ctx.emit("order_refused", target=books_of(ctx), reach=0, account=body.state.account or body.state.role,
                     order_kind=d["verb"], code=why["code"], field=None, hint=why["hint"], day=day)
            learn(ctx, body, answer_note(ctx, None, d["verb"], why))
        ctx.emit("decided", target=body, reach=0, seen_by=[body.id], day=day, cutoff=cutoff, verb=d["verb"],
                 params=d["params"], why=d["why"], evidence=[[n["key"], n["n"]] for n in used],
                 learned_through=max([0] + [n["n"] for n in seen.values()]), draw=view["draw"], ok=done["ok"])
