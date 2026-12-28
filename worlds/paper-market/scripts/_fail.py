def fail(ctx, books, why):
    # Nothing of the day settles. The question is kept, and asked again a few times before it waits for help.
    tries = books.state.question["tries"]
    stuck = tries >= 5
    ctx.patch(books, {"phase": "stuck" if stuck else "waiting"})
    ctx.emit("day_failed", target=books, reach=0, day=books.state.question["day"], why=why, tries=tries, stuck=stuck)
    if not stuck:
        ctx.schedule(300, "stage", thing(ctx, "Clearing House"), {"stage": "retry"})
