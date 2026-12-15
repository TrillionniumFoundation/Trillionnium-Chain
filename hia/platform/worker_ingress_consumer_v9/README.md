# Measured persisted Ack values in the ordinary Worker

This additive candidate connects the ordinary `persisted_ack_hashes_for_task`
entry to the complete typed Ack owner and genuine HIA measurement/selection.
It preserves the eight v8 native owners and adds two pure HIA objects in one
separately bound `persisted` role. The v8 source files, historical private source
manifest, existing components graph and earlier qualification receipts remain
inputs to the new profile. They are not overwritten with new expected values.

The selected Worker borrows one live immutable `RecordsView`. HIA first validates
the complete successful view and measures the maximum matching commit/reveal
byte length `M`. Rust allocates the returned `2440 + 4*M` workspace. HIA then
walks matching records in reverse order, resolves independent slots and applies
the complete persisted hash normalizer. Rust checks the returned descriptor
extents and UTF-8, copies owned strings and releases the record owner. Unrelated
fields and another task's hash length do not determine workspace capacity.

## Native and source boundaries

The two additional C ABI exports are:

- `trnm_worker_persisted_ack_measure_hia_v2`
- `trnm_worker_persisted_ack_select_hia_v2`

Both take three pointer/length pairs and return the existing packed ABI/business
status. Selection already contains normalization. The independently tested
`persisted_ack_normalize_v2.hepta` remains a component qualification entry and
does not add an unused object to the Worker package.

`records_extension.rs` adds only an immutable wire borrow tied to the original
owner lifetime. The transform appends it inside a new generated copy named
`ack_records_values_v9.rs`; the frozen v8 records source is preserved. There is
no public constructor accepting an arbitrary owner pointer. Measurement and
selection use the same borrowed bytes without an intervening file read.

The original resolver and normalizer remain available to unselected builds and
the original test oracle. The selected runtime entry calls the new adapter.
The exact original v8 oracle still performs its own original journal read in a
separate lexical scope. Compile-time guards reject a v8-only native profile or
persisted selection without the complete typed owner.

The source transform has 23 effective files and a complete inverse recovering
the seven original Worker files. A candidate adds 20 package files, giving 43
changed paths: seven modifications and 36 additions. The native composition has
49 objects and 116 distinct globals. The new profile has its own source-bound
manifest, generated build binding, archive identities, section scripts and
actual Git child commit; a v8 package cannot satisfy this contract.

## Required execution

From the actual producer checkout, source/outcome controls run with:

```sh
python3 -B -m unittest hia.tests.test_worker_ingress_consumer_v9
```

The complete source-pair gate runs with fresh evidence and Cargo target
directories outside the producer:

```sh
python3 -B -m hia.platform.worker_ingress_consumer_v9.qualify \
  --output /absolute/new-v9-evidence \
  --target-dir /absolute/new-v9-target
```

The real pinned Hepta checkout, native compiler, Rust compiler and original
locked Cargo registry must satisfy the retained admissions. The gate builds a
fresh package and real reference/candidate checkouts. It requires all 390
original Worker tests and the candidate's 458 tests, plus both unchanged
five-test integration suites on both sides. The 68 candidate additions contain
all 61 v8 regressions and seven new ordinary persisted-value regressions.
Unfiltered test rosters, fresh executed binaries, rustfmt, strict Clippy,
unchanged registry sources, original deadlines and final native image inspection
remain required. Equal failures or partial suites do not count as acceptance.

## Evidence and remaining scope

The component's original Rust differential and the separate pinned Rust/HIA
boundary observation establish genuine native behavior for their recorded
ordinary inputs. The boundary observation used actual HIA code with an explicit
typed owner fixture; it did not exercise the filesystem owner factory or replace
this complete Worker gate. Source checks, compilation or packaging alone do not
establish `full_worker_accepted`.

The original 64 MiB journal and 100000-record domain is retained. Values have no
new fixed string-length truncation. Original panic/unwind/allocator equivalence,
production service budget, full Worker Rust retirement and whole-chain native
completion remain outside this component's accepted claims. The new primitive
explicitly refuses unqualified original error behavior. Historical dynamic
loader mutation experiments are not called by this gate.
