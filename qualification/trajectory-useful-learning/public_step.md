# Two local evidence steps and one native checkpoint history

[Fixed scope](public_step_protocol.md) · [Consumer](public_step.py) · [Synthetic process study](public_step_run.py) · [Results](public_step_results.json) · [Tests](test_public_step.py)

A caller fixes a new isolated scope, an episode and the two expected model identities. The first record must move from the original to the candidate. Only the inverse is allowed next. An empty history names the parent at application version zero. The first native record is generation zero and acknowledges application version one. Restoration yields application version two. The returned historical version never implies that the corresponding model is still current.

| Experiment | Observed in both independent runs |
| --- | --- |
| Reversed delivery | Refused at the original model |
| Two processes, same ID and proposal | One advance, one historical acknowledgement in each direction |
| Two processes, two IDs | One advance, one stale proposal in each direction |
| Exit before the native compare | The next reader observes the predecessor. The original request can advance once |
| Exit after confirmed advance before the caller reads the reply | Readback finds the exact proposal. Repeating it returns the original version |
| Restored bytes with a fresh forward ID | Stale |
| Mismatched profile, changed request or evidence reuse | Refused |
| Earlier journal export supplied against the later local journal | Refused |

The Rust authority opens in a fresh process for each compare or load. The existing probe serializes selection and publication of the next local export. The two competitors synchronize after materializing their immutable objects and before entering the native compare. Only the winning record is reachable from the pinned head. Readback traverses the predecessor chain, reconstructs both state and event, and checks the complete record bytes. Thus, under a single honest durable authority, two different ordered histories cannot both extend the same observed head. A replay of the same proposal reads the same application step. Unknown native results propagate to the caller for readback. The experiment does not cover a failure between journal mutation and custody publication.

This is a synthetic application of the [existing probe](capacity_v3_owner.md), with no socket listener or deployed node. The probe and custody directory share a fault domain. Restoring both together is outside this guarantee. The caller is responsible for authenticating service inputs. The consumer checks structure and order only. Arbitrary well-formed evidence roots are insufficient to authorize work or payment. The public fixture contains no private model, external receipt or user data.

## Reproduction

From the repository root, use an isolated Cargo workspace with unmodified copies of the two named crates. Offline builds require their cached dependencies. The original full workspace attempt lacked shell-escape for trnm-worker-agent. The two-crate build used the original lock as input. All 73 package name, version and checksum tuples in the reduced lock occurred in the repository lock. Rust 1.96.0 compiled the test executable. Seventeen tests passed across the three modules. Both result projections matched byte for byte.

~~~sh
set -eu
bash scripts/project-preflight.sh
tmp=$(mktemp -d)
p="$PWD/qualification/trajectory-useful-learning"
mkdir "$tmp/crates"
for name in trnm-checkpoint-store trnm-checkpoint-types; do
  cp -a "trillionnium/crates/$name" "$tmp/crates/"
  diff -qr "trillionnium/crates/$name" "$tmp/crates/$name"
done
printf '%s\n' '[workspace]' 'members = ["crates/trnm-checkpoint-store", "crates/trnm-checkpoint-types"]' 'resolver = "2"' >"$tmp/Cargo.toml"
sed -n '/^\[workspace.package\]/,/^$/p' trillionnium/Cargo.toml >>"$tmp/Cargo.toml"
cp trillionnium/Cargo.lock "$tmp/Cargo.lock"
export CARGO_TARGET_DIR="$tmp/target"
cargo build --offline --manifest-path "$tmp/Cargo.toml" --lib -p trnm-checkpoint-types -p trnm-checkpoint-store
d="$CARGO_TARGET_DIR/debug"
cd "$p"
rustc --edition 2021 -Dwarnings -L dependency="$d/deps" \
  --extern trnm_checkpoint_types="$d/libtrnm_checkpoint_types.rlib" \
  --extern trnm_checkpoint_store="$d/libtrnm_checkpoint_store.rlib" \
  capacity_v3_owner_probe.rs -o "$tmp/probe"
python -B -m unittest test_public_step test_capacity_v3_owner test_capacity_v3_finite
for trial in a b; do
  python -B public_step_run.py "$tmp/probe" >"$tmp/$trial.json"
  cmp "$tmp/$trial.json" public_step_results.json
done
~~~
