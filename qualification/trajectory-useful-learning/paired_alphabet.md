# Minimum fixed width for a lossless paired-count checkpoint

[Reference implementation](paired_alphabet.py) and [tests](test_paired_alphabet.py). The source transmits a sequence of synchronized paired outcomes. Both parties know how many pairs n were observed in each **increment**. Slot order, membership, checkpoint schedule and activity flags are external to the bound. There is no probabilistic assumption, only a specified input alphabet.

## Projected and full records

Let (a,b,c) count the differences −1,0,+1 in a new block. They sum to n. A peer interested in the [paired test](paired_control.py) needs these three counts. The reporting node can also store h original hits and s successful submissions. A negative difference requires an original miss and a positive difference an original hit. Equal outcomes account for h−c hits. Thus c ≤ h ≤ n−a. Treat every s between zero and n as admissible, as would be possible if the direction at each step could vary freely. Specific deterministic policies can have a smaller support.

For a peer the record gives a composition (a,c,b) of n. It corresponds to the two separator positions a and a+c+1 among n+2 positions, numbered from zero. This gives C(n+2,2) possible records. For a full record use the four parts (a,c,h−c,n−a−h). The third separator is a+h+2. There are (n+1)C(n+3,3) possibilities including s. All transformations are invertible.

For increasing positions x₁,…,xₖ the index is the sum of C(xⱼ,j). Indeed there are C(xₖ,k) subsets ending strictly below xₖ, followed by the ordered subsets on its preceding positions of size k−1. Induction gives contiguous indices from zero. Decoding finds each largest feasible separator by integer bisection. In a full record append s as the least significant digit in base n+1.

## Sharp bound

For a prescribed list of slots whose admissible records form a Cartesian product, let P be the product of their alphabet sizes. Consecutive mixed-radix digits yield every integer in [0,P) exactly once. Any injective fixed-byte allocation needs at least the smallest w with 256^w ≥ P. The code takes exactly that many bytes, including zero when P is one. Noncanonical padding and integers at or above P are rejected.

|n newly observed|projected bits|full bits|
|---:|---:|---:|
|70|12|23|
|8,122|25|50|
|16,384|28|54|
|28,864|29|57|
|53,440|31|61|

These are per-record fixed-bit minima before byte rounding. For multiple records round only once. The block size and recorded membership must be verified separately. This bound does not extend to a known policy's reachable subspace, lossy decisions, variable-length codes, or a party with extra information. A valid rank alone does not establish provenance, calibration, or delivery. No production behavior changes.

Run `python3 -B -m unittest test_paired_alphabet` here. The suite exhausts both alphabets through n=17, tests boundary ranks through n=65,535, and replays 128 mixed lists plus negative controls.
