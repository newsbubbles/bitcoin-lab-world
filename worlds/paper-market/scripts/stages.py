use("common")
use("orders")
use("digest")

# The fixed order of a day: publish, decide, cut-off and reduce, then the question to the clearing house.
# Verify, settle and close are in clearing.py, because they wait for the answer.
FIELDS = ["etf_usd_m", "treasury_usd_m", "otc_usd_m", "active_usd_m", "sticky_usd_m", "expectation_usd_m",
          "long_usd_m", "short_usd_m", "issuance_btc", "deposit_btc", "rotation_btc"]
INPUT_OF = {"inst": "etf_usd_m", "active": "active_usd_m", "sticky": "sticky_usd_m"}

def publish(ctx, books, day):
    # Money that is due today arrives, the miner pays its costs, and the desk opens.
    key = str(day)
    rest = books.state.rest_of_market
    for name in sorted(books.state.accounts):
        a = books.state.accounts[name]
        due = (a["transit"] or {}).get(key, 0)
        fund = (a["funding"] or {}).get(key, 0)
        approved = gate_word(books, "floor") == "open"
        available = a["available"] + due + (fund if approved else 0)
        cost = min(a["daily_cost"], available)
        rest += cost
        ctx.patch(books, {"accounts": {name: {"available": available - cost, "unpaid": a["daily_cost"] - cost,
                                              "credited": a["credited"] + (0 if approved else fund),
                                              "transit": {key: None}, "funding": {key: None}}}})
    ctx.patch(books, {"day": day, "phase": "open", "rest_of_market": rest})
    ctx.emit("day_opened", target=books, reach=0, day=day)
    house = thing(ctx, "Clearing House")
    for b in ctx.find(type="actor", limit=50):
        if b.state.role == "policy":
            think_soon(ctx, b, 0)
    ctx.schedule(10800, "stage", house, {"stage": "decide", "day": day})
    ctx.schedule(36000, "stage", house, {"stage": "cutoff", "day": day})

def share_out(amounts, total, part):
    # Split `part` over the amounts in proportion, in whole cents. Leftover cents go to the largest remainders.
    out = {}
    left = part
    order = []
    for k in sorted(amounts):
        out[k] = part * amounts[k] // total
        left -= out[k]
        order.append([0 - (part * amounts[k] % total), k])
    for pair in sorted(order)[:left]:
        out[pair[1]] += 1
    return out

def reduce(books, day):
    orders = books.state.orders or {}
    inputs = {"day": day}
    for f in FIELDS:
        inputs[f] = 0.0
    inputs["issuance_btc"] = books.state.issuance_btc
    split = {}
    for cohort in sorted(INPUT_OF):
        sides = {"buy": {}, "sell": {}}
        for oid in sorted(orders):
            o = orders[oid]
            if o["kind"] in sides and books.state.accounts[o["account"]]["cohort"] == cohort:
                sides[o["kind"]][oid] = o["cents"]
        buys = sum(sides["buy"].values())
        sells = sum(sides["sell"].values())
        matched = min(buys, sells)
        for kind in ["buy", "sell"]:
            total = buys if kind == "buy" else sells
            if total > 0:
                parts = share_out(sides[kind], total, matched)
                for oid in parts:
                    split[oid] = {"matched": parts[oid], "rest": sides[kind][oid] - parts[oid]}
        inputs[INPUT_OF[cohort]] = (buys - sells) / 100000000
    background = (books.state.background or {}).get(str(day), 0.0)
    inputs["active_usd_m"] += background
    sats = 0
    settings = {}
    for oid in sorted(orders):
        o = orders[oid]
        if o["kind"] == "move_custody":
            sats += o["sats"]
        elif o["kind"] == "set_sales":
            settings["miner_sell_pct"] = float(o["value"])
        elif o["kind"] == "set_depth":
            settings["reference_depth_usd_m"] = float(o["value"])
    inputs["deposit_btc"] = sats / SAT
    kind_cents = 0
    moves = []
    for rid in sorted(books.state.requests or {}):
        r = books.state.requests[rid]
        if r["stage"] == "dispatched":
            kind_cents += r["cents"]
            moves.append(rid)
    inputs["otc_usd_m"] = kind_cents / 100000000
    now = books.state.snapshot["mechanism"]
    changed = {}
    for k in settings:
        if settings[k] != now[k]:
            changed[k] = settings[k]
    return {"id": "day-" + str(day), "day": day, "inputs": inputs, "settings": changed, "split": split, "moves": moves,
            "background_usd_m": background, "tries": 0}

def ask(ctx, books):
    # The clerk puts the day's question to the clearing house. The books already hold it, so a second try asks the same.
    q = books.state.question
    ctx.patch(books, {"phase": "clearing", "question": {"tries": q["tries"] + 1}})
    clerk = thing(ctx, "Clerk")
    got = ctx.act(clerk, "clear_day", thing(ctx, "Clearing House"),
                  {"request": q["id"], "day": q["day"], "snapshot": books.state.snapshot, "settings": q["settings"],
                   "inputs": q["inputs"]})
    if not got["ok"]:
        fail(ctx, books, "no answer can come: " + str(got.get("reason")))

use("fail")

def on(ctx, event):
    books = books_of(ctx)
    stage = event.payload["stage"]
    day = event.payload.get("day")
    if stage == "publish":
        publish(ctx, books, day)
    elif stage == "decide":
        for b in ctx.find(type="actor", limit=50):
            if b.state.role != "policy":
                think_soon(ctx, b, 0)
    elif stage == "cutoff":
        ctx.patch(books, {"question": None})
        ctx.patch(books, {"question": reduce(books, day)})
        ask(ctx, books)
    elif stage == "retry" and books.state.phase == "waiting":
        ask(ctx, books)
    elif stage == "restart" and books.state.phase in ["waiting", "stuck"]:
        ctx.patch(books, {"question": {"tries": 0}})
        ask(ctx, books)
