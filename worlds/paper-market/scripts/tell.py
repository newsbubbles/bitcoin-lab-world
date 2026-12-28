use("common")
# Tell one person here something. They learn that you said it, not that it is so.
def check(ctx):
    text = (ctx.params or {}).get("claim")
    if ctx.target.type != "actor":
        return refuse("nobody_there", "it does not listen", "tell a person", "target")
    if not isinstance(text, str) or not text.strip() or len(text) > 400:
        return refuse("bad_text", "say what you want them to know, in 400 letters at most", "give params claim", "claim")
    return True

def apply(ctx):
    ctx.witnesses(ctx.actor, ctx.target)
    who = ctx.actor.name
    learn(ctx, ctx.target, observation(ctx, "told by " + who, ctx.params["claim"], None, "claim", "what " + who + " said",
                                       "reported", who, int(ctx.t // 86400) + 1, "observe", ctx.t, [], None))
