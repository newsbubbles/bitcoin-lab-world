# What the desk hands over goes into the notebook of whoever asked, so a reader with a short memory loses nothing.
def on(ctx, event):
    if not event.payload.get("ok"):
        return None
    reader = ctx.get(event.payload["to"])
    verb = event.payload.get("verb")
    if verb == "submit":
        ctx.patch(reader, {"answered": True, "receipt": event.payload["data"]["receipt"]})
        return None
    if verb == "acknowledge":
        ctx.patch(reader, {"acknowledged": True})
        return None
    pages = {}
    for page in event.payload.get("data") or []:
        pages[str(page["day"])] = page
    ctx.patch(reader, {"notebook": pages})
