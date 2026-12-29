# Finite curves for a moving prefix

These helpers apply to a single nondecreasing publication history and a consumer whose verified prefix never recedes in the observed interval. All observations use integer causal cuts on one clock. Additive measures may differ between runs. Within a trace each measure must assign the same nonnegative value to each corresponding publication and completion. Units cannot be mixed.

## Publication and backlog brackets

For a normal serial provider let $A(t)$ be the cumulative measure actually available by cut $t$. Every item has an observation interval $[a_i,b_i]$ containing its publication. The lower staircase $L$ credits item $i$ at $b_i$. The upper staircase $U$ credits it at $a_i$. Both include the initial known pending prefix. Let $D$ credit only complete verified observations at the receiver, measured relative to the same starting prefix. If every observed receiver item is from the provider then

$$
\max(0,L(t)-D(t))\le B(t)=A(t)-D(t)\le U(t)-D(t).
$$

For $(s,s+w]$, monotonicity bounds the arrival increment between $\max(0,L(s+w)-U(s))$ and $U(s+w)-L(s)$. Maximizing each bound over integer starts gives brackets on the **maximum** finite arrival increment. The minimum and maximum observed delivery increments are exact for the chosen completion signal. This signal can lag actual local installation.

A busy window has positive backlog on every cut in $[s,s+w)$. It must have positive upper backlog everywhere. Positive lower backlog everywhere is sufficient. Consequently the minimum delivery over possible busy windows bounds the actual busy minimum from below. The minimum over certainly busy windows bounds it from above. If only the possible set is nonempty, the existence of any actual busy window at this width remains unknown. If neither is nonempty, the record has no busy interval of that width. The program uses nulls where a numerical extremum is unavailable. It does not extrapolate through empty sets.

For each change cut $x$, increments can change when $s$ reaches $x$ or $x-w$. A new piece intersects the busy test starting at $x-w+1$. It ceases to intersect when $s$ reaches its exclusive end, another change cut. Testing the domain endpoints and all such cuts exactly covers the finite extrema. The implementation scans the finite pieces for clarity. Its cost is quadratic in the number of changes per window width and independent of the number of integer ticks between them.

## Conditional catch-up test

Suppose **independently established** bounds $\alpha(w)$ on arrivals and $\beta(w)$ on service delivered in every continuously busy interval apply to the same lineage, unit, accounting boundary and environment. If at a cut $s$ the backlog is at most $b$ and $\beta(w)\ge b+\alpha(w)$, some cut in $[s,s+w]$ has zero backlog. If an earlier zero does not occur, the whole interval is busy, so $B(s+w)\le b+\alpha(w)-\beta(w)\le0$. This is a sufficient first-catch-up condition. Remaining current at every later cut is a different property. Empirical finite minima alone cannot instantiate the premise for future intervals.

For an original release $p_i\in[a_i,b_i]$ and verified consumer completion $c_i$, the maximum observed per-item delay on a set $I$ lies in

$$
\max_{i\in I}(c_i-b_i)_+\ \le\ \max_{i\in I}(c_i-p_i)_+\ \le\ \max_{i\in I}(c_i-a_i)_+.
$$

On a single increasing lineage with complete eventual observations, requiring every cumulative score milestone $i$ by its release plus a common grace yields the same interval for the minimum grace to cover all selected milestones. Starting a new observer process does not change the original release cuts. Obligations omitted from $I$, missing completions and future retention require separate treatment. This maximum alone is not a network delay assumption.

## Checks

Run `python3 -B -m unittest -q test_rolling` here. Four positive tests compare candidate-cut extrema against all integer starts for 12,936 finite width scenarios, check every publication inside small supplied time brackets, distinguish possible from certain busy windows, and cover an exact completion boundary. The module does not authenticate the input, assign production parameters, or implement a consensus rule.
