# Retain complete inputs and controls in the existing CI lanes

The original observations below are at Chain
`ffc45b158ddca823c812ee214f751cdd09fecd0f` (#1052). The narrow workflow
changes preserve their original tests, time limits, platforms and failure rules.

## Observed failures

The [paired-contracts job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46569302738/job/142376129502)
executed 131 engineering methods and ended with one error. The newly retained
legacy COST-v4 archive test requires the tracked
`evidence/funded-owned-evaluation-20261130-d965/ci-f311e000/GITHUB_RUN_46548517991.zip`,
but the workflow's sparse checkout omitted that directory. The original ZIP
is already in the reviewed source; this change adds its directory to checkout
and to the workflow's input triggers. It does not synthesize or replace it.

The [aggregate-owner-controls head job](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46569302584/job/142376129777)
refused before running the operator-measurement step because the workflow
expected 21 `test_dev_owned_evaluation` methods while the module now contains
27. The follow-up preserves the exact-count gate and changes its expected
value to 27. The collector's separate exact count of 18 is unchanged.

`BASE_PAIRED_JOB.json` and `BASE_OWNER_JOB.json` contain the original decoded
GitHub job streams in their `text` fields, including all failure output and
original whitespace. Each container records the byte length and SHA256 of
that exact UTF-8 stream. The first whitespace check rejected trailing spaces
in raw log lines; the containers preserve those bytes without weakening the
repository whitespace rule. Container hashes are in `OBSERVATIONS.json`.

## Actual local controls

The tests ran against the paired-denominator functional tree
`9b2197c1d79aace007ffc410c16844e935f6b215`. Its evaluator adds four refusal
methods to #1052's original 131, so the complete engineering suite contains
135 methods. The additional archive directory is present and its ZIP retains
SHA256 `b79a22cab23b7a764c6b95f65c8c42ecf8e6d05df190fab13373e014f7a633eb`.

- All 27 owned-evaluation methods executed and passed.
- All 18 collector methods executed and passed.
- All 135 engineering methods executed and passed, including the retained
  COST-v4 archive test and the four new duplicated-evaluation refusals.
- No methods were skipped or treated as expected failures.

`OWNED_CONTROLS.txt` and `PAIRED_CONTROLS.txt` retain the full actual output.
The interpreter was CPython 3.12.14. The existing hosted owner lane still pins
CPython 3.12.3; these local results do not claim that hosted lane has executed
the new workflow. Fresh exact-head and prospective-merge CI remain required.

No training, new funded native evaluation or production activation occurred
in these controls. The independent macOS `killpg` PermissionError in
[job 142376129752](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46569302584/job/142376129752)
is retained as a separate unresolved observation; this follow-up does not
change that process-owner implementation or classify it as a passing result.
