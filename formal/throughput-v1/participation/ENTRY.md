# Continuous entry against inherited score deadlines

This is an analysis helper for ordinary participant handover. It supplies no native membership, production setting, safety bound, or permission to mine. The reference obligation is `dynamic-participation`, in particular the unresolved input `bootstrap_currentness_and_entry_debt_bound` in the joint qualification roster.

## Scope and cuts

Consider one uninterrupted observer generation through a finite cut $T$. Model times are nonnegative integer causal cuts. All observations at a deadline are available before resolving it. A task with the same entry cut in this representation binds after entry. If two physical events have the opposite order, give them distinct ordered cuts. Header times do not establish the ordering.

The first fully verified post-return view occurs at $r$. The supplied retained score $S(t)$ is nondecreasing for $r \le t \le T$. This requires a complete, retained, valid, eligible view and preservation of its score. Any separate prior receipt, clock, availability or retention obligation must be checked independently. An outage ends the span. A new span needs fresh evidence and still inherits the original obligations.

Supply nondecreasing cumulative floors $F_i$ and original deadlines $d_i$. An entrant must meet every matured floor at entry, and each still pending floor at its original deadline while participating. An entry proposal $e$ concerns the entire suffix from $e$ through $T$. A snapshot passing just the current floor does not establish the suffix. No competitor, probability, or production-rate model is used. The program can take heights or integer scores only where the caller has separately established the relevant semantics. A participant's local active-generation counter cannot substitute for either.

## Earliest continuous entry

Write $C_i$ for the first verified cut in this span with $S(C_i) \ge F_i$. For unseen thresholds use $+\infty$. Index only floors with $d_i \le T$ in the following maximum. For $r \le e \le T$, the exact criterion is

$$
C_i \le \max(e,d_i) \quad \text{for every due } i.
$$

Indeed, the first cut requiring floor $i$ on the proposed suffix is $\max(e,d_i)$. Monotone retention makes the check there sufficient at every later cut. Necessity follows by testing that very cut. Floors reached on time impose no extra wait. Therefore

$$
e_* = \max\left(\{r\}\cup\{C_i : d_i\le T,\ C_i>d_i\}\right).
$$

An infinite result means there is no qualifying suffix for the stated finite contract. Every earlier candidate fails at least one threshold. A later entry does not erase a previous delivery miss or prior task, or grant a new delivery interval. Future deadlines stay censored. One must not turn their absence into an observed pass. This earliest cut is specific to the declared score criterion. Other qualification conditions can delay entry further or prevent it.

With a common nonnegative integer grace $x$ from supplied release cuts $a_i$, let $d_i=a_i+x$. For finite observations replace missing $C_i$ by $T+1$ when computing the inverse. For a proposed entry $e$, the exact minimum grace **for this finite suffix only** is

$$
x_{\min}(e)=\max\left(\{0\}\cup\{C_i-a_i : C_i>e\}\right).
$$

For each threshold still unmet at $e$, it must be reached by its deadline, or that deadline must lie beyond $T$. The replacement by $T+1$ expresses the latter case exactly on integer cuts. If grace only moves an outstanding obligation past $T$, the result is censoring. The original obligation remains. The reported classification is constant between consecutive critical values $0$, $C_i-a_i\ge0$ for observed thresholds, and $T+1-a_i$. The code returns every such critical value. No grace is estimated or recommended. A larger grace may also change the proposed pacer process in a larger model. This calculation holds the supplied barriers fixed and cannot perform that substitution.

Binary searches over ordered views cost $O(m\log n)$ for $m$ barriers and $n$ views after checking input order. The forward and inverse formulas agree for every candidate cut in the small enumeration.

## A bracket on the pre-entry part of excluded weight

Suppose a separate timing argument places actual entry in $[e^-,e^+]$. For example, ordered lower and upper bounds on the observed threshold completion times give ordered lower and upper entry cuts by the monotonicity of the maximum above. If service order or deadlines are unknown, do not infer this bracket from a single run.

For distinct post-startup ready outputs in this **one** generation, let $b_j$ be their original task binding cuts and $w_j>0$ their eligible complete weights. Restrict to a disjoint list of complete, once-counted outcomes. Then the binding-before-entry part of the excluded weight satisfies

$$
\sum_{b_j<e^-} w_j \le E_{\mathrm{early}}(e) = \sum_{b_j<e} w_j \le \sum_{b_j<e^+} w_j.
$$

The extremes are exact when both endpoints are possible, by inclusion of the corresponding index sets. A task bound too early stays charged even if it completes after entry. The title of this term refers solely to eligibility at task binding. Separate old-generation, departure, startup, cancelled, unavailable or otherwise excluded outputs require disjoint accounting. The upper endpoint bounds only this subset. It supplies no upper bound on total $E$. A missing score $[F_i-S(t)]_+$ is a view deficit, and says nothing by itself about excluded ready output.

## Reproduction

Run `python3 -B -m unittest -q test_entry` in this directory. The independent oracle inspects all cuts of every candidate suffix for 26,250 small scenarios, including ties, retained floors, unseen thresholds, late observations and changing grace. Tests also check the inverse threshold, constant classifications away from critical cuts and 45 brackets of task-binding weights. These finite checks complement the argument. They do not establish actual event completeness, causal truth, global score floors, authentic maximum views, or native dynamic participation.
