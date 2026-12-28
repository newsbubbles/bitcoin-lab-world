use("common")

# The notice board in the square: an announcement, or the word that settlement is open or closed. The policy office
# writes, the square reads at once, and each wire carries it to one other place in that wire's own time.
def check(ctx):
    if ctx.actor.state.role != "policy":
        return refuse("not_the_policy_office", "only the policy office writes on this board", "say it aloud instead", "account")
    if ctx.verb == "announce":
        text = (ctx.params or {}).get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 400:
            return refuse("bad_text", "a notice needs words, 400 letters at most", "give params text", "text")
    return True

def apply(ctx):
    day = int(ctx.t // 86400) + 1
    if ctx.verb == "announce":
        note = observation(ctx, "announcement", ctx.params["text"], None, "claim", "public notice", "reported",
                           "Notice Board", day, "publish", ctx.t, [], None)
    else:
        note = observation(ctx, "gate", "open" if ctx.verb == "open_gate" else "closed", None, "claim", "settlement",
                           "reported", "Notice Board", day, "publish", ctx.t, [], None)
    post(ctx, note)
    return {"posted": note["key"]}

use("post")
