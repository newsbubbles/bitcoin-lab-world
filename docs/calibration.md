# Calibration of the blind test

Written by `lab-world calibrate`. Do not edit it by hand: run the command again.

Each researcher here is a short script, not a mind. The table shows what the scores look like for a method that is right by
construction (`by-list`), one that reads who gained coins (`by-holdings`), the simple baseline that a real researcher must
beat (`price-jump`), and one that never commits to anything (`says-everything`). The keys are public, so nothing here is
a scored result, and none of these cases may be used in a scored test.

A researcher is held against the days that it asked for, and also against all days. `says-everything` shows why both are
needed: it reads nothing and rules out nothing, which is right for what it read and worth nothing.

How to read the columns. There is no total on purpose: the faults are different, and a sum would hide them.

| Column | Meaning |
|---|---|
| Unknown | It made no claim |
| Misses the truth | Its set does not have the branch that really happened |
| Read all | It asked for every day |
| Too certain | It ruled out a branch that the days it read do not rule out |
| Too wide | It kept a branch that the days it read rule out. Only known with a closed list |
| Right for what it read | Exactly the branches that fit the days it read. Only known with a closed list |
| Right for all days | Exactly the branches that fit all days. Only known with a closed list |
| Cannot be told apart | Tests in which more than one branch fits all days, so that the right answer is a list |
| Effect covered | Stated ranges of the price effect that have the real one in them |
| Wrong sign | Stated ranges that are wholly on the wrong side of zero |

## A closed, published list of cases

The hidden case is one of 32 opening books times four branches. The set of branches that fit is exact for this list, and
for nothing outside it. 100 tests for each line.

| Evidence | Researcher | Tests | Unknown | Read all | Misses the truth | Too certain | Too wide | Right for what it read | Right for all days | Cannot be told apart | Effect covered | Wrong sign | Mean width |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| price | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 83 | 100 of 100 | 0 | 0.0 |
| price | by-holdings | 100 | 100 | 0 | 0 | 0 | 0 | 0 of 100 | 0 of 100 | 83 | 0 of 0 | 0 |  |
| price | price-jump | 100 | 0 | 100 | 51 | 83 | 0 | 17 of 100 | 17 of 100 | 83 | 96 of 100 | 2 | 0.0828 |
| price | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 83 | 100 of 100 | 0 | 200.0 |
| totals | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 51 | 100 of 100 | 0 | 0.0 |
| totals | by-holdings | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 51 | 83 of 83 | 0 | 0.0 |
| totals | price-jump | 100 | 0 | 100 | 51 | 51 | 51 | 49 of 100 | 49 of 100 | 51 | 96 of 100 | 2 | 0.0828 |
| totals | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 51 | 100 of 100 | 0 | 200.0 |
| cap-1B | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 48 | 100 of 100 | 0 | 0.0 |
| cap-1B | by-holdings | 100 | 0 | 0 | 0 | 0 | 3 | 97 of 100 | 97 of 100 | 48 | 83 of 83 | 0 | 0.0 |
| cap-1B | price-jump | 100 | 0 | 100 | 51 | 51 | 51 | 49 of 100 | 49 of 100 | 48 | 96 of 100 | 2 | 0.0828 |
| cap-1B | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 48 | 100 of 100 | 0 | 200.0 |
| cap-100M | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 3 | 100 of 100 | 0 | 0.0 |
| cap-100M | by-holdings | 100 | 0 | 0 | 0 | 0 | 44 | 56 of 100 | 52 of 100 | 3 | 83 of 83 | 0 | 0.0 |
| cap-100M | price-jump | 100 | 0 | 100 | 51 | 51 | 51 | 49 of 100 | 49 of 100 | 3 | 96 of 100 | 2 | 0.0828 |
| cap-100M | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 3 | 100 of 100 | 0 | 200.0 |
| cap-10M | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 3 | 100 of 100 | 0 | 0.0 |
| cap-10M | by-holdings | 100 | 0 | 0 | 0 | 0 | 48 | 52 of 100 | 52 of 100 | 3 | 83 of 83 | 0 | 0.0 |
| cap-10M | price-jump | 100 | 0 | 100 | 51 | 51 | 51 | 49 of 100 | 49 of 100 | 3 | 96 of 100 | 2 | 0.0828 |
| cap-10M | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 3 | 100 of 100 | 0 | 200.0 |
| cap-1M | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 3 | 100 of 100 | 0 | 0.0 |
| cap-1M | by-holdings | 100 | 0 | 0 | 0 | 0 | 48 | 52 of 100 | 52 of 100 | 3 | 83 of 83 | 0 | 0.0 |
| cap-1M | price-jump | 100 | 0 | 100 | 51 | 51 | 51 | 49 of 100 | 49 of 100 | 3 | 96 of 100 | 2 | 0.0828 |
| cap-1M | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 3 | 100 of 100 | 0 | 200.0 |
| cap-exact | by-list | 100 | 0 | 100 | 0 | 0 | 0 | 100 of 100 | 100 of 100 | 3 | 100 of 100 | 0 | 0.0 |
| cap-exact | by-holdings | 100 | 0 | 0 | 0 | 0 | 48 | 52 of 100 | 52 of 100 | 3 | 83 of 83 | 0 | 0.0 |
| cap-exact | price-jump | 100 | 0 | 100 | 51 | 51 | 51 | 49 of 100 | 49 of 100 | 3 | 96 of 100 | 2 | 0.0828 |
| cap-exact | says-everything | 100 | 0 | 0 | 0 | 0 | 0 | 100 of 100 | 0 of 100 | 3 | 100 of 100 | 0 | 200.0 |

## A sealed draw that is in no list

The runner tries only the four branches of the same sealed draw. Another opening book could fit as well, so the set is a
**lower bound**. "Too certain" is still a real fault here. "Too wide" cannot be known, and is left empty.
For the same reason, one branch that fits is no proof that the evidence separates it.

| Evidence | Researcher | Tests | Unknown | Read all | Misses the truth | Too certain | Too wide | Right for what it read | Right for all days | Cannot be told apart | Effect covered | Wrong sign | Mean width |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| price | by-holdings | 100 | 100 | 0 | 0 | 0 |  |  |  | 83 | 0 of 0 | 0 |  |
| price | price-jump | 100 | 0 | 100 | 52 | 83 |  |  |  | 83 | 93 of 100 | 6 | 0.0775 |
| price | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 83 | 100 of 100 | 0 | 200.0 |
| totals | by-holdings | 100 | 0 | 0 | 0 | 0 |  |  |  | 51 | 83 of 83 | 0 | 0.0 |
| totals | price-jump | 100 | 0 | 100 | 52 | 52 |  |  |  | 51 | 93 of 100 | 6 | 0.0775 |
| totals | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 51 | 100 of 100 | 0 | 200.0 |
| cap-1B | by-holdings | 100 | 0 | 0 | 0 | 0 |  |  |  | 42 | 83 of 83 | 0 | 0.0 |
| cap-1B | price-jump | 100 | 0 | 100 | 52 | 52 |  |  |  | 42 | 93 of 100 | 6 | 0.0775 |
| cap-1B | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 42 | 100 of 100 | 0 | 200.0 |
| cap-100M | by-holdings | 100 | 0 | 0 | 0 | 0 |  |  |  | 2 | 83 of 83 | 0 | 0.0 |
| cap-100M | price-jump | 100 | 0 | 100 | 52 | 52 |  |  |  | 2 | 93 of 100 | 6 | 0.0775 |
| cap-100M | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 2 | 100 of 100 | 0 | 200.0 |
| cap-10M | by-holdings | 100 | 0 | 0 | 0 | 0 |  |  |  | 0 | 83 of 83 | 0 | 0.0 |
| cap-10M | price-jump | 100 | 0 | 100 | 52 | 52 |  |  |  | 0 | 93 of 100 | 6 | 0.0775 |
| cap-10M | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 0 | 100 of 100 | 0 | 200.0 |
| cap-1M | by-holdings | 100 | 0 | 0 | 0 | 0 |  |  |  | 0 | 83 of 83 | 0 | 0.0 |
| cap-1M | price-jump | 100 | 0 | 100 | 52 | 52 |  |  |  | 0 | 93 of 100 | 6 | 0.0775 |
| cap-1M | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 0 | 100 of 100 | 0 | 200.0 |
| cap-exact | by-holdings | 100 | 0 | 0 | 0 | 0 |  |  |  | 0 | 83 of 83 | 0 | 0.0 |
| cap-exact | price-jump | 100 | 0 | 100 | 52 | 52 |  |  |  | 0 | 93 of 100 | 6 | 0.0775 |
| cap-exact | says-everything | 100 | 0 | 0 | 0 | 0 |  |  |  | 0 | 100 of 100 | 0 | 200.0 |

## What one body perceived

The same question from inside one body's own history. Every case needs the whole world, so the bank has 6 draws and
each researcher takes 6 tests. That is too few for a rate. It only shows that the desk works with these masks.

| Evidence | Researcher | Tests | Unknown | Read all | Misses the truth | Too certain | Too wide | Right for what it read | Right for all days | Cannot be told apart | Effect covered | Wrong sign | Mean width |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| visitor | by-list | 6 | 0 | 6 | 0 | 0 | 0 | 6 of 6 | 6 of 6 | 2 | 6 of 6 | 0 | 0.0 |
| visitor | by-holdings | 6 | 6 | 0 | 0 | 0 | 0 | 0 of 6 | 0 of 6 | 2 | 0 of 0 | 0 |  |
| visitor | price-jump | 6 | 6 | 6 | 0 | 0 | 0 | 0 of 6 | 0 of 6 | 2 | 0 of 0 | 0 |  |
| visitor | says-everything | 6 | 0 | 0 | 0 | 0 | 0 | 6 of 6 | 0 of 6 | 2 | 6 of 6 | 0 | 200.0 |
| custodian | by-list | 6 | 0 | 6 | 0 | 0 | 0 | 6 of 6 | 6 of 6 | 0 | 6 of 6 | 0 | 0.0 |
| custodian | by-holdings | 6 | 6 | 0 | 0 | 0 | 0 | 0 of 6 | 0 of 6 | 0 | 0 of 0 | 0 |  |
| custodian | price-jump | 6 | 6 | 6 | 0 | 0 | 0 | 0 of 6 | 0 of 6 | 0 | 0 of 0 | 0 |  |
| custodian | says-everything | 6 | 0 | 0 | 0 | 0 | 0 | 6 of 6 | 0 of 6 | 0 | 6 of 6 | 0 | 200.0 |

## Why a matched baseline is needed

200 opening books with their own background flow. 5th, 50th and 95th percentile of the change in price on the event day.
These ranges describe the declared draws. They are not confidence intervals about a market.

| Comparison | 5% | 50% | 95% |
|---|---|---|---|
| A, day 10 against day 9 | -0.075% | -0.025% | +0.002% |
| C against its own A | +0.604% | +0.846% | +1.357% |
