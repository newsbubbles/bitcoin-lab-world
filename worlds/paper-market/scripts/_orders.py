# What the trading floor accepts, and why not. `problem` reads only; `accept` writes only after `problem` found nothing.
WORST_FILL_PPM = 1142200
MAX_ORDERS = 20
TRADES = ["inst", "active", "sticky"]

def sats_for(cents, price):
    return int(cents * 1000000 / price)

def committed(books, account, today):
    # Satoshis of this account that open sales already speak for.
    price = books.state.snapshot["state"]["price_usd"]
    total = 0
    for oid, o in (books.state.orders or {}).items():
        if o["account"] == account and o["kind"] == "sell":
            total += sats_for(o["cents"], price) + 1
    return total

def free_sats(books, account):
    a = books.state.accounts[account]
    return a["sats"] - a["pledged"] - a["promised"] - committed(books, account, books.state.day)

def gate_word(books, place):
    return (books.state.gate or {}).get(place, "closed")

def problem(ctx, books, account, kind, params):
    accounts = books.state.accounts
    if account is None or account not in accounts:
        return refuse("no_account", "the desk trades only for those who have an account here",
                      "the policy office and the custodian hold none; ask someone who does", "account")
    if books.state.phase != "open":
        return refuse("desk_closed", "the desk takes no more orders for this day",
                      "it opens again at 06:00, after the last day has settled", "day")
    a = accounts[account]
    if len([1 for o in (books.state.orders or {}).values() if o["account"] == account]) >= MAX_ORDERS:
        return refuse("too_many_orders", "the desk has enough paper from you today", "come back tomorrow", "day")
    if kind == "transfer_in_kind":
        return refuse("needs_custodian", "the floor moves coins in kind only on the custodian's word",
                      "ask at the transfer desk in the custodian's office", "approval")
    if kind in ["buy", "sell"]:
        if a["cohort"] not in TRADES:
            return refuse("not_a_trading_account", "this account does not buy or sell by order",
                          "a miner sets the share of new coins it sells; a market maker sets its depth", "account")
        dollars = whole(params.get("usd"))
        if dollars is None or int(round(dollars * 100)) < 1:
            return refuse("bad_amount", "an order needs an amount in dollars, above zero", "give params usd, such as 500000", "usd")
        cents = int(round(dollars * 100))
        if kind == "buy":
            if a["needs_gate"] and gate_word(books, "floor") != "open":
                return refuse("gate_closed", "the floor has no word that settlement is open for this account",
                              "the policy office opens it at the notice board; the news takes a while to get here", "approval")
            need = (cents * WORST_FILL_PPM + 999999) // 1000000
            if a["available"] < need:
                return refuse("not_enough_cash", "the account cannot cover the worst possible fill of " + usd(need),
                              "cash on its way or waiting for approval cannot be spent; ask for less", "usd")
        elif free_sats(books, account) <= sats_for(cents, books.state.snapshot["state"]["price_usd"]):
            return refuse("not_enough_coins", "the account has too few free coins for that sale",
                          "pledged and promised coins cannot be sold; ask for less", "usd")
        return None
    if kind == "move_custody":
        btc = params.get("btc")
        size = whole(abs(btc)) if is_number(btc) else None
        if size is None or int(size * SAT) < 1:
            return refuse("bad_amount", "say how many coins to move", "above zero onto the exchange, below zero off it", "btc")
        sats = int(size * SAT)
        moving = sum([o["sats"] for o in (books.state.orders or {}).values() if o["account"] == account and o["kind"] == kind])
        if a["cohort"] not in TRADES:
            return refuse("not_a_trading_account", "this account keeps no named coins", "", "account")
        after = a["on_exchange"] + moving + (sats if btc > 0 else 0 - sats)
        if after < 0:
            return refuse("not_enough_coins", "fewer coins than that are on the exchange", "ask for less", "btc")
        if after > a["on_exchange"] and after > a["sats"] - a["pledged"] - a["promised"] - committed(books, account, 0):
            return refuse("not_enough_coins", "fewer free coins than that are in the vault", "ask for less", "btc")
        return None
    if kind == "set_sales":
        pct = params.get("pct")
        if a["cohort"] != "miner":
            return refuse("not_a_miner", "only a miner has new coins to sell", "use sell", "account")
        if not is_number(pct) or pct < 0 or pct > 100:
            return refuse("bad_amount", "a miner sells between 0 and 100 percent of the day's new coins",
                          "older coins are not sold through this order", "pct")
        return None
    if kind == "set_depth":
        size = params.get("usd_m")
        if a["cohort"] != "dealer":
            return refuse("not_a_market_maker", "only the market maker decides how deep it quotes", "", "account")
        if not is_number(size) or size < 100 or size > 2000:
            return refuse("bad_amount", "the depth aimed for is between 100 and 2000 million dollars", "give params usd_m", "usd_m")
        return None
    if kind == "pledge":
        size = whole(params.get("btc"))
        to = params.get("to")
        if a["cohort"] not in TRADES:
            return refuse("not_a_trading_account", "this account keeps no named coins to pledge", "", "account")
        if to not in accounts or to == account:
            return refuse("bad_party", "a pledge names another account", "name the account it is for", "to")
        if size is None or int(size * SAT) < 1:
            return refuse("bad_amount", "say how many coins to pledge", "give params btc, above zero", "btc")
        if free_sats(books, account) < int(size * SAT):
            return refuse("not_enough_coins", "the account has fewer free coins than that", "ask for less", "btc")
        return None
    if kind == "release":
        held = (books.state.pledges or {}).get(str(params.get("pledge")))
        if held is None or held["to"] != account:
            return refuse("no_such_pledge", "no pledge of that name is in favour of this account",
                          "only the one a pledge is for can release it", "pledge")
        return None
    return refuse("unknown_order", "the desk does not know that kind of order", "", "kind")

def next_name(ctx, books, account):
    # Papers are numbered per account. One count for all would tell each owner how much paper the others hand in.
    n = books.state.accounts[account]["papers"] + 1
    ctx.patch(books, {"accounts": {account: {"papers": n}}})
    return account + "-" + str(n)

def accept(ctx, books, account, kind, params):
    oid = next_name(ctx, books, account)
    a = books.state.accounts[account]
    order = {"account": account, "kind": kind, "day": books.state.day}
    if kind == "pledge":
        sats = int(params["btc"] * SAT)
        ctx.patch(books, {"accounts": {account: {"pledged": a["pledged"] + sats}},
                          "pledges": {oid: {"by": account, "to": params["to"], "sats": sats}}})
        return oid
    if kind == "release":
        held = books.state.pledges[str(params["pledge"])]
        owner = books.state.accounts[held["by"]]
        ctx.patch(books, {"accounts": {held["by"]: {"pledged": owner["pledged"] - held["sats"]}},
                          "pledges": {str(params["pledge"]): None}})
        return oid
    if kind in ["buy", "sell"]:
        order["cents"] = int(round(params["usd"] * 100))
        if kind == "buy":
            order["reserved"] = (order["cents"] * WORST_FILL_PPM + 999999) // 1000000
            ctx.patch(books, {"accounts": {account: {"available": a["available"] - order["reserved"],
                                                     "reserved": a["reserved"] + order["reserved"]}}})
    elif kind == "move_custody":
        order["sats"] = int(abs(params["btc"]) * SAT) * (1 if params["btc"] > 0 else -1)
    elif kind == "set_sales":
        order["value"] = params["pct"]
    elif kind == "set_depth":
        order["value"] = params["usd_m"]
    ctx.patch(books, {"orders": {oid: order}})
    return oid

def answer_note(ctx, oid, kind, why):
    value = {"kind": kind, "accepted": why is None, "order": oid}
    if why is not None:
        value["code"] = why["code"]
        value["reason"] = why["reason"]
        value["hint"] = why["hint"]
    return observation(ctx, "order " + kind, value, None, "receipt", "own order", "reported", "Dealing Desk",
                       int(ctx.t // 86400) + 1, "check", ctx.t, [], None)
