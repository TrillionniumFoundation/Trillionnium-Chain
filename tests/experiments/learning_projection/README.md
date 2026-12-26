# Learning completion replay on public redacted evidence

The original completion test on public source
`660e56ddb933c9a30740599d86ea932d07dc6f5e` refuses the retained stdout at
class setup. It runs zero of its thirteen tests. This observer verifies
that the original refusal remains and exercises the unchanged test code
against a new temporary capture of the published bytes.

From the root of a full public checkout, use Python 3.11+ and Git LF
line endings. A successful diagnostic yields a held JSON record.

```sh
d=tests/experiments/learning_projection
python3 -B "$d"/test_readback.py
python3 -B "$d"/replay.py
```

The [public projection record](../../../docs/security/public-evidence-redaction-20261224-r004-batch-002.json)
declares 154 redactions in the log. The [original manifest](../../../evidence/cell-learning-completion-20261108/native-readbacks/fixture-manifest.json)
refers to the earlier log digest. All ten phase-specific offsets move earlier
by exactly 8,435 bytes. A raw substring search is ambiguous because pending
and acknowledged phases can share checkpoint bytes. The original collector
locates each export by kind and phase. All 30 emitted data files match the
retained files byte-for-byte. The observer accepts only the specified log
digest change and the ten offset changes in the temporary manifest.

The [observation](observation.json) lists all 13 cases completed on that
projection. These cover engineering fixtures, including acknowledged and
pending use. No new learning, independent evaluation, original stdout
authentication, model deployment, settlement, release authority or production
qualification follows. The original test still refuses. No file under
evidence or scripts is modified. No pre-redaction data are retrieved.
