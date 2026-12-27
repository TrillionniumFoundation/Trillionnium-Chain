# Discover and resume a pinned Cell release through local pipes

**Two sources available at different times completed the child update.** The reader saved two new pieces from A, exited and later received two different pieces from C. Waiting for four simultaneously available pieces left the same request unfinished. Contact with A again added no new piece. Reopening a complete cache still required a current owner observation.

This is a local exercise on public synthetic V10b material. Separate Python processes exchange framed messages through ordinary pipes. A directory knows the currently available site labels for one known content identifier. Site processes have different working files, all under one local account. There are no sockets, public discovery, independent operators, signatures issued or verified here, or new native authorizations.

## What this adds

- [Striped copy](../cell_v10b_striped_copy/) staged complete responses before testing combinations. [Split metadata](../cell_v10b_split_metadata/) identified both the data and controls by one key.
- [Manifest lifecycle](../cell_v10b_manifest_lifecycle/) archived two native owner-view sequences and replayed full site pairs from prepared inputs. [Warm successor](../cell_v10b_warm_successor/) measured range retrieval after an intact parent.
- Here each new reader asks the directory about the known identifier, consumes one recorded view, decides whether any source lookup is needed, requests only available inputs and exits. Source processes enter and leave the schedule with normal shutdown. One path has no complete four-slot source set for the new binding at either update request.

The identifier is the public 32-byte key beginning `9b5b994c37071627`. It names the canonical 22,890 B owner, plan and version record. The controller converts the two matching historical view sequences from [observed.json](../cell_v10b_manifest_lifecycle/observed.json) into a fixed lookup table. The directory returns the complete recorded view at each requested fixture time. The test accepts reads only if both recorded roles are current. Its status table is a trusted input. These times do not advance the CRP1 plan height or stand in for a new chain observation. The application neither signs a request nor infers an end user's permission from the table.

## Order and placement

Every case starts with a new, empty cache. Each time below invokes a fresh reader process. P and C are the original parent and child in the same identified content set. Changing the selected version is separate from the archived root transition.

| Fixture time | Request | Recorded role pair | Reader action |
| ---: | --- | --- | --- |
| 10 | P | absent, absent | Hold |
| 20 | P | current, absent | Hold |
| 21 | P | current, current | Locate A and B, reconstruct controls, load P |
| 30 | P | prior root, prior root | Hold despite cached P |
| 31 | C | current, prior root | Hold |
| 32 | C | current, current | Load C or preserve partial progress |
| 799 | C then P | current, current | Try C again, then read P in another process |
| 800 | P | expired, manifest unavailable | Hold despite cached P |
| 900 | C | expired, expired | Hold |

A, B and C in the **source** schedule are cyclic permutations of site labels 0, 1, 2. Their roles in the schedule are independent of the requested child C. Site i holds the two original slots 2i and 2i+1 across all thirteen bindings and one of three metadata lanes. Each contains only 11,447 lane bytes and 67,748 CRS1 bytes plus the known identifier. Staging inputs come from [the public export](../cell_v10b_passive_replica/). The consumer receives no reference model files.

At 21 the caller obtains two lanes, recovers the exact control record and checks its known ID. It verifies the original CRP1 plan and all 78 CSP1 operation entries and extracts the corresponding CRC1 piece identifiers. For each new piece it checks the original binding, slot and content identifier. Files are synced before exit. Reassembly requires four distinct verified slots for the same binding. It checks the raw chunk and all six regenerated pieces. The loader checks every selected raw chunk and each complete member against the requested TCV2 declaration, including on cache hits.

P has seven chunks in 65,656 bytes. Six chunks totaling 49,272 B can be rechecked under C's own declarations. Binding 9 needs four new 4,177 B pieces for the changed 16,384 B chunk. Source fragments always stay associated with their original physical binding. Complete reads cover Base, rules, tokenizer and runtime. The consumer checks all 15,358 F32 values and applies the public synthetic operation y = 2x + 1. The independent checker compares both a complete payload digest and the expected computation digest. This is a local functional calculation, with no actual Hepta model activation or quality claim.

## Maintenance and policy comparison

After the first delivery, source B exits normally. In the rotation case A and C are available at 32 and both exit before 799. In split availability only A is available at 32, then A exits and only C is available at 799. In steady availability only A is available at both times. The controller starts and stops its own fixture processes only.

**Batch** requests all presently missing bindings once per selected site and keeps partial pieces. **Single** uses one data request per binding per site. **Wait** requests data only when the current offer and the existing cache together cover four slots. **Whole** requests all thirteen bindings from A and B at 21 regardless of which version the caller will request next. It initially decodes P only.

Each row below gives one complete ten-reader schedule. The byte counts and completion outcomes agreed across three distinct cyclic placements. Both current P requests succeeded in every case.

| Availability | Policy | Child at 32 / 799 | Lookups | Data calls | CRS1 B | Total framed B | Final file B |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Rotation | Single | yes / yes | 2 | 16 | 84,636 | 111,953 | 189,570 |
| Rotation | Batch or Wait | yes / yes | 2 | 4 | 84,636 | 111,425 | 189,570 |
| Split | Single | defer / yes | 3 | 16 | 84,636 | 111,997 | 189,570 |
| Split | Batch | defer / yes | 3 | 4 | 84,636 | 111,469 | 189,570 |
| Split or steady | Wait | defer / defer | 3 | 2 | 67,928 | 94,671 | 156,478 |
| Steady | Single | defer / defer | 3 | 15 | 76,282 | 103,598 | 164,832 |
| Steady | Batch | defer / defer | 3 | 3 | 76,282 | 103,070 | 164,832 |
| All three | Whole | yes / yes | 1 | 2 | 135,496 | 162,161 | 240,430 |

In split Batch, the initial P costs 91,408 framed bytes. The partial C costs 8,794 B and its later completion costs 8,795 B. The extra data are exactly 8,354 B in each step. The final P read costs 351 B for the owner exchange alone. At time 800 the expiry result costs 364 B, with no locator, metadata lane, fragment or application load. The same site repeating its two slots in steady Batch triggers a lookup but no repeated fragment request.

For this fixed pair assignment, if there is no raw hit, the number of slots available to reassemble a job is twice the number of distinct source labels that have supplied it. Under retained immutable inputs and no eviction, two distinct sites are necessary and sufficient. This explains both the split success and the steady deferral. The whole-stream policy tolerates the absence of future sources for this pair, at 50,860 extra initial-plus-update CRS1 bytes compared with a completed selective exchange. A complete warm cache still depends on the independent status lookup in this protocol.

## Startup and byte accounting

Across 36 schedules and 360 fresh readers there were 114 complete loads, 30 deferrals with inadequate coverage and 216 holds at the role check. Of 72 current child requests, 42 completed. All 72 current parent requests completed. The holds include 36 checks at time 800 with a previously loaded parent. A hold returns before parsing or using cached content. The controller separately counts file names and sizes after every exit. These are scheduled outcomes, with no population or uptime interpretation.

| Frame pair | Calls | Request B | Response B |
| --- | ---: | ---: | ---: |
| Recorded view V | 360 | 14,400 | 112,428 |
| Active site lookup L | 81 | 3,240 | 450 |
| Metadata lane M | 72 | 2,880 | 824,472 |
| Selected data D | 216 | 9,288 | 3,355,128 |

Every frame has a four-byte length. Requests add a one-byte kind, two-byte time, 32-byte content ID, one-byte destination and one byte per selected binding. A data reply contains the two original extents for each requested binding. The 4,322,286 framed endpoint bytes already include all requests, responses, locators, controls, view checks and 3,354,264 CRS1 bytes. The controller relays every frame through two local pipe legs. Adding its 25,858 B of final observation frames and 132 one-byte ready signals gives 8,670,562 total pipe bytes. The bootstrap identifier and the requested time, policy and version are supplied through process arguments. The figures exclude executable loading, source preparation, process arguments and local file reads. Cache size counts logical file lengths only.

Across the 36 parent starts at 21, the median reader wall interval was 119.454 ms and the median consumer CPU interval was 22.262 ms. The median sum of directory and initial two source readiness intervals was 141.781 ms. Their per-case sums with first-parent reader wall time had a median of 271.822 ms. This startup accounting excludes the earlier two held readers and staging. Reader wall timing begins before process launch and includes relays, output, sync and clean exit. CPU timing covers the reader routine after imports through its final directory sync. The numbers reflect a small local Python fixture with a recently written filesystem cache. No transport or native service latency can be inferred.

## Reproduction

Use Linux with Python 3.11 or later. Keep the public replica, split metadata, manifest lifecycle and recovery I/O experiment directories alongside this one. The checks use the archived observations without opening any signing material. Run in this directory.

```sh
python3 -B verify.py
nice -n 10 python3 -B exercise.py --out new-run
python3 -B verify.py --records new-run
```

Both scripts accept `--experiments PATH` for a different directory containing the three public data experiments. The recovery I/O Python decoder must remain in the sibling location. The runner also accepts `--temp PATH` for local scratch. It uses one temporary case at a time and waits for ordinary child exits.

Each [record](records/) has twelve schedules. A schedule lists the policy, source permutation, process-ready entries and reader observations. A ready entry lists fixture time, label and elapsed ns, with label 3 reserved for the directory. Reader entries list time, requested version, result, frame ledger, file count, logical bytes, CPU ns and wall ns. A frame ledger entry has kind, destination, binding bit set and the two framed lengths. A successful result lists group hits, new raw groups, zero pending slots and two output digests. A deferral lists group hits, incomplete groups and retained slots for the first incomplete group.
