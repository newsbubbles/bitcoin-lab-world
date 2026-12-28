# The blind test

Somebody runs a hidden case, and a researcher works out from the published evidence what happened. The right answer is often "these three cannot be told apart", and the score rewards that.

## The question

One of four things happened on day 10, with $500M:

| Branch | What happened |
|---|---|
| A | Nothing |
| C | A fund bought coins on the market with new cash |
| C2 | A fund bought, and a long-term holder sold the same amount there on the same day |
| D | A long-term holder gave a fund the same amount in coins. No purchase and no payment |

The opening book and a daily background flow are drawn at random and stay hidden. The researcher knows the model, the branches, the ranges of the draws and the mask.

## What the researcher gets

The **mask** says which evidence is published.

| Mask | Evidence for each of 12 days |
|---|---|
| `price` | The closing price |
| `totals` | Also the depth and the coins of each kind of owner |
| `cap-1B`, `cap-100M`, `cap-10M`, `cap-1M` | Also the realized cap, rounded |
| `cap-exact` | Also the exact realized cap. A control: nobody in a real market sees this |
| `visitor`, `custodian` | Everything that this one body perceived, and nothing else |

The **mode** says how the case was drawn.

| Mode | The case | The set of branches that fit |
|---|---|---|
| `bank` | One of a published list of draws, times four branches | Exact for that list, and for nothing outside it |
| `open` | A sealed draw that is in no list | A lower bound: another opening book could fit too. The report says so |

## Order of a test

1. The runner draws the case from a new 256-bit key, runs the whole of it in the paper market, and works out every answer.
2. It publishes the **commitment**: a SHA-256 of the sealed truth with a random value. From now on the case cannot be changed.
3. The researcher asks for days. Each request is logged.
4. The researcher hands in one answer, and it is frozen.
5. The truth is opened. `lab-world check` tests it against the commitment, draws the case again from the key and works out again which branches fit. Anyone can do this.

## Hold a test

The researcher sits in the reading room, a second Embody world with one desk and one chair. The truth is never in that world.

```
uv run lab-world test --mask totals --folder ../tests/one
```

This prints the commitment and an invite link, and then waits. The link opens once and is good for a day. When the answer is in, the command writes `report.json` to the folder and stops.

For a scored test, name a new list that nobody has used:

```
uv run lab-world test --mask totals --folder ../tests/two --purpose scored --bank spring-one
```

- Keep the process running. The truth is only in its memory, so stopping it loses the test. If it is killed by force, the room's server can stay behind. The next test on that port then refuses to start.
- The room listens on this machine only, on port 8973 unless `--port` says another.
- Read `commitment.json` out to somebody before the test starts, or publish it. A commitment that nobody saw proves nothing.

## Send in a mind

Any program that can take a seat in an Embody world can take the test. With [body-harness](https://github.com/newsbubbles/body-harness):

```
BH_HOME=<a new folder> bh join <the invite link> --name reader --model <provider:model>
```

The seat's own brief says what to do. It asks for the days once, and they are then in its notebook. `look(part="you.state.notebook")` reads all of it.

For a test that counts:

| Rule | Why |
|---|---|
| A new `BH_HOME` for each test | Notes are shared by all seats of one home, and could carry an earlier answer |
| Another account or another machine for the researcher | It must not be able to read the test's folder, or the process that holds the truth |
| `imagine` off, which is the default | It cannot run the Lab, so it adds cost and no evidence |
| A spending limit | A mind that is lost can ask many times |
| Give the same test to the scripted baseline | A score means nothing without one |

The first two rules are **not enforced by this software**. Before anyone calls a result scored, somebody has to try to break them: attempt to read the truth from the researcher's side, and write down what was tried.

## The score

There is no total, because the faults are different and a sum would hide them.

| Field | Meaning |
|---|---|
| Unknown | It made no claim |
| Misses the truth | Its list does not have the branch that really happened |
| Too certain | It ruled out a branch that the evidence does not rule out |
| Too wide | It kept a branch that the evidence rules out. Only known with a published list |
| Right set | Exactly the branches that fit. Only known with a published list |
| Effect covered, width, sign | The same for a stated range of the price effect |

[The calibration page](calibration.md) shows these numbers for scripted researchers. One of them, `price-jump`, looks at the size of the price move alone. It misses the truth in about half of its tests. A mind has to do better than that before its score says anything.

## What has been tested

- Two cases that differ only behind the mask give the reader the same room, byte for byte.
- The key, the branch, the draw and the digests are searched for in the whole room, before and after the answer. They are not there.
- The words of a refusal depend on the call and never on the case.
- All answers are worked out before the desk opens. A slow reply says nothing about the case.
- The reader cannot answer for the desk, and cannot hand in twice.

## Limits

- The Lab is public. In `bank` mode a researcher with a computer can run the whole list and read off the exact set. That is allowed: it is the scripted researcher `by-list`. The test then measures whether a mind finds that way and reports it honestly.
- A runner who wants a certain case can try many keys before it commits. The commitment stops a change after the test starts, and nothing before. If this matters, let a second person give part of the key.
- 12 days, four branches and one event size. A good score here is a good score at this question, about a synthetic market.
- All days are on offer at once, so this is reconstruction after the fact. It is not a forecast.
- One test is one case. For a rate, hold many.
