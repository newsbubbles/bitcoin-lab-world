# Shared by every script that needs it: `use("common")`. Money is whole cents, coins are whole satoshis.
SAT = 100000000
FLOOR_LINE = {"fund": "Fund floor line", "holder": "Custody floor line", "custodian": "Custody floor line",
              "miner": "Mine floor line", "trader": None, "maker": None}

def thing(ctx, name):
    found = ctx.find(name=name, limit=1)
    return found[0] if found else None

def books_of(ctx):
    return ctx.find(type="books", limit=1)[0]

def body_of(ctx, account):
    for b in ctx.find(type="actor", limit=50):
        if b.state.account == account:
            return b
    return None

def refuse(code, reason, hint, field=None):
    text = reason if field is None else reason + " (" + field + ")"
    return {"code": code, "reason": text, "hint": hint, "field": field}

def usd(cents):
    return "$" + str(cents // 100) + "." + ("0" + str(cents % 100))[-2:]

def is_number(x):
    # a finite number; true and false are not numbers here
    if isinstance(x, bool) or not (isinstance(x, int) or isinstance(x, float)):
        return False
    return x == x and abs(x) < 1e300

def whole(value):
    # a whole number of dollars or coins that a person could mean; None for anything else
    if not is_number(value) or value <= 0 or value > 1000000000000:
        return None
    return value

# ---- what a body learns ----

def observation(ctx, key, value, unit, kind, scope, evidence, source, event_day, stage, observed_at, lineage, transform):
    return {"key": key, "event_time": {"day": event_day, "stage": stage}, "observed_at": observed_at,
            "available_at": ctx.t, "source": source, "version": 1, "lineage": lineage, "value": value, "unit": unit,
            "kind": kind, "scope": scope, "evidence": evidence, "transform": transform}

def learn(ctx, body, note):
    # The one door for facts into a body: its latest value for the key, and a private event that keeps the history.
    n = (body.state.learned or 0) + 1
    record = dict(note)
    record["available_at"] = ctx.t
    record["n"] = n
    ctx.patch(body, {"learned": n, "seen": {note["key"]: None}})
    ctx.patch(body, {"seen": {note["key"]: record}})
    ctx.emit("learned", target=body, reach=0, seen_by=[body.id], note=record)

def room_learns(ctx, place, note):
    for b in ctx.children(place, "actor"):
        learn(ctx, b, note)

# ---- channels ----

def send(ctx, line, message):
    # Put a message on a line. It comes out at the other end after the line's delay, if the line works.
    if not line.state.working:
        return False
    ctx.schedule(line.state.delay_s, "deliver", thing(ctx, "Switchboard"), {"line": line.id, "message": message})
    return True

def think_soon(ctx, body, after):
    ctx.schedule(after, "think", thing(ctx, "Switchboard"), {"body": body.id})
