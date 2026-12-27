# Distinct first-positive coverage across repeated fixtures

[Study plan](PUBLIC_ALLOWANCE_PLAN.md) · [Pinned upstream positions](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4b4924dd63fc90cfe5381c99136fb17570426023/tests/experiments/v10b_confirmation_clocks/records/positions.tsv) · [Reconstruction](public_allowance.py) · [Witnesses and bounds](public_allowance.json) · [Tests](test_public_allowance.py)

The 30 definite observations by six seconds cover **five distinct fixture positions**. Including the 15 indeterminate observations can raise that count to at most six. There are 50 positions in every trial. Repeated observations at one position never earn a second unit in this calculation. Under the upstream [identity and clock conventions](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4b4924dd63fc90cfe5381c99136fb17570426023/tests/experiments/v10b_confirmation_clocks/README.md), the start here is the inclusion packet ready mark. All 1,250 creation-based observations were late at six seconds. Do not substitute repeat query delay, block completion or a client submission time.

## What selection can change

For each k, choose k entire recorded services without replacement. The entries show worst, uniform mean rounded to two decimals and best distinct positions. The first pair uses definite reads only. The second pair credits every indeterminate read. Intervals for each clock need not be jointly realizable at every extreme.

|k|Definite 6 s|Definite 8 s|Possible 6 s|Possible 8 s|
|---:|---:|---:|---:|---:|
|1|0 / 1.20 / 5|9 / 19.76 / 29|0 / 1.80 / 6|9 / 20.96 / 29|
|2|0 / 2.11 / 5|11 / 24.65 / 32|0 / 3.02 / 6|11 / 25.99 / 33|
|3|0 / 2.79 / 5|13 / 26.72 / 33|0 / 3.86 / 6|15 / 28.07 / 34|
|4|0 / 3.31 / 5|14 / 27.96 / 33|0 / 4.44 / 6|17 / 29.25 / 34|
|5|0 / 3.70 / 5|21 / 28.84 / 33|0 / 4.85 / 6|22 / 30.04 / 34|

Choosing different winners at each deadline can exaggerate joint performance. The best definite counts for two services are five and 32. No pair attains both. The undominated count pairs are (3,32), (4,31) and (5,30). Exactly one triple attains (5,33), namely timed trial 1, pinned trial 1 and change trial 0. Another triple, timed trial 7, pinned trial 1 and change trial 0, attains the two possible maxima (6,34). All 25 trials together cannot exceed these respective ceilings. At six seconds no position had definite support from ten trials. At eight seconds one had definite support from every trial.

## Value of a repeat in this finite panel

Let n be the number of trials and m the number covering a particular position. For a uniformly random size k subset the probability of covering that position equals

`1 − C(n−m,k)/C(n,k)`.

This counts subsets missing the position. Summing over positions gives the mean independently of any statistical dependence among positions. Exact rational values agree with enumeration on 68,405 subsets for each classification of the full panel. The same computation runs separately for each study type.

Compare the selected subset with a uniform first member of that same subset. Subtract m/n for the initial coverage probability, then divide by k−1 for the mean gain per additional trial. With unknown statuses, evaluate every integer m between definite and possible counts for each position. Minima and maxima give conservative bounds after summation. Using only the two endpoints can miss the maximum since more support also makes the first service more likely to cover a position. For n=4 and k=2 the gain vanishes at m=0 and m=4 but reaches 1/3 at m=2.

With each distinct timely position worth one unit, a second uniform trial adds between 68/75 and 367/300 units at six seconds, and between 117/25 and 131/25 units at eight seconds. These threshold values apply to selection among fixed observations. They do not estimate the price, independence, resource contention or latency of running two live services. A new run, additional useful work, deployment eligibility and payment all require separate evidence. No protocol or participation setting is changed.

## Reproduction

Use a tree store containing the pinned public revision and an object store with the referenced positions file. They can be the same complete Git checkout. The script reads the pinned object without fetching. The upstream row classification is an input. This check verifies the panel shape, nested clocks and aggregate counts, without replaying the original producers.

~~~sh
python -B public_allowance.py "$TREE" "$OBJECTS" | cmp - public_allowance.json
python -B -m unittest test_public_allowance
~~~
