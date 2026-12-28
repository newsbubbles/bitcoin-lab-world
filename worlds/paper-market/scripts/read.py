use("common")

# Read a board, a wire or the papers waiting on a line. What is read reaches the reader now, not when it was written.
def apply(ctx):
    ctx.witnesses(ctx.actor)
    got = []
    for key in sorted(ctx.self.state.latest or {}):
        got.append(ctx.self.state.latest[key])
    kept = []
    for w in ctx.self.state.waiting or []:
        if w["who"] == ctx.actor.id:
            got.append(w["note"])
        else:
            kept.append(w)
    if len(kept) != len(ctx.self.state.waiting or []):
        ctx.patch(ctx.self, {"waiting": kept})
    if ctx.actor.type == "actor":
        for note in got:
            learn(ctx, ctx.actor, note)
    if not got:
        ctx.log("Nothing on it for you.")
    return {"read": got}
