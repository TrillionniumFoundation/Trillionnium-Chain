# One precommitted owner operation per checkpoint

The [active recovery fixture](../cell_v10b_active_accounting) left an application pin at generation 4 after a root had reached generation 5. That failed copy remains unchanged. It lacks a prior intent authorizing a specific successor. This experiment used **new stopped copies** and a prospective recovery rule. No intent was inferred from a directory already ahead of its pin.

We used the original libraries at V10b `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. The added files implement local orchestration for a single trusted operator on synthetic development data. They confer no authority over a production catalog.

## Boundary and evidence

The source was the complete stopped height-109 producer from the earlier experiment. A fresh receiver repeated the 48 missing payment observations, reached M12 sequence 837 and admitted the same empty height-110 block. Its active view and service read matched the earlier receipts. The old term had retired at 100. The second term ended at 110. No version was read for use at or after its deadline.

All nine operations at height 110 ran on the same receiver. Two native root retirements preceded the seven distinct physical member retirements. The original provider plans, native stores, journal and checkpoint remained in place. The final joint readback also retires outstanding provider slots through the earlier observer and rechecks the complete history. All 54 observed payments totaling 47,994 development units, seven measured balances and the full ledger matched the earlier terminal readback. No new payment was submitted.

## Exact recovery rule

For each operation, the controller makes a private disposable copy of the closed local stores. It performs that single, authorized retirement on the copy through the original native owner. That computation determines a unique expected receipt, complete post-operation inventory and exact successor commitment **before** the corresponding live action.

1. The controller writes a local intent by syncing a new file, replacing the destination, syncing its directory and reading the result back. The intent binds the chain, parameters, genesis, active block, balances, local generation, journal head, catalog, plan, retained set, operation, funding claim, contract, version, both inventories and original return value.
2. A new observer sees the old state with the intent present and returns `await-owner`. It performs no retirement or pin write. Only a separate explicit `apply` runs the operation against the exact old pin. That process verifies the native return and exits while the application pin still holds its old value.
3. A new process checks the [native catalog prefix](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-data-availability/src/cell/version_retention/owner.rs#L518-L548). The application admits only the original saved commitment or the exact successor from the prior durable intent. It reopens the catalog at the selected exact anchor and checks the full owner context, work item, inventory and prior successful local marker. An unknown anchor has no authorized transition.
4. For each root the observed new commitment must equal the predeclared one. The observer atomically replaces the stale application pin and reopens through the original strict catalog helper. For each member the catalog commitment stays fixed. Equal-size objects make aggregate occupancy insufficient to identify the completed operation. The observer repeats the exact named native member retirement, requires its original receipt and confirms unchanged inventory. This replay is an extra native call. It does not advance the catalog or release additional bytes.
5. The observer persists a matching record and exits. A fresh confirmation process verifies the exact stored pin, inventory and matching record, then persists the completed checkpoint. No later operation may proceed without the prior matching completion. The experiment repeats confirmation for both roots and the last member.

The owner paths are [root and member retirement](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/storage_service/version.rs#L508-L566). The observer calls these methods on actual local stores. No owner result was stubbed or manually inserted into a budget or catalog.

## Observed costs and limits

All 51 child processes succeeded. Each completed operation left a separately checked intent, match and completion record. Two stale-pin transitions recovered exactly, 4 to 5 and 5 to 6. The subsequent seven members used seven named checkpoints at generation 6. The first root left 151,552 bytes occupied, 73,728 of which belonged only to retired roots. The second left all 151,552 bytes waiting for physical retirement. Occupancy after the seven member steps was 147,456, 143,360, 139,264, 135,168, 69,632, 65,536 and zero bytes.

| Phase | Child processes | Wall s | CPU s |
| --- | ---: | ---: | ---: |
| Native previews on isolated copies | 9 | 20.810 | 20.786 |
| Live operations, matching and confirmation | 39 | 86.462 | 86.388 |
| Joint recovery, block advance and final check | 3 | 42.587 | 42.562 |

The 13,429 bytes of intent data are repeated in two local marker sets. These files total 40,287 logical bytes plus two 44-byte pin replacements. The nine previews copied 120,222,935 logical bytes of stopped state. Copying took 106,951 microseconds in the Python controller, and initial intent publication took 714 microseconds in total. The child timings above exclude those controller costs, the original producer, compilation and Python verification. They include process startup and repeated native readbacks. The measurements came from one tmpfs host at nice +10. They do not estimate persistent disk latency.

This is a deliberately expensive reference implementation. It requires a closed owner between steps, one trusted local writer, the original state, durable local markers, deterministic native results and authority to perform these retirements on private disposable copies. The preview mechanism applies only to this local development workflow with no external side effects. Earlier failed histories without a prior intent remain unresolved. The experiment covers normal process exits at specified boundaries. It makes no claim about power loss, concurrent operators, an interrupted file replacement, lost checkpoints, online service continuity, cross-host finality or model-use authorization.

## Verification and reproduction

From this directory in the public experiment tree run the independent checker under Python 3.11 or later.

```sh
python3 -B check_pin.py
```

It reconstructs catalog anchors, ordered operations, individual receipts, physical occupancy and funding identities from the public model fixture and the previous verified controls. The nine-step JSON archive uses zlib and Base64. Three larger joint responses are identical to the earlier active recovery sample. Their fresh full-response digests, resource measurements and status are checked separately. The optional work-directory pass also reads every raw local response, intent and marker.

A new physical source must be paired with its own stopped file-group receipts. SQLite companion bytes may vary between independently created sources. Use Rust 1.95.0, the exact candidate directory `V` and its ordinary offline test-profile dependencies `DEPS` as documented by the previous experiment. Make new private work directories on an executable temporary filesystem. Add the same optional Cargo artifact argument documented in the previous experiment when using a fresh dependency build.

```sh
set -eu
W="$(mktemp -d)"
export TMPDIR="$W" RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
(cd "$V" && bash scripts/project-preflight.sh --audit)
export CELL_OPEN="$(cd ../cell_v10b_open_settlement && pwd)"
export CELL_ACTIVE="$W/paired"
mkdir "$CELL_ACTIVE"
cp ../cell_v10b_active_accounting/*.py ../cell_v10b_active_accounting/*.rs \
   ../cell_v10b_active_accounting/first-check.json "$CELL_ACTIVE/"
nice -n 10 python3 -B "$CELL_ACTIVE/finish_active.py" --candidate "$V" --deps "$DEPS" \
  --work "$W/earlier" --out "$CELL_ACTIVE/records"
python3 -B "$CELL_ACTIVE/check_active.py" --candidate "$V" --deps "$DEPS" --work "$W/earlier"
nice -n 10 python3 -B pin.py --candidate "$V" --deps "$DEPS" \
  --source "$W/earlier/history" --work "$W/driver" --out "$W/out"
python3 -B check_pin.py --candidate "$V" --deps "$DEPS" --work "$W/driver" --records "$W/out"
```

The recorded run reused the already stopped producer with the original file-group receipts and cached libraries. The paired procedure creates its own new input and keeps the published controls unchanged.
