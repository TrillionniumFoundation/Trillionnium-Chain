# Reconcile the public evidence projection with the fixed research corpus

The [original research check](../../ci/check_pq_research_integration.py)
and [historical object roster](../../../config/pon/pq-cross-branch-corpus-v1.json)
are unchanged. This observation classifies the 2,613 existing object pins on
one development commit. It grants no release, cryptographic, production
or source qualification. It does not evaluate additions outside that roster.

## Snapshot

The [observer](observe_projection.py) compares four committed trees using
full Git object IDs with replacement and lazy fetching disabled. It pins
the historical roster and the public [projection index](../../../docs/security/public-evidence-redaction-20261224-r004.json)
by file digest. Each of the 34 batch objects must have its committed ID.
No payload from the earlier evidence tree is opened. Held entries are
checked for object identity before content verification begins.

| Group at `b1dcc6be2ec4` | Pins | Criterion |
| --- | ---: | --- |
| Unchanged | 2,386 | Current Git blob matches its historical pin |
| Public projection | 208 | Original pin matches earlier tree and projected object persists in public, candidate and measured trees |
| Already different on public main | 2 | Public object already differs and candidate object remains current |
| Candidate | 10 | Public matches the pin and the candidate changed it |
| After candidate | 7 | Current object differs from both historical pin and candidate |

These categories follow comparison precedence. They do not attribute
authorship or establish that the 19 nonprojection changes are acceptable.
All 29 held identities are the same across the four trees, including
the six in the historical roster. The observations differ only in the
number of public file hashes checked.

* The [metadata run](metadata.json) compares path membership and Git IDs.
* The [content run](projected.json) additionally checks the projected
  SHA-256 value for all 5,000 paths using only public blobs. This count
  includes projected files outside the historical roster. Repeated public
  IDs are read once and checked against every matching path.

The 208 projected objects still differ from the historical pins. Public
digest equality cannot establish the content or semantics of removed
fields. Keep the original historical check separate. A future public
baseline requires review of the projected semantics and the outstanding
source changes, its own pinned inputs and an explicit scope decision.

## Reproduce

Use a Git version supporting --no-lazy-fetch. The prior tree needs only
commit and tree metadata. The public index, its batches, the candidate
roster and the target trees must already be available. The content mode
also requires the public blobs. Run from a clean checkout with these
objects, after the project preflight.

```sh
d=scripts/experiments/public_projection_v1
head=b1dcc6be2ec46a81b904c9716c06252582048d02
python3 -OB "$d/test_projection.py"
python3 -OB "$d/observe_projection.py" "$head" | cmp - "$d/metadata.json"
python3 -OB "$d/observe_projection.py" "$head" --verify-public | cmp - "$d/projected.json"
```

The [small synthetic tests](test_projection.py) cover held paths, omissions,
changed metadata, projected bytes, output scope and fixed snapshot counts.
