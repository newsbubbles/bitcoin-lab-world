# How the paper market works

## Who owns which number

The Lab is an **oracle**: a program outside the world that answers one verb, `clear_day`, on one thing in the world, the Clearing House. It keeps nothing between calls. The world sends yesterday's state and the day's totals. The Lab sends back the new state and a receipt.

| Number | Owner |
|---|---|
| Price, depth, futures, realized cap, supply, the coins of each kind of owner | The Lab |
| Named accounts, cash, orders, approvals, pledges, custody | The world |
| The coins of everybody who is not named | Nobody stores them. They are the total less the named accounts |

The kinds of owner are `sticky` (long-term holders), `active`, `inst` (funds), `miner` and `dealer`.

## One day

One world day is one Lab day.

| Time | What happens |
|---|---|
| 06:00 | Money that is due arrives, costs are paid, the desk opens. The policy office may put up a notice |
| 09:00 | The other actors decide |
| 16:00 | The desk closes. Orders are added up, and the Clearing House gets the day's question |
| After the answer | The world checks it. If anything is wrong, **nothing** settles and the day stays open |
| At the close | Fills, cash and coins post. The closing price goes up on the Notice Board |
| 16:10 | Each owner gets its own statement |
| 16:30 | The price comes out of the news wires |

The order in which orders arrive has no effect, so nobody wins by being faster. If the Lab does not answer, the same question is asked again. A late or repeated answer does nothing.

## Who is there

| Actor | Place | Account | What its written rule does |
|---|---|---|---|
| Policy Office | Public Square | none | Announces, and opens settlement |
| Visitor | Public Square | none | Nothing |
| Active Trader | Trading Floor | `trader` | A small order each day, from its own random numbers |
| Market Maker | Trading Floor | `maker` | Sets the depth it aims for |
| Fund | Fund's Office | `fund` | Buys with cash, or asks for coins in kind, once it hears that settlement is open |
| Long-Term Holder | Custodian's Office | `holder` | Agrees to a transfer or not, or sells |
| Custodian | Custodian's Office | none | Confirms a transfer after the holder has agreed |
| Miner | Mine | `miner` | Sells enough of the day's new coins for its costs |

The rules are short, written and synthetic. They are not a model of real people. No language model is in this world. A body that somebody holds decides for itself, and its rule stays silent.

The miner stands for all miners and the market maker for all dealers.

## What a body can know

Three filters lie on top of each other:

1. **Its own view.** A body learns what reached it, and the world writes down when. A rule gets only those notes and cannot read anything else.
2. **Only the outside of others.** Who it is, and that it handed over an order. Never the amount, the account, the plan or the reason. Each type of thing has a short list of what it shows, and a test fails when a new value is on neither the shown list nor the secret one.
3. **Locality.** A deed needs reach. A distant deed needs a line, which has two ends and a delay (ten minutes for a phone, half an hour for a wire) and can fail. News cannot change a decision before it could have arrived.

No body is ever told the totals of a kind of owner, the depth or the realized cap. Those are values of the model.

The price is the exception to locality. The Lab has one market, so the price is the same everywhere. Places decide who knows it and when.

## The branches

All branches start from one book, one seed and the same Lab draws. All but A carry the same announcement on day 3. The event day is day 10.

| Branch | What is different |
|---|---|
| A | Nothing: no announcement, and settlement never opens |
| B | The announcement, and settlement opens on day 10. Nothing else |
| C | As B, and the fund buys $500M |
| C2 | As C, and the holder sells $500M on the same day |
| D | As B, and the holder gives the fund $500M in coins. No money is paid |
| E | As C, and the market maker aims for half the depth |
| E0 | As E, without the purchase |
| F-gate-late | As C, but settlement opens on day 15 |
| F-gate-never | As C, but settlement never opens |
| F-cash-late | As C, but the fund's cash arrives on day 15 |

A has no announcement, so it is easy to tell from the others here. The interesting question is about the rest. The blind test has no announcement and no gate to see, so A is hidden there too.

## What is checked, and by whom

| Check | Where |
|---|---|
| Day, request, digests, the chain from yesterday's state, the size of every flow, supply | The world, before a day settles |
| Named accounts never hold more than their kind does | The world, before a day settles |
| Cash to the cent, coins to the satoshi, a named cause for every flow | `audit.py`, after a run, from the log alone |
| The Lab gives the same answer to the same question | `audit.py` |
| The same digests without the Lab | `replay` |

The world cannot find every wrong answer by itself. If the Lab sent a new state that is wrong but agrees with itself, with a matching receipt, the day would settle. The audit finds this, because it asks the Lab again. A run counts only after its audit.

## Three choices of version 1

- **A miner has no order.** The Lab sells a fixed share of new coins, so the miner sets that share.
- **A market maker has no order either.** It sets the depth to aim for, and the real depth moves there over some days.
- **A transfer in kind is a synthetic gift.** No money is paid and no fund shares are made, because the world has no shares.

There are no futures accounts, no lending, and no second market with another price.

## Playing in it

The world's own handbook page is for anyone who takes a seat: [`worlds/paper-market/handbook/paper-market.md`](../worlds/paper-market/handbook/paper-market.md).

A seat in this world is for exploring. **It is not a blind test.** The engine numbers all events of a world in one row, and an event that reaches a seat carries its number. Gaps in the numbers show that something happened elsewhere, although not what. For example, the visitor perceives the same in C2 and in D, and the numbers on the same events differ, because more happened elsewhere in D.

So there are two things to keep apart:

| | What it is |
|---|---|
| The identified sets | What a body's **normalized** observations leave open. Event numbers and ids are left out, and the body's own starting plan is put in |
| A raw seat here | The same observations with the engine's numbers on them. It can tell a little more than the sets say |

The blind test does not use a seat of this world. It takes place in the reading room, where nothing happens except what the reader does. There the whole raw output of the seat is tested to be the same for two cases that differ only behind the mask.
