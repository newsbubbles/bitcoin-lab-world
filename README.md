# The Paper Market

A small economic world in [Embody](https://github.com/newsbubbles/embody) with the [Bitcoin Systems Lab](https://github.com/newsbubbles/bitcoin-lab) as its market. Seven actors in five rooms trade one coin on paper. Each of them knows only what has reached it.

It exists to ask one question: **from what somebody could see, what can they really know about what happened?**

This is a paper simulation. It has no market connection, no credentials and no real orders. The model's settings are declared assumptions. No number here is a forecast, an estimate of the real market or advice, and a passed test does not change that.

## What is in it

| Part | What it does |
|---|---|
| [The paper market](docs/world.md) | The world: named accounts, cash, orders, approvals, custody, news that takes time. The Lab clears each day through one verb |
| Ten branches | The same opening book and the same random numbers, with one thing changed: words only, a funded purchase, a matching sale, a gift in kind, a thinner market, a late gate |
| Identified sets | For each body at each moment: which branches fit everything that it has perceived so far, without the engine's own event numbers |
| [The blind test](docs/blind-test.md) | A sealed case, published evidence, one frozen answer and an opened truth that anyone can check. It is taken from a seat in a second small world |

## Results so far

- [Acceptance report](docs/acceptance.md): what each branch changes, the refusals, conservation, replay, and what each body could tell apart.
- [Calibration](docs/calibration.md): how scripted researchers score. No mind has taken a scored test yet.

Three things that the report shows, in this model only:

1. A purchase paid with new cash moves the price by 0.92% on its day, against its own twin with no purchase. The same coins given in kind move nothing.
2. A purchase with an equal sale, and a gift in kind, leave the same price, depth and totals on all 30 days. The square cannot tell them apart. The custodian can, on the day itself.
3. Without the twin, the same purchase looks like anything from 0.16% to 1.18%, because the market also moves by itself.

## Run it

Python 3.11 or later, with [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run lab-world run C --lively
uv run lab-world replay runs/C-lively.json
uv run lab-world report
```

| Command | What it does |
|---|---|
| `run BRANCH` | Runs one branch for 30 days, checks it and saves its record in `runs/`. `--lively` lets the trader and the miner decide for themselves |
| `replay FILE` | Runs a saved record again. The Lab is not called, and the digests must be the same |
| `report` | Runs all branches and writes the acceptance report. About a minute and a half |
| `calibrate` | Gives the scripted researchers many tests and writes the calibration page. About a minute |
| `test --mask totals --folder DIR` | Holds one blind test. See [the guide](docs/blind-test.md) |
| `check REPORT` | Works a finished test out again from its key, and compares every part of the report: truth, log, answer, receipt and score |
| `opening` | Writes the state before day 1, as the Lab makes it |

The branches are `A`, `B`, `C`, `C2`, `D`, `E`, `E0`, `F-gate-late`, `F-gate-never` and `F-cash-late`. [The world's page](docs/world.md) says what each one is.

## Tests

```
uv run pytest -n 6
```

Many of the tests are fuzz tests, which use new random cases on each run. A failure prints a small case that repeats it. `--hypothesis-seed=N` repeats a whole run, and `FUZZ=10` in the environment makes it ten times as long.

## Where things are

```
worlds/paper-market/     the world: its places, cast, verbs, rules and handbook
worlds/reading-room/     the second world, for blind tests
src/lab_world/
  oracle.py              the one verb that the Lab answers
  session.py             run a world day by day, record it and replay it
  audit.py               independent checks of a finished run
  branches.py            the ten branches
  views.py, study.py     what each body perceived, and which cases that leaves open
  blind/                 draws, masks, commitment, score, checks, scripted researchers
  reading_room.py        the blind test through a real seat
```

The Lab and Embody are used as they are, each pinned to one commit. Neither knows about this repository.

The design is [revision 5 of the proposal](https://github.com/newsbubbles/bitcoin-lab/blob/main/docs/architecture/embody-world-proposal.md) in the Lab's repository.

## Licence

MIT.
