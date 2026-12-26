# Actual retained panel to conditional mixture ledger, V2

This explicitly selected local research route connects the existing pinned
native retained-panel execution to the [V2 mixture ledger](CLUSTERED_NET_USEFULNESS_V2.md).
It preserves the original [V1 route](HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V1.md), its
terms encoding and ledger schema. It does not migrate a V1 database, restart a
V1 candidate's capital, issue Evaluation permission, authenticate a risk owner,
promote a model, or settle a payment.

The implementation is in
[dev_retained_panel_ledger.py](../../scripts/dev_retained_panel_ledger.py).
Both versions use the same `command`, `describe`, `counts_loss`, `measurement`,
native private grade and process receipt code. The candidate loss, retention
penalty, complete-cost assumptions, source guards, consumed intent behavior and
no-retry native route are unchanged. V2 replaces the statistical backend only
after binding a distinct profile and an explicit, separately allocated local
risk namespace.

## Where the observations come from

The actual path is `enroll-mixture`, followed by `run`: the latter calls the
pinned ELF's `panel-run ROOT finish`. The Rust retained-panel owner reserves the
panel, enters the original Node/M12 begin, performs the fixed process call,
persists completion, grades against its retained private labels, retires the
panel and releases counts. A caller cannot supply a result JSON through this
controller's CLI. Process refusal and unknown or incomplete execution cannot
complete the statistical cluster.

The Python controller derives exact future error fractions from those paired
counts. Failed nonvacuous retention sets the candidate loss to one. It combines
them with the previously declared parent/candidate complete-cost intervals,
checks the observed CPU lower bound against the candidate's declared upper
bound, and submits every enrolled member in one `complete_cluster` transaction.
The V2 ledger then advances all eight capital accounts using the conservative
cluster mean and the original frozen mixture rule.

The native panel's label owner is a local same-UID database, not an independent
authenticated user or sampler. `panel-prepare` accepts supplied label and
exposure files. The implementation validates the complete declared relationship
and prevents local regrading; it cannot establish that the supplied exposure
list contains all previous observations. A random panel owner ID does not prove
an independent task or user. Neither an input hash nor a signed model artifact
would supply that missing sampling claim.

## Explicit local risk namespace

`create-mixture-namespace` requires a caller-supplied canonical allocation
record with exactly these fields:

```json
{
  "schema": "trnm-local-declared-risk-allocation-v1",
  "declared_owner_scope_sha256": "<64 lowercase hex digits>",
  "allocation_id_sha256": "<64 lowercase hex digits>",
  "alpha": ["1", "28"]
}
```

The alpha encoding is a reduced signed hexadecimal rational pair; the example
is 1/40. The command has no default allocation. It accepts only a positive share
at most 1/20. The two digests bind a declaration; this code does not authenticate
them, obtain a new grant, or prove that the same allocation was not declared to
another host. If V1 already consumed an owner's full risk allowance, creating
this directory cannot manufacture another share. V1 and V2 shares must fit the
external owner's total allocation; that owner's independent durable enforcement
remains outside this component.

Creation exclusively makes a private directory, a canonical
`RISK_NAMESPACE.json`, one `MixtureEvidenceLedger` at `ledger.sqlite3`, and a
fsynced `READY.json` binding the contract. The contract pins the absolute original
directory and ledger path. An existing directory cannot be initialized again.
An interrupted creation remains incomplete and has no repair/reset path.
Opening the namespace checks the original paths, exact contract, ready marker,
regular single-link ledger, V2 schema and total alpha. A copied directory cannot
claim the original root through this API.

All candidate attempts in that namespace share the same original V2 SQLite
counter: the j-th candidate uses `alpha_namespace / (j * (j + 1))`. Reopening or
repeating an identical reservation does not allocate another share. Declaring a
new parent or candidate does not reset the counter. Every enrolled manifest
binds the entire namespace descriptor; a changed allocation, different ledger
or changed root is rejected. A V1 route rejects a V2 namespace and database;
the V2 route rejects a V1 database. Whole-host rollback, arbitrary direct
SQLite writes by the trusted UID and independent duplicate namespace creation
are not prevented by these local checks.

The descriptor explicitly records `allocation_authenticity_verified=false`
and `global_risk_owner_verified=false`. The existing sampling, cost, adoption,
Evaluation and settlement flags remain false even after a statistical crossing.

## Freeze and run sequence

1. Independently allocate the V2 risk share and retain its declaration. Create
   the new namespace once; do not repurpose a V1 database.
2. Prepare the original native target and retained panel. Before an outcome is
   disclosed, enrollment pins parent/candidate artifacts, runtime images,
   complete member roster, sampling-rule digest, cost rule and cost envelopes.
3. Write and fsync the complete manifest; reserve its V2 candidate and commit
   every member atomically in the original V2 ledger. Only then create the
   enrollment marker. No partial favorable roster can complete the cluster.
4. `run` reopens that exact namespace, consumes the same durable whole-run and
   per-member intents, rechecks source identities and calls the original native
   route. Failure leaves the risk and member allocations consumed.
5. Only the complete ordered roster reaches `complete_cluster`. Cold reopen
   reconciles an already complete row and does not call the worker again.

Example command structure, after the allocation, native inputs and pinned ELF
have been independently prepared:

```sh
python3 scripts/dev_retained_panel_ledger.py create-mixture-namespace \
  --namespace /absolute/new-v2-namespace --allocation /absolute/allocation.json
python3 scripts/dev_retained_panel_ledger.py enroll-mixture \
  --namespace /absolute/new-v2-namespace --run /absolute/new-run \
  --binary /absolute/pinned-native-elf --binary-sha256 ORIGINAL_ELF_SHA256 \
  --spec /absolute/frozen-cluster-spec.json
python3 scripts/dev_retained_panel_ledger.py run --run /absolute/new-run
```

The old `enroll --ledger ...` command still selects only V1. Both routes retain
their original source-byte guards: a historical manifest must be interpreted
with the exact program bytes it froze. Preserving a database format does not
silently authorize new source bytes for an old manifest.

## Qualification and remaining boundary

[test_dev_retained_panel_mixture.py](../../scripts/test_dev_retained_panel_mixture.py)
checks the retained cross-run counter, explicit allocation, incomplete creation,
no reinitialization, changed/copy paths, changed alpha, changed allocation and
bidirectional V1/V2 schema rejection. These local tests make no native call and
are not an actual utility study.

[qualify_retained_panel_ledger.py](../../scripts/qualify_retained_panel_ledger.py)
adds an explicit `--profile v2` choice to the original 14-case actual-native
campaign. It uses the real pinned ELF, synthetic declared labels and separately
created synthetic 1/40 allocations. It retains the original positive/mixed,
retention, missing/contradicted cost, real process refusal, concurrent controller,
cross-trial reuse, changed source and five real process-exit cases. The default
remains V1. A protocol or passing unit test is not evidence that this native
campaign has run; actual receipts must be retained separately.

```sh
python3 -m unittest discover -s scripts -p 'test_dev_clustered_usefulness*.py' -v
python3 -m unittest discover -s scripts -p 'test_dev_retained_panel*.py' -v
python3 scripts/qualify_retained_panel_ledger.py --repo /absolute/repository \
  --binary /absolute/pinned-native-elf --output /absolute/new-native-v2-evidence \
  --profile v2 --workers 1
```

The original Node/M12 calls reserve and begin the funded task. The example
asserts that M12 remains unsettled after the panel result. There is no conversion
from the mixture observation into a native acceptance, release or payment grant.
Connecting independent source permission, sampling provenance, complete physical
cost and a globally non-rewinding allocation owner requires their actual owners;
it cannot be achieved by adding positive flags to this report.


## Independent retained-source review

The exact original source and control variants at
`e88f40b549bc7ed5c27157279fb11ee54b516926` retain complete pre-read
specification validation, bounded canonical external rational decoding,
nonblocking regular-file admission and an initially admitted-size hash
budget. All 24 original retained-panel input, growth, mixture and rational
controls passed on their exact original dependencies (actual raw output
SHA-256 `43e1da7d1d8666d3b51f8c86695693943fc73a3cce20c685fc9e0cf53c8d0d03`)
and on the maintained historical formal dependency in the current tree
(actual raw output SHA-256
`d60e49f856753e76f3f459318c52c399a30b68377fdae0738a86ddf19cf6e684`).
An independent regression contrast ran the eight original rational controls
against the preceding `bd00f67841eef99ac82ff89f19cf2f259fab9b5f` source;
it failed (actual raw output SHA-256
`58bc09e35174de7f11322e7d76fc502f535f1c93d699678ae07805f5268c21e6`),
rather than silently admitting that version.

No original historical native panel evidence, SQLite state, logs or fixture
data are installed by this source restoration. The original actual native
campaign requires the original 14-input artifact contract, not the current
five-input independently authored fixture. It remains subject to that exact
source/fixture boundary. Passing the local tests does not requalify the
historical native campaign, grant live evaluation or establish payment.
