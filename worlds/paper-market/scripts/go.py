use("common")
# Walk to a place next to this one. News on a wire is faster than any walker, so nobody can outrun it.
def check(ctx):
    for e in ctx.edges(ctx.actor.parent, "connects_to", "out"):
        if e["target"] == ctx.target.id:
            return True
    return refuse("no_way", "there is no way there from here", "perceive lists the ways out", "place")

def finish(ctx):
    ctx.move(ctx.actor, ctx.target)
    ctx.emit("arrived", target=ctx.target, reach=1, who=ctx.actor.id)

def apply(ctx):
    ctx.log("You set out. It takes an hour.")
