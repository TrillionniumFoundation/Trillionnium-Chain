# Retained-panel external rational admission audit

Source base: `97fac0fd3fc37bc971be6341bfebd8cd4b070847`, continuing the current
`fix/chain-usefulness-mixture-current-20261209-0910` candidate. This is a local
input-admission repair. It does not change a native signed domain, persisted
ledger schema, mixture strategy, source permission, adoption or payment path.

## Reproduced defect

The panel controller used the internal `unpair` decoder for external costs and
terms. That decoder deliberately supports very large exact persisted capital,
but it reads only array elements zero and one. External cost admission therefore
silently ignored extra fields and accepted noncanonical signed hexadecimal
spellings. Bounding the reduced `Fraction` also allowed arbitrarily large
cancelling components through the numeric bound. The file reader still had its
2 MiB total input limit; this finding is not a claim of an unbounded file read.

[BEFORE.json](BEFORE.json) retains original-head observations:

| Supplied upper-bound representation | Original result |
| --- | --- |
| `["1", "1", "ignored"]` | Accepted as 1 |
| `["0x1", "+1"]` | Accepted as 1 |
| `["2", "4"]` | Accepted as 1/2 |
| Two equal 16,384-character hexadecimal integers | Accepted as 1 |

The last observation demonstrates bypass of component-size admission, not a
measured denial of service. No native process or model was run to reproduce it.

## Repair and compatibility

The controller now admits an external rational as exactly two JSON strings,
with lowercase hexadecimal, a possible minus sign on the numerator only, a
positive denominator, individually bounded integers, and a reduced canonical
representation. Length is checked before integer parsing. Booleans, JSON
numbers, prefixes, leading zeroes, signed denominators, negative zero, extra
fields and reducible aliases refuse explicitly.

All cost envelopes and scalar rational terms are parsed before a run directory
is created or any native metadata command is dispatched. A malformed cost in a
later member cannot cause earlier members to dispatch first. Namespace alpha
uses the same bounded decoder and retains its original positive-share policy.

The internal `unpair` decoder remains unchanged; long accumulated exact capital
continues to round-trip. Valid canonical Terms bytes, trial digests, V1/V2
database formats and arithmetic are unchanged, so no stored-schema migration
or new signature domain is introduced. Historical manifests still require
their exact original controller bytes through the existing source pins.

## Initial executed checks

[VALIDATION.json](VALIDATION.json) records exact commands, return codes, elapsed
times and source/log hashes. Its adjacent stdout/stderr files are the originals.

- Project preflight passed with all 26 package manifests and path dependencies.
- All 27 original clustered-ledger tests passed.
- All 22 retained-panel tests passed: 16 original tests and six new methods.
- Ten malformed-spec cases across V1 and V2 made zero command calls, created no
  run directory and left the original ledger bytes identical.
- Oversized cancelling inputs were rejected before the integer parser was
  invoked. Invalid risk allocation created no namespace.
- Large internal exact capital remained unchanged.
- All 43 existing Git source-integrity controls passed, including changed-byte,
  source-fence, staged-change and prospective-merge rejection cases.
- `git diff --check` passed.

There are 49 distinct relevant test methods. The six focused methods were also
run separately; they are not counted twice. The hashing fixture has an ELF
header but no executable bit and is never executed. There is no new Rust build,
model training, independent usefulness experiment, or consensus qualification
in these checks. No Rust source or Cargo manifest/lockfile was changed.

## Follow-up: admit the complete specification before source reads

Independent review identified a related structural case: a later member with
valid cost fields but no `root` could reach a `KeyError` after an earlier native
metadata command. The follow-up adds `checked_spec` at the first enrollment
boundary. It requires exact top-level and member field sets, absolute string
paths without NUL bytes, complete numeric term domains, exact cluster-count
integer types and all cost envelopes before opening a risk namespace, hashing
the ELF, creating a run, or dispatching a command. File existence, custody and
native freshness still undergo their original later checks.

Two additional test methods cover malformed objects/rows/paths and numeric
domains before any source or namespace read. [FOLLOWUP_VALIDATION.json](FOLLOWUP_VALIDATION.json)
retains 24 panel, 27 ledger and 43 source-integrity tests: 94 distinct methods,
all passed. The initial 92-test evidence above remains unchanged. These checks
still perform no native model execution or Rust build.

## Chain audit findings relevant to decentralized learning

The live connector inventory contained 175 branches. Main remains at
`59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`; the audited candidate is 144 commits
ahead. [INVENTORY.json](INVENTORY.json) records complete path counts: main has
41,834 tracked paths, including 1,621 Rust paths under `trillionnium`; the
candidate has 45,294 paths and 1,682 such Rust paths. Full path inventory is
distinct from semantic review of every file or branch history.

The candidate's conditional V2 mixture ledger supplies real local statistical
and persistence machinery: conservative cost intervals, precommitted complete
clusters, local member deduplication, a consumed trial-risk counter, exact
weighted capital, crash-safe transactions and a single read snapshot. Its
mathematical error bound requires the declared conditional-mean null and valid
cost intervals. Distinct owner strings do not establish independent users,
fresh data or honest costs; duplicate namespaces do not share a global budget.

The retained V2 qualification receipt records 14 actual native protocol cases
with synthetic labels and zero model calls. It therefore supports native
integration behavior, not independently measured learning gains. The
authoritative `config/consensus-mainline.json` retains false runtime, work
qualification, public-testnet and release flags. All 13 obligations in
`config/pon/joint-consensus-qualification-v1.json` remain open.

The appropriate end-to-end join must obtain task admission, evaluation custody,
complete cost observations and durable risk allocation from their actual
owners, then bind a uniquely adopted model transition to an originally funded
reward claim. Evaluation base fees, positive improvement bonuses and consensus
credit remain separate obligations in the existing service-work contracts.
This parsing repair supplies none of those independent owner facts.

## Source references

- [Panel controller](../../../../scripts/dev_retained_panel_ledger.py)
- [New admission regressions](../../../../scripts/test_dev_retained_panel_rationals.py)
- [Conditional ledger](../../../../scripts/dev_clustered_usefulness.py)
- [V2 mixture contract](../../CLUSTERED_NET_USEFULNESS_V2.md)
- [V2 panel join](../../HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V2.md)
- [Earlier native qualification receipt](../hepta-retained-panel-v2-20261209/QUALIFICATION_RESULT.json)
- [Authoritative consensus state](../../../../config/consensus-mainline.json)
- [Joint obligations](../../../../config/pon/joint-consensus-qualification-v1.json)
- [Service, bonus and consensus-credit separation](../../specs/pon/SERVICE_WORK_SETTLEMENT_V1.md)
