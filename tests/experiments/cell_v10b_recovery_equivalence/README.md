# What agrees after M09 and M12 recovery?

Seven copies of the same stopped development producer reached the same height-133 block, chain state root, current payments and 87 budget rows. They yielded **five distinct M12 journal roots** and **six distinct measured histories**. Two different activation schedules even produced the same final owner generation and journal. These are separate checks for anyone comparing a restart with a reference run.

The public V10b input is `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. All new operations used its ordinary Rust libraries on one host. This package supplies a bounded observer and a local comparison rule. Neither belongs to the production protocol.

## What was held fixed

The [open settlement experiment](../cell_v10b_open_settlement) supplies a stopped synthetic checkpoint at height 110, generation 110 and M12 sequence 442. It includes the native stores, all SQLite file companions found after the producer exited, a height-100 application checkpoint and 5,568 bytes of original target acknowledgements. Each new copy contained 105 files and 12,298,415 logical bytes. The first observer on every copy independently read the active block, balances and journal and compared them with the producer before the next step.

The underlying 78 shard duties, seven distinct version members and two TCA3 roots had already retired. The scanner reopens their M09 records, joins the original operations and completed effects to M12 and reads the actual native Task sources. It receives no saved application Task or claim roster. The development platform, local store roles, retention plan, archived acknowledgements, Task grammar and trusted checkpoint remain prerequisites. This test adds no model read or use permission.

Fourteen acceptances had already debited 12,922 units. Seven were recorded and seven worth 6,769 units remained to observe. Seven cancellations had returned 6,769 and 66 other Tasks held 65,846. Each copy admitted the same 23 empty maintenance packets at heights 111–133 with identical IDs, ancestry and encoded sizes. All 66 outstanding Tasks expired and their 65,846 units returned. The historical 14 acceptances, seven cancellations and 66 expiries were checked separately. No recovery process submitted a settlement or a refund.

## Controlled variation

Each row is an independent stopped copy. “Hops” are numbers of consecutive admissions between native activations. Rows share the usual source-key order for payment recording except where indicated. Closure always processes all 87 budgets in the same order.

| Label | Hops | Seven observations | Final generation | Final journal prefix | Child wall s |
| --- | --- | --- | ---: | --- | ---: |
| units | 23 × 1 | h133 | 133 | 82244f5a | 28.175 |
| four | 4,4,4,4,4,3 | h133 | 116 | 314058a9 | 27.557 |
| three | 3,4,4,4,4,4 | h133 | 116 | 314058a9 | 27.335 |
| bulk | 23 | h133 | 111 | 2e75b279 | 25.706 |
| early | 23 × 1 | h110 | 133 | 042bdab7 | 31.875 |
| reverse | 23 × 1 | h133, reversed | 133 | 203e21c6 | 26.131 |
| replica | 4,4,4,4,4,3 | h133 | 116 | 314058a9 | 25.954 |

The final block was `553d3f7bce272f7a89d6d208192131636d0f69a7e0609aab8983dd6bf87ad768`. Its native state root was `ed4a7ce21178582472439f16388f3c6860e43555f0468eb5ea23715c867db577`. All seven final reports had sequence 536, with seven new observation events and 87 budget closures after sequence 442.

- **Activation alone** changed the local generation. Before any new journal write, `units.inspect` and `bulk.inspect` had identical chain state, recorded anchors and journal reports. The local generations were 133 and 111. The native progress callbacks showed 23 activation commits versus one.
- **Recording order alone** changed the root. The ascending sorted-source positions 13, 17, 25, 39, 74, 77, 78 and their reverse filled positions 443–449. Every original payment anchor, current payment, local generation and activation matched. Each successful append produced a recorded intermediate sequence and root. Closing the same budgets preserved the divergence.
- **Recording time alone** also changed the root. The same seven confirmations used height 110 or 133. Moving the observations earlier left the terminal financial state unchanged.
- **Budget closure matters** even with every payment observed. `early.inspect` and `early.check` agreed on all 14 original payment anchors and on chain balances. Open and closed budgets have different local states.

## Executable comparison

Use Python 3.11 or later from this directory with the public sibling experiments present.

```sh
python3 -B verify_eq.py
python3 -B equivalence.py
python3 -B equivalence.py four.check replica.check
python3 -B equivalence.py four.check three.check
python3 -B equivalence.py units.check reverse.check
python3 -B equivalence.py units.inspect bulk.inspect
python3 -B equivalence.py early.inspect early.check
python3 -B equivalence.py first-copy units.start
```

The command verifies the receipts before comparing two labels. The label list is available without arguments. Unknown labels or failed record checks terminate verification. The classifier is only defined on the verified observations of this fixture.

1. Admit a joint read after a matched producer checkpoint, a complete active walk to the retained anchor, checked Task and physical effect identities, owner payment readbacks, verified per-block balances and unchanged owner and journal during the read. A mutation step needs a fresh read. A growth trace alone has no joint snapshot. The earlier incomplete copy at sequence 435 and a separate eight-block incomplete walk are real negative controls. Such labels yield `insufficient`.
2. Require the same network, parameters, genesis, block, state root and height. Otherwise report `different_owner_head`. A local generation counts successful activations in this fixture and is checked separately.
3. Compare the current business projection field by field. It includes active ancestry, balances, fees, transaction and Task evidence, operation and claim bindings, original payment effects without their timing, observation status, waiting counts, reservations, resource charges and closed flags. Any mismatch gives `different_business_state`.
4. To go beyond `business_only`, also require equal local generation, complete M12 reports including sequence and root, original recorded payment anchors and the observed order of writes. The order covers every successful new payment with its intermediate report head and the fixed closure loop with its final head. Where the activation traces differ, return `same_owner_and_journal_different_activation`.
5. For `same_measured_history` require the ordered admission and activation records too. These include accepted packet IDs and sizes, parent IDs, selected heads, generations and four callback counts. The comparison covers this measured suffix from the common checkpoint. It excludes process timings, internal file layout, unrelated local activity and extra read-only opens.

The 21 unordered terminal pairs yield one matching measured history, two matching owner and journal states with different activation histories and 18 pairs with only current business equivalence. The 21 qualified snapshots across three observation stages give 210 unordered pairs. Of these, 98 have different heads, 55 differ operationally, 29 agree only on current business, four agree through the journal but differ in activation and 24 have matching measured histories. The verifier checks symmetry and the equivalence classes of each nested relation. The 17 unqualified labels stay outside these relations. The 493 excluded pairs are combinations involving those labels, not failed native runs.

The observer uses the original M12 `record_native_payment`, `reobserve_native_payment`, `close_expired` and `report` methods in `trnm-service-settlement/src/native_budget.rs`. The extra comparison in `detail.rs` checks every payment field under a common anchor on a temporary Rust value, preserving the exact historical anchor in the receipt. Earlier anchors' state roots are native readbacks cross-checked for consistency by block. The independent Python pass verifies identities, recipients, amounts, anchor height, block and generation. It does not reconstruct a full native state tree. This is evidence from trusted local development processes. The comparison never grants permission to mutate a journal, release funds, serve expired weights, or treat a head as final across operators.

## Costs and replay

There were 36 successful child runs totaling 192.734 s wall and 192.603 s CPU. Each began in a fresh process. The 29 explicit owner walks covered 38,855,889 encoded bytes across eight 10-packet scans and twenty-one 33-packet scans. These counts include repeated reads. The seven extensions each admitted 1,146,032 encoded bytes already included in later walks. They are separate measures of work. They exclude internal traversal, filesystem traffic, process output and compilation. The observer ran serially on tmpfs at nice +10 with a requested 110% CPU ceiling. These single-run costs include startup and instrumentation. They do not estimate WAN throughput or prove durability after power loss.

The retained records use Base64 over zlib. The independent verifier merges field deltas into the earlier experiment's matching response, then checks a separate full JSON digest for every child. An optional lossless packing pass stores only changed fields and the new measurements. It retains the raw archive digest. The first observer assembly attempt stopped on a whitespace match before compilation. The corrected run produced all 36 responses. No scripts from the earlier experiments were edited.

For new measurements, use the [producer instructions](../cell_v10b_open_settlement/README.md) to prepare a new closed history and locked Rust 1.95.0 libraries. Set `V` to the candidate checkout, `W` to that producer work root and `DEPS` to the ordinary dependency directory. Use a fresh local directory with executable temporary files. Pass the same optional `--cargo "$W/libs.jsonl"` to the driver and verifier when resolving freshly built libraries. The recorded run reused existing pinned libraries.

```sh
set -eu
D="$(mktemp -d)"
export TMPDIR="$D" RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
(cd "$V" && bash scripts/project-preflight.sh --audit)
nice -n 10 python3 -B sample.py --candidate "$V" --history "$W/driver/history" \
  --deps "$DEPS" --work "$D/driver" --out "$D/raw"
python3 -B verify_eq.py --candidate "$V" --deps "$DEPS" --work "$D/driver" \
  --records "$D/raw" --compact "$D/compact"
python3 -B verify_eq.py --records "$D/compact"
python3 -B equivalence.py --records "$D/compact" early.check reverse.check
```

The producer must have exited normally. Keep its complete journal file group and native stores together. The example expects the same public fixture, configuration and fixed candidate. Recovery across arbitrary histories, missing native stores, branch finality, CPV4 and FinalUse require separate evidence.
