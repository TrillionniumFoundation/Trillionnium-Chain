# Current Cargo graph V62: ordinary Executor and Node source integration

V62 binds the ordinary Executor scheduling feature and custom build target to
the complete current workspace and fuzz metadata. Its historical source is the
real committed Worker integration at
`56eb81595334cead1980e5efc7a1370cd2175728`, tree
`1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6`.
The V61 reader, authority, normalized graphs and original dispatcher are retained.

## Source and metadata contract

The workspace remains at 30 members. Default resolution has 187 packages
(157 registry packages); all-feature resolution has 192 packages
(162 registry packages). The Executor adds the empty
`hia-schedule-native` feature and one `custom-build` target. Default resolution
does not enable the feature; workspace all-feature resolution does.
The local target count changes from 479 to 480. Both fuzz graphs retain
155 packages, 142 registry packages and 416 local targets.

All eight graph payloads come from actual Rust 1.95.0
`cargo metadata --locked --offline` commands. The reader verifies every
package, resolve node, edge, feature, target and source identity. The declared
transition adds no dependencies, changes no locked registry version, removes
no target and leaves the fuzz graphs unchanged.

The source maps bind 34 manifest/lock documents, 482 historical versus 483
current target source paths, 24 README paths and 89 explicitly listed
supplemental inputs. The latter comprise 25 additions, 11 changes and 53
unchanged inputs. They include the Executor ordinary adapter and publication
tools, the Node admission-owner repair, accurate failed-test summary parsing,
the CI build storage profile, the actually republished durable-pool manifest,
the migration registry and the V48.3 execution scope. The Bench reader remains
unchanged in this source transition.

The original V48 reader is checked in the genuine V61 historical checkout;
the V48.3 reader is independently bound as a current input. Current bytes cannot
replace the historical V48 evidence. The old V48 JSON remains unchanged.

Git records the executable bit, rather than every POSIX permission bit.
V62 accepts the observed safe modes 0600/0644 for a committed nonexecutable
blob and 0700/0755 for a committed executable blob. It rejects group/world
write permissions, special execution bits and an execution-bit mismatch.
Source files retain their actual modes; verification does not chmod them.

## Reproduction

Use independent current and historical Git checkouts, a populated Cargo home,
and the actual Rust 1.95.0 toolchain bin directory in PATH. The historical
checkout must remain pristine at the exact commit and tree above.

```sh
bash scripts/project-preflight.sh --dev
python3 -B scripts/ci/test_hia_exact_ci_graph_v62.py \
  --historical-root "$HISTORICAL_ROOT" --cargo-home "$CARGO_HOME" \
  --head "$(git rev-parse HEAD)" --metadata-output "$EVIDENCE/controls"
python3 -B scripts/ci/hia_exact_ci_graph_v62.py --mode local \
  --historical-root "$HISTORICAL_ROOT" --cargo-home "$CARGO_HOME" \
  --head "$(git rev-parse HEAD)" --output "$EVIDENCE/observation.json"
```

The 18 control methods execute eight real metadata commands before testing
refusals. They cover target geometry, default activation, dependencies,
source bytes, source modes, retained authorities, registry archives and
the exact current/historical split. The optional local `--candidate` mode
records uncommitted source controls in a separate status namespace and is
refused under hosted CI. It cannot produce committed-current qualification.

The reusable workflow retains the existing draft-PR/head/repository guards,
read-only token permissions, pinned actions, genuine history and independent
x64/ARM64 metadata jobs. Every input is covered by its checkout and trigger
patterns. The original V42 metadata identity controls also remain required.

Metadata qualification does not assert ordinary native execution, physical
ARM native execution, complete Node test success, legacy package retirement,
whole-chain migration or production activation. Those observations have their
own execution and source-interval records.
