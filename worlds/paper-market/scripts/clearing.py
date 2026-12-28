use("common")
use("orders")
use("digest")
use("fail")
use("post")

COHORTS = ["sticky", "active", "inst", "miner", "dealer"]
BY_LABEL = {"ETF spot": "inst", "Active-owner spot": "active", "Sticky-holder spot": "sticky"}

def same(a, b, slack):
    return abs(a - b) <= slack

def numbers(x, names):
    if not isinstance(x, dict):
        return False
    for n in names:
        if not is_number(x.get(n)):
            return False
    return True

def asked_snapshot(books):
    # The snapshot as it was asked about: yesterday's, with today's named changes of settings.
    old = books.state.snapshot
    mechanism = dict(old["mechanism"])
    for k in books.state.question["settings"]:
        mechanism[k] = books.state.question["settings"][k]
    new = dict(old)
    new["mechanism"] = mechanism
    return new

def verify(books, data):
    # None when the answer is the answer to our question and its coins add up; else what is wrong with it.
    q = books.state.question
    if not isinstance(data, dict) or data.get("request") != q["id"] or data.get("day") != q["day"]:
        return "the answer is to another question"
    new = data.get("snapshot")
    r = data.get("receipt")
    if not isinstance(new, dict) or not isinstance(r, dict) or not isinstance(r.get("ledger"), dict):
        return "the answer is incomplete"
    sealed = dict(r)
    if sealed.pop("receipt_id", None) != digest(sealed):
        return "the receipt is not the one that was sealed"
    asked = asked_snapshot(books)
    if r.get("day") != q["day"] or digest(asked) != r.get("before_sha256"):
        return "the receipt starts from another state"
    if digest(new) != r.get("after_sha256"):
        return "the receipt ends in another state than the one sent"
    led = r["ledger"]
    if digest(led.get("inputs")) != digest(q["inputs"]):
        return "the receipt has other orders than ours"
    s = new.get("state")
    if not isinstance(s, dict) or not numbers(s, ["day", "price_usd", "supply_btc"]) or s["day"] != q["day"]:
        return "the new state is of another day"
    if s["price_usd"] <= 0:
        return "the day closed without a price"
    if new.get("mechanism") != asked["mechanism"] or new.get("profile") != asked["profile"]:
        return "the settings changed without an order"
    if not numbers(s.get("holdings_btc"), COHORTS) or not numbers(led, ["opening_price_usd", "execution_price_usd", "issued_btc"]):
        return "the holdings are not numbers"
    if led["opening_price_usd"] != asked["state"]["price_usd"] or led["execution_price_usd"] <= 0:
        return "the day opened at another price"
    held = dict(asked["state"]["holdings_btc"])
    held["miner"] += led["issued_btc"]
    if not isinstance(led.get("transfers"), list) or not isinstance(led.get("flows"), list):
        return "the answer is incomplete"
    for t in led["transfers"]:
        if not numbers(t, ["btc", "price_usd"]) or t.get("source") not in COHORTS or t.get("target") not in COHORTS or t["btc"] < 0:
            return "a transfer makes no sense"
        if "dealer" not in [t["source"], t["target"]] and [t["source"], t["target"]] != ["sticky", "inst"]:
            return "coins moved between two owners who did not deal"
        held[t["source"]] -= t["btc"]
        held[t["target"]] += t["btc"]
    for f in led["flows"]:
        if not numbers(f, ["usd_m"]) or f.get("owner") not in COHORTS or not isinstance(f.get("label"), str):
            return "a flow makes no sense"
    for c in COHORTS:
        if not same(held[c], s["holdings_btc"][c], 0.00001) or s["holdings_btc"][c] < 0:
            return "coins are missing or made from nothing in " + c
    if not same(sum(s["holdings_btc"].values()), s["supply_btc"], 0.00001):
        return "the holdings do not add up to the supply"
    return None

def filled_part(led, cohort):
    # How much of what the cohort asked for was done. Every named order of the cohort gets the same cut.
    unit = 1000000 / led["opening_price_usd"]
    wanted = sum([f["usd_m"] * unit for f in led["flows"] if f["owner"] == cohort])
    done = sum([t["btc"] for t in led["transfers"] if t["source"] == "dealer" and t["target"] == cohort])
    done -= sum([t["btc"] for t in led["transfers"] if t["source"] == cohort and t["target"] == "dealer"])
    if abs(wanted) < 0.000001:
        return 1.0
    part = done / wanted
    return 1.0 if part > 0.999999999 else max(0.0, part)

def settle(ctx, books, data):
    q = books.state.question
    led = data["receipt"]["ledger"]
    opened = led["opening_price_usd"]
    fill_price = led["execution_price_usd"]
    tomorrow = str(q["day"] + 1)
    acc = {}
    for n in books.state.accounts:
        acc[n] = dict(books.state.accounts[n])
        acc[n]["transit"] = dict(acc[n]["transit"] or {})
    rest = books.state.rest_of_market
    fills = {}
    by = {}
    orders = books.state.orders or {}
    for oid in sorted(orders):
        o = orders[oid]
        a = acc[o["account"]]
        if o["kind"] in ["buy", "sell"]:
            parts = q["split"][oid]
            done = parts["rest"] if filled_part(led, a["cohort"]) == 1.0 else int(parts["rest"] * filled_part(led, a["cohort"]))
            sats = sats_for(parts["matched"] + done, opened)
            cash = int(round(sats * fill_price / 1000000))
            fills[oid] = {"account": o["account"], "kind": o["kind"], "requested": o["cents"], "matched": parts["matched"],
                          "executed": done, "not_filled": o["cents"] - parts["matched"] - done, "sats": sats, "cash": cash,
                          "price_usd": fill_price, "consideration": "cash"}
            if parts["rest"] > 0:
                by[a["cohort"]] = by.get(a["cohort"], []) + [oid]
            if o["kind"] == "buy":
                a["sats"] += sats
                a["reserved"] -= o["reserved"]
                a["available"] += o["reserved"] - cash
                rest += cash
            else:
                a["sats"] -= sats
                a["on_exchange"] = min(a["on_exchange"], a["sats"])
                a["transit"][tomorrow] = a["transit"].get(tomorrow, 0) + cash
                rest -= cash
        elif o["kind"] == "move_custody":
            a["on_exchange"] = max(0, min(a["on_exchange"] + o["sats"], a["sats"]))
    asked_kind = q["inputs"]["otc_usd_m"] * 1000000 / opened
    moved_kind = sum([t["btc"] for t in led["transfers"] if t["source"] == "sticky" and t["target"] == "inst"])
    part = 1.0 if asked_kind < 0.000001 or moved_kind / asked_kind > 0.999999999 else moved_kind / asked_kind
    in_kind = {}
    for rid in q["moves"]:
        r = books.state.requests[rid]
        giver = acc[r["giver"]]
        giver["promised"] -= r["promised"]
        sats = sats_for(r["cents"], opened)
        sats = min(sats if part == 1.0 else int(sats * part), giver["sats"] - giver["pledged"] - giver["promised"])
        giver["sats"] -= sats
        giver["on_exchange"] = min(giver["on_exchange"], giver["sats"])
        acc[r["taker"]]["sats"] += sats
        in_kind[rid] = {"giver": r["giver"], "taker": r["taker"], "sats": sats, "price_usd": opened,
                        "consideration": "none, synthetic gift"}
    mined = int(round(sum([t["btc"] * t["price_usd"] for t in led["transfers"] if t["source"] == "miner"]) * 100))
    for n in sorted(acc):
        if acc[n]["cohort"] == "miner" and mined > 0:
            acc[n]["transit"][tomorrow] = acc[n]["transit"].get(tomorrow, 0) + mined
            rest -= mined
    holdings = data["snapshot"]["state"]["holdings_btc"]
    named = {}
    for n in acc:
        a = acc[n]
        if min(a["sats"], a["available"], a["reserved"], a["credited"], a["promised"], a["pledged"], a["on_exchange"]) < 0:
            return "account " + n + " would fall below zero"
        named[a["cohort"]] = named.get(a["cohort"], 0) + a["sats"]
    for c in named:
        if named[c] > holdings[c] * SAT + 1000:
            return "the named owners of " + c + " would hold more than all of them together"
    flows = []
    for f in led["flows"]:
        who = ["Lab mechanism"]
        if f["label"] in BY_LABEL:
            who = by.get(BY_LABEL[f["label"]], [])
            if f["label"] == "Active-owner spot" and q["background_usd_m"] != 0:
                who = who + ["declared background flow"]
        elif f["label"] == "Miner sales":
            who = ["miner"]
        flows.append({"label": f["label"], "owner": f["owner"], "usd_m": f["usd_m"], "by": who if f["usd_m"] != 0 else []})
    before = digest(books.state.snapshot)
    gone = {}
    for oid in orders:
        gone[oid] = None
    closed = {}
    for rid in q["moves"]:
        closed[rid] = {"stage": "settled"}
    ctx.patch(books, {"accounts": acc, "rest_of_market": rest, "orders": gone, "requests": closed, "snapshot": None,
                      "phase": "closed", "settled_day": q["day"]})
    ctx.patch(books, {"snapshot": data["snapshot"]})
    ctx.emit("day_settled", target=books, reach=0, day=q["day"], request=q["id"], inputs=q["inputs"], earlier=before,
             change=q["settings"], before=data["receipt"]["before_sha256"], after=data["receipt"]["after_sha256"],
             receipt=data["receipt"]["receipt_id"], fills=fills, in_kind=in_kind, flows=flows, miner_proceeds=mined,
             opening_price_usd=opened, execution_price_usd=fill_price)
    close(ctx, books, q["day"], data["snapshot"]["state"]["price_usd"], fills, in_kind)
    return None

def close(ctx, books, day, price, fills, in_kind):
    post(ctx, observation(ctx, "price", round(price, 2), "USD per BTC", "price", "the one market, close of day", "reported",
                          "Notice Board", day, "close", ctx.t, [], "rounded to cents"))
    for body in ctx.find(type="actor", limit=50):
        name = body.state.account
        if name is None:
            continue
        a = books.state.accounts[name]
        mine = {}
        for oid in fills:
            if fills[oid]["account"] == name:
                mine[oid] = fills[oid]
        for rid in in_kind:
            if name in [in_kind[rid]["giver"], in_kind[rid]["taker"]]:
                mine[rid] = in_kind[rid]
        value = {"available": a["available"], "reserved": a["reserved"], "credited": a["credited"],
                 "in_transit": sum((a["transit"] or {}).values()) + sum((a["funding"] or {}).values()), "done": mine}
        if a["cohort"] in TRADES:
            value["sats"] = a["sats"]
            value["pledged"] = a["pledged"]
        note = observation(ctx, "statement", value, "cents and satoshis", "stock", "own account", "reported", "Dealing Desk",
                           day, "close", ctx.t, [], None)
        line = thing(ctx, FLOOR_LINE[name] or "Dealing Desk")
        send(ctx, line, {"type": "private", "who": body.id, "note": note})
    ahead = (int(ctx.t // 86400) + 1) * 86400 + 21600 - ctx.t
    ctx.schedule(ahead, "stage", thing(ctx, "Clearing House"), {"stage": "publish", "day": day + 1})

def on(ctx, event):
    books = books_of(ctx)
    if books.state.phase != "clearing" or event.target != thing(ctx, "Clearing House").id:
        return None
    if event.kind == "oracle_lapsed":
        fail(ctx, books, "no answer came in time")
        return None
    if not event.payload.get("ok"):
        fail(ctx, books, "the clearing house said no: " + str(event.payload.get("text"))[:300])
        return None
    why = verify(books, event.payload.get("data"))
    if why is None:
        why = settle(ctx, books, event.payload["data"])
    if why is not None:
        fail(ctx, books, why)
