# Comparing two public, exposed research operations

Run from the repository root with Python 3.10+ and the public evidence
from [the original pair of operations](../../../evidence/hepta-real-native-adoption-20261108/README.md).
This read-only observer pins eight public files to their SHA-256 values on
`660e56ddb933c9a30740599d86ea932d07dc6f5e`. It compares the stored score
vectors, adapter identifiers, selected files and subsequent observations.
It runs no training or inference and grants no update or execution authority.

```sh
python3 -B tests/experiments/model_comparator/observe.py
python3 -B tests/experiments/model_comparator/test_observation.py
```

| Comparison | Correct before | Correct after | Wins | Losses | Ties |
| --- | ---: | ---: | ---: | ---: | ---: |
| Adopted candidate versus its specified parent | 1 | 2 | 1 | 0 | 3 |
| Adopted candidate versus the parent retained in the other operation | 3 | 2 | 1 | 2 | 1 |

The two operations used the same four distinct public inputs. The candidate
rejected by the first operation is byte-identical to the second operation's
specified parent. Its four output and logit digests and action scores agree.
The two selected adapters differ. The research adoption matches the stated
strict per-operation rule. Its constant answer ties the best constant baseline.
On the shared subsequent task the retained model was correct and the adopted
one was incorrect. Cold recovery supplied recorded outputs with no new forwards.

These comparisons are descriptive. The operations are separate, the questions
were exposed and the original plan digests differ from the current public
redacted files. The original records remain untouched. No sequential promotion,
independent evaluation, generalized gain, or production adoption follows.
A future prospective evaluation should pin the actual active model, a fixed
strong comparator and cost-matched controls before revealing fresh tasks.
