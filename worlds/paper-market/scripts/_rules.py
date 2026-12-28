# The written rule of each actor. A rule is given one thing, `view`: what this body has learned (`seen`), its own plan
# and settings, the calendar day and a draw of its own. It gets no ctx, so it cannot read anything else in the world.
# It returns the deeds it chose, each with the observations that it rests on.

def seen_value(view, key):
    note = view["seen"].get(key)
    return None if note is None else note["value"]

def deed(verb, on_what, params, why, rests_on):
    return {"verb": verb, "on": on_what, "params": params, "why": why, "rests_on": rests_on}

def due(view, name):
    # The planned step of that name, if its day has come.
    step = view["plan"].get(name)
    return step if step is not None and view["day"] >= step["day"] else None

def policy_rule(view):
    out = []
    for name in ["announce", "open_gate", "close_gate"]:
        step = view["plan"].get(name)
        if step is not None and view["day"] == step["day"]:
            out.append(deed(name, "Notice Board", {"text": step["text"]} if name == "announce" else {}, "planned", []))
    return out

def once(view, name, verb, on_what, params):
    # A planned order, sent again each day until the desk takes it.
    step = due(view, name)
    last = seen_value(view, "order " + verb)
    if step is None or (last is not None and last["accepted"]):
        return []
    return [deed(verb, on_what, params, "planned from day " + str(step["day"]), ["announcement", "gate", "order " + verb])]

def fund_rule(view):
    if seen_value(view, "announcement") is None:
        return []
    out = []
    buy = view["plan"].get("buy")
    if buy is not None:
        out += once(view, "buy", "buy", "Fund floor line", {"usd": buy["usd"]})
    ask = view["plan"].get("transfer")
    if ask is not None:
        out += once(view, "transfer", "transfer_in_kind", "Fund custody line", {"usd": ask["usd"]})
    return out

def holder_rule(view):
    r = seen_value(view, "request")
    if r is not None and r["stage"] == "asked":
        return [deed("agree" if view["config"].get("agrees") else "decline", "Transfer Desk", {"request": r["request"]},
                     "standing answer to requests", ["request"])]
    sell = view["plan"].get("sell")
    return [] if sell is None else once(view, "sell", "sell", "Custody floor line", {"usd": sell["usd"]})

def custodian_rule(view):
    r = seen_value(view, "request")
    if r is None or r["stage"] != "agreed" or not view["config"].get("confirms"):
        return []
    return [deed("confirm", "Transfer Desk", {"request": r["request"]}, "the holder agreed", ["request"])]

def trader_rule(view):
    # A small seeded order, inside its own cash and coins as last stated to it.
    limit = view["config"].get("max_usd", 0)
    own = seen_value(view, "statement")
    price = seen_value(view, "price")
    if limit <= 0 or own is None or price is None:
        return []
    signed = int((view["draw"] * 2 - 1) * limit)
    if signed > 0:
        size = min(signed, own["available"] * 100 // 11500)
        return [] if size < 1 else [deed("buy", "Dealing Desk", {"usd": size}, "seeded draw", ["statement", "price"])]
    size = min(0 - signed, int((own["sats"] - own["pledged"]) * price / 100000000 * 0.9))
    return [] if size < 1 else [deed("sell", "Dealing Desk", {"usd": size}, "seeded draw", ["statement", "price"])]

def miner_rule(view):
    # Sell enough of the day's new coins to pay the day and refill the cash buffer a little. Nothing when `fixed`.
    c = view["config"]
    price = seen_value(view, "price")
    own = seen_value(view, "statement")
    if c.get("fixed", True) or price is None or own is None:
        return []
    short = max(0, c["buffer_usd"] - own["available"] / 100)
    need = c["daily_cost_usd"] + short / 10
    pct = min(100.0, max(0.0, round(100 * need / (c["new_btc"] * price), 1)))
    return [deed("set_sales", "Mine floor line", {"pct": pct}, "daily cost and cash buffer", ["price", "statement"])]

def maker_rule(view):
    step = view["plan"].get("depth")
    if step is None or view["day"] != step["day"]:
        return []
    return [deed("set_depth", "Dealing Desk", {"usd_m": step["usd_m"]}, "planned", [])]

def decide(role, view):
    if role == "policy":
        return policy_rule(view)
    if role == "fund":
        return fund_rule(view)
    if role == "holder":
        return holder_rule(view)
    if role == "custodian":
        return custodian_rule(view)
    if role == "trader":
        return trader_rule(view)
    if role == "miner":
        return miner_rule(view)
    if role == "maker":
        return maker_rule(view)
    return []
