def post(ctx, note):
    # On the board, to whoever stands in the square, and onto every wire.
    board = thing(ctx, "Notice Board")
    ctx.patch(board, {"latest": {note["key"]: None}})
    ctx.patch(board, {"latest": {note["key"]: note}})
    ctx.emit("posted", target=board, reach=1, about=note["key"])
    room_learns(ctx, board.parent, note)
    for wire in ctx.find(type="wire", limit=20):
        send(ctx, wire, {"type": "news", "note": note})
