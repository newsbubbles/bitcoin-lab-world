---
name: paper-market
description: How a day goes in the paper market, where to stand for what, and how to hand over an order.
for: [everyone]
---

# A seat in the paper market

This is a paper market for one coin. Nothing in it is a real price, a forecast or advice. No order leaves the world.

Your own view is the truth here. When this page and `perceive()` disagree, believe `perceive()`.

## A day

- **06:00** the desk opens. **16:00** it closes. An order after that is refused until the desk opens again.
- Every order of a day gets the same price, whoever was first. There is no reason to hurry.
- After the close the price goes up on the Notice Board. If you have an account, your own statement reaches you.

## Where things are

| You want to | Go to | And use |
|---|---|---|
| Read notices and the last price | Public Square | `read` on the Notice Board |
| Read the news elsewhere | The Trading Floor, the Custodian's Office, the Fund's Office or the Mine | `read` on the wire there. It is half an hour late |
| Order in person | Trading Floor | A verb on the Dealing Desk. The answer comes at once |
| Order from your own office | The room with your line | The same verb on the line. The answer comes back later, on that line |
| Agree to a transfer, or confirm one | Custodian's Office | `agree` or `decline` if the coins are yours, `confirm` or `refuse` if you are the custodian, on the Transfer Desk |

`go` takes you to the next place in an hour. All streets meet in the Public Square.

## Orders

| Verb | For whom | What to give |
|---|---|---|
| `buy`, `sell` | An account that trades | `usd`, an amount in dollars |
| `move_custody` | An account that trades | `btc`: above zero onto the exchange, below zero off it. The owner does not change |
| `pledge`, `release` | The owner gives a pledge, the one it is for releases it | `btc` and `to`, or `pledge` |
| `transfer_in_kind` | The fund, on its line to the custodian | `usd`. The holder must agree, then the custodian must confirm |
| `set_sales` | The miner | `pct`: how much of the day's new coins to sell |
| `set_depth` | The market maker | `usd_m`: the depth to aim for |

The desk keeps back more cash than your order, because nobody knows the price yet. The rest comes back at the close. Money from a sale can be spent the next morning.

A refusal says what is wrong and what would work. Read it before you try again.

## What you can know

- You see who is in the room and that somebody handed over an order. You do not see how much.
- What somebody tells you can be wrong. A paper from the desk is a receipt.
- `tell` reaches one person in the room. `say` reaches everyone in it.
- Nobody can tell you who holds how much in all, or how deep the market really is. Those are not known to anyone here.
