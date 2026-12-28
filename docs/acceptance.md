# Acceptance report

Written by `lab-world report`. Do not edit it by hand: run the command again.

Result: **every check passed**. These numbers describe a synthetic
model with chosen settings. They are not findings about a real market, and passing checks do not make them so.

## What the branches change

All branches start from one snapshot, one seed and the same Lab draws. Each value is the difference from A **on the same
day**, except depth, which is the value itself. A plain 0 is exactly equal. In the quiet runs the trader and the miner do nothing of their own, so the
market does exactly what the Lab does alone with the same inputs. In the lively runs they decide for themselves.

**Day 10**, bodies quiet:

| Branch | Price | sticky BTC | active BTC | inst BTC | miner BTC | dealer BTC | Realized cap ($M) | Depth ($M) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| B | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| C | +0.917% | 0 | 0 | +11,115 | 0 | -11,115 | -46.5 | 547.9 |
| C2 | 0 | -11,115 | 0 | +11,115 | 0 | 0 | -98.7 | 547.9 |
| D | 0 | -11,115 | 0 | +11,115 | 0 | 0 | -50.2 | 547.9 |
| E | +1.317% | 0 | 0 | +11,115 | 0 | -11,115 | -45.4 | 369.2 |
| E0 | -0.046% | 0 | 0 | 0 | 0 | 0 | -0.0 | 369.2 |
| F-gate-late | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| F-gate-never | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| F-cash-late | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |

**Day 30**, bodies quiet:

| Branch | Price | sticky BTC | active BTC | inst BTC | miner BTC | dealer BTC | Realized cap ($M) | Depth ($M) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 546.3 |
| B | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 546.3 |
| C | +0.952% | 0 | +442 | +11,115 | 0 | -11,557 | -7.8 | 546.3 |
| C2 | 0 | -11,115 | 0 | +11,115 | 0 | 0 | -96.5 | 546.3 |
| D | 0 | -11,115 | 0 | +11,115 | 0 | 0 | -50.2 | 546.3 |
| E | +0.838% | 0 | -1,277 | +11,115 | 0 | -9,838 | +126.7 | 273.2 |
| E0 | -0.614% | 0 | -1,998 | 0 | 0 | +1,998 | +137.1 | 273.2 |
| F-gate-late | +0.956% | 0 | +518 | +11,047 | 0 | -11,565 | -14.5 | 546.3 |
| F-gate-never | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 546.3 |
| F-cash-late | +0.956% | 0 | +518 | +11,047 | 0 | -11,565 | -14.5 | 546.3 |

**Day 10**, bodies lively:

| Branch | Price | sticky BTC | active BTC | inst BTC | miner BTC | dealer BTC | Realized cap ($M) | Depth ($M) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| B | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| C | +0.917% | 0 | 0 | +11,116 | 0 | -11,116 | -46.6 | 547.9 |
| C2 | 0 | -11,116 | 0 | +11,116 | 0 | 0 | -98.9 | 547.9 |
| D | 0 | -11,116 | 0 | +11,116 | 0 | 0 | -50.3 | 547.9 |
| E | +1.316% | 0 | 0 | +11,116 | 0 | -11,116 | -45.5 | 369.2 |
| E0 | -0.047% | 0 | 0 | 0 | 0 | 0 | -0.0 | 369.2 |
| F-gate-late | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| F-gate-never | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |
| F-cash-late | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 547.9 |

**Day 30**, bodies lively:

| Branch | Price | sticky BTC | active BTC | inst BTC | miner BTC | dealer BTC | Realized cap ($M) | Depth ($M) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 546.3 |
| B | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 546.3 |
| C | +0.957% | 0 | +444 | +11,116 | +61 | -11,622 | -7.5 | 546.3 |
| C2 | 0 | -11,116 | 0 | +11,116 | 0 | 0 | -96.7 | 546.3 |
| D | 0 | -11,116 | 0 | +11,116 | 0 | 0 | -50.3 | 546.3 |
| E | +0.856% | 0 | -1,269 | +11,116 | +74 | -9,921 | +127.4 | 273.2 |
| E0 | -0.612% | 0 | -1,998 | 0 | -20 | +2,017 | +137.2 | 273.2 |
| F-gate-late | +0.960% | 0 | +519 | +11,049 | +46 | -11,614 | -14.3 | 546.3 |
| F-gate-never | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 546.3 |
| F-cash-late | +0.960% | 0 | +519 | +11,049 | +46 | -11,614 | -14.3 | 546.3 |

## Orders that must not go through

| Tried | What the desk said | Did it change anything |
| --- | --- | --- |
| a purchase without the cash | `not_enough_cash` | no |
| a transfer before the gate | `gate_closed` | no |
| an order by the policy office | `no_account` | no |
| a transfer that the custodian does not confirm | `still waiting at the close` | no |

In the F branches the fund places the order of C, but the gate or the cash is late or never comes:

| Branch | Refused orders | Reasons | Day on which the fund got coins |
| --- | --- | --- | --- |
| F-gate-late | 5 | gate_closed | 15 |
| F-gate-never | 21 | gate_closed | never |
| F-cash-late | 5 | not_enough_cash | 15 |

## Checks of every day

After each day an independent check reads the books and the log. It looks at cash to the cent, the coins of every named
account to the satoshi, balances below zero, and a named cause behind every flow. It also asks the Lab each question again.
Then the saved run is replayed, with every answer from the record and none from the Lab.

| Branch | Bodies | Days checked | Problems found | Replay without the Lab |
| --- | --- | --- | --- | --- |
| A | quiet | 30 | none | same digests |
| A | lively | 30 | none | same digests |
| B | quiet | 30 | none | same digests |
| B | lively | 30 | none | same digests |
| C | quiet | 30 | none | same digests |
| C | lively | 30 | none | same digests |
| C2 | quiet | 30 | none | same digests |
| C2 | lively | 30 | none | same digests |
| D | quiet | 30 | none | same digests |
| D | lively | 30 | none | same digests |
| E | quiet | 30 | none | same digests |
| E | lively | 30 | none | same digests |
| E0 | quiet | 30 | none | same digests |
| E0 | lively | 30 | none | same digests |
| F-gate-late | quiet | 30 | none | same digests |
| F-gate-late | lively | 30 | none | same digests |
| F-gate-never | quiet | 30 | none | same digests |
| F-gate-never | lively | 30 | none | same digests |
| F-cash-late | quiet | 30 | none | same digests |
| F-cash-late | lively | 30 | none | same digests |

## Who was behind each flow

"Lab mechanism" is written where the Lab makes a flow by its own rule and no body decided it.

| Flow | Who was behind it (days, all branches together) |
| --- | --- |
| Active-owner spot | trader (290) |
| ETF spot | fund (10) |
| Expectation feedback | Lab mechanism (580) |
| Miner sales | miner (600) |
| Random flow | Lab mechanism (600) |
| Sticky-holder spot | holder (2) |

## Matched and unmatched comparison

The lively bodies again, up to the event day, from 12 positions of the Lab's random generator and with other small orders of the
trader. The first column compares each run with its own twin that had no purchase. The other two compare a day with the day
before, as somebody would who has no twin. The calibration page does the same for 200 opening books.

| Start | C against its own A | C, day 10 against day 9 | A, day 10 against day 9 |
| --- | --- | --- | --- |
| 0 | +0.915% | +1.176% | +0.258% |
| 1 | +0.916% | +0.901% | -0.015% |
| 2 | +0.920% | +0.835% | -0.084% |
| 3 | +0.917% | +0.712% | -0.203% |
| 4 | +0.916% | +1.029% | +0.111% |
| 5 | +0.916% | +1.168% | +0.250% |
| 6 | +0.916% | +0.531% | -0.382% |
| 7 | +0.917% | +0.505% | -0.409% |
| 8 | +0.915% | +1.079% | +0.162% |
| 9 | +0.915% | +1.155% | +0.237% |
| 10 | +0.916% | +0.711% | -0.203% |
| 11 | +0.916% | +0.156% | -0.753% |

## What each body could tell apart

The branches as one closed list, and the last question for each body: which of them fit everything that it has perceived so
far? The moments are those of day 10. The sets are exact for this list of 10 runs and for nothing else. The JSON file has the
table for every branch, and the observation that ruled out each one.

These are normalized observations, without the engine's own event numbers. A raw seat of this world shows those as well, and they
can tell a little more: see [the world's page](world.md).

**What really happened: C**

| Body | before the event | at submission | papers and receipts in | public close | own statement in | news wires in | end of the run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fund | C, C2, E, F-cash-late, F-gate-late, F-gate-never | C, C2, E, F-cash-late | C, C2, E | C, C2, E | C | C | C |
| Long-Term Holder | B, C, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, E, E0, F-cash-late | B, C, E, E0, F-cash-late | B, C, E, E0, F-cash-late | B, C, E, E0, F-cash-late | C | C |
| Custodian | B, C, C2, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, E, E0, F-cash-late | B, C, E, E0, F-cash-late | B, C, E, E0, F-cash-late | B, C, E, E0, F-cash-late | C | C |
| Active Trader | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | C | C |
| Miner | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | C | C | C |
| Market Maker | B, C, C2, D, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | C | C |
| Visitor | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | C | C | C | C |

**What really happened: C2**

| Body | before the event | at submission | papers and receipts in | public close | own statement in | news wires in | end of the run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fund | C, C2, E, F-cash-late, F-gate-late, F-gate-never | C, C2, E, F-cash-late | C, C2, E | C, C2, E | C2 | C2 | C2 |
| Long-Term Holder | C2 | C2 | C2 | C2 | C2 | C2 | C2 |
| Custodian | B, C, C2, E, E0, F-cash-late, F-gate-late, F-gate-never | C2 | C2 | C2 | C2 | C2 | C2 |
| Active Trader | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
| Miner | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
| Market Maker | B, C, C2, D, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
| Visitor | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |

**What really happened: D**

| Body | before the event | at submission | papers and receipts in | public close | own statement in | news wires in | end of the run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Fund | D | D | D | D | D | D | D |
| Long-Term Holder | D | D | D | D | D | D | D |
| Custodian | D | D | D | D | D | D | D |
| Active Trader | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
| Miner | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
| Market Maker | B, C, C2, D, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
| Visitor | B, C, C2, D, E, E0, F-cash-late, F-gate-late, F-gate-never | B, C, C2, D, E, E0, F-cash-late | B, C, C2, D, E, E0, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late | B, C2, D, F-cash-late |
