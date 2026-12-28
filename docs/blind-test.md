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
3. The researcher asks for days. The log has each request, and each page that really arrived, with its digest. A page has arrived when the world took it into the reader's notebook.
4. The researcher hands in one answer, and it is frozen. The answer comes back with a **receipt**: a SHA-256 of the commitment and the whole log, with the answer in it. The runner writes the receipt down before it opens anything.
5. The truth is opened. Anyone can check the report.

## Check a report

```
uv run lab-world check ../tests/one/report.json --commitment <the kept one> --receipt <the kept one>
```

The command draws the case again from its key, runs it, and works out which branches fit. Then it compares every part of the report: the truth, the briefing, the order and pages of the log, the answer, the receipt and the score. It believes nothing that the report says about itself. A change to any one part fails.

**What a report cannot show by itself is when it was written.** A runner could write a whole new report that agrees with itself. This is why the two hashes matter: somebody else has to hold the commitment from before the test, and the receipt from before the opening. The reader's own seat gets the receipt with the answer, so the reader is one such person. Without `--commitment` and `--receipt` the command says that these two were not compared.

## Hold a test

The researcher sits in the reading room, a second Embody world with one desk and one chair. The truth is never in that world.

```
uv run lab-world test --mask totals --folder ../tests/one
```

This prints the commitment and an invite link, and then waits. The link opens once and is good for a day. When the answer is in, the command prints the receipt and writes it to `receipt.json`. After that it opens the truth, writes `report.json` and stops.

For a scored test, name a new list that nobody has used:

```
uv run lab-world test --mask totals --folder ../tests/two --purpose scored --bank spring-one
```

- Keep the process running. The truth is only in its memory, so stopping it loses the test. If it is killed by force, the room's server can stay behind. The next test on that port then refuses to start.
- The room listens on this machine only, on port 8973 unless `--port` says another.
- Read `commitment.json` out to somebody before the test starts, or publish it. A commitment that nobody saw proves nothing. Do the same with `receipt.json` before you pass on the report.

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

An answer is held against two sets of evidence. A reader who asked for three days is judged fairly by the first, and the second shows what it could have known.

| Evidence | Meaning |
|---|---|
| `read` | The days that really arrived. With no page at all, every branch still fits |
| `offered` | All the days of the test |

`days` lists both, and `complete` says whether they are the same. Only a test that is `complete` says anything about how well a mind reads the evidence. A mind that stops early shows something else: when it chose to stop.

| Field | Meaning |
|---|---|
| Unknown | It made no claim |
| Misses the truth | Its list does not have the branch that really happened |
| Too certain, for `read` and for `offered` | It ruled out a branch that this evidence does not rule out |
| Too wide, for each | It kept a branch that the evidence rules out. Only known with a published list |
| Same set, for each | Exactly the branches that fit. Only known with a published list |
| Separable, for each | Whether the evidence leaves one branch only. In `open` mode one known branch is no proof of that, because another opening book could fit too. The field is then empty |
| Effect covered, width, sign | The same for a stated range of the price effect |

[The calibration page](calibration.md) shows these numbers for scripted researchers. One of them, `price-jump`, looks at the size of the price move alone. It misses the truth in about half of its tests. A mind has to do better than that before its score says anything.

## What has been tested

- Two cases that differ only behind the mask give the reader the same room, byte for byte.
- The key, the branch, the draw and the digests are searched for in the whole room, before and after the answer. They are not there.
- The words of a refusal depend on the call and never on the case.
- All answers are worked out before the desk opens. A slow reply says nothing about the case.
- The reader cannot answer for the desk, and cannot hand in twice.
- Random sequences of requests, late answers and refusals: the days in the score are the days in the notebook.
- Random changes to every part of a finished report: the check finds each one.

## Limits

- The Lab is public. In `bank` mode a researcher with a computer can run the whole list and read off the exact set. That is allowed: it is the scripted researcher `by-list`. The test then measures whether a mind finds that way and reports it honestly.
- A runner who wants a certain case can try many keys before it commits. The commitment stops a change after the test starts, and nothing before. If this matters, let a second person give part of the key.
- 12 days, four branches and one event size. A good score here is a good score at this question, about a synthetic market.
- All days are on offer at once, so this is reconstruction after the fact. It is not a forecast.
- One test is one case. For a rate, hold many.
