# What the desk hands over goes into the notebook of whoever asked, so a reader with a short memory loses nothing.
def on(ctx, event):
    if not event.payload.get("ok"):
        return None
    reader = ctx.get(event.payload["to"])
    if event.payload.get("verb") == "submit":
        ctx.patch(reader, {"answered": True})
        return None
    pages = {}
    for page in event.payload.get("data") or []:
        pages[str(page["day"])] = page
    ctx.patch(reader, {"notebook": pages})
