# Worker current-source native qualification — 2026-12-30

The original x64 publisher freshly reproduced all 18 carriers with explicit umask 0022 and the same 1,798 actual source inputs. This closes the downstream pipe reader's real 0600-versus-0644 metadata refusal; all native archive bytes remain equal to the retained parent. The previously executed nine ARM carriers retain their qualification because every one of their 1,788 external inputs and all 30 output bytes, modes and physical file identities remained unchanged. The integration checkout contains the resulting 86 outputs. Both complete original readers and all 51 original regression tests passed after the new x64 installation.

## Current qualification

| Check | Recorded result |
| --- | --- |
| Native production base snapshot | 15,793 materialized files |
| Latest integration source interval | 16,072 materialized files, including 279 restored historical inputs |
| Fresh x64 production | 18 carriers, 56 outputs, 1,798 source inputs; original producer under umask 0022 |
| ARM production | 9 carriers, 30 outputs, 1,795 planned inputs including 7 preceding generated inputs |
| ARM final reader | 1,788 external source inputs |
| Latest integration installation | 86 verified outputs, 36 x64 files updated from the prior accepted installation; 30 ARM files unchanged |
| Combined external source union | 1,929 paths |
| Original regression suite | 51 tests, exit 0; exact timing in the retained verbose stream |

See [the final installation and test result](validation/final-result.json), the original [x64 production report](native/x64-result.json), the original [ARM production report](native/arm-result.json), and both [x64](validation/x64-reader-after51.json) and [ARM](validation/arm-reader-after51.json) readers. These reports retain their original execution and activation flags.

The exact regression command was:

~~~sh
python3 -B -m unittest hia.tests.test_worker_proc_source_publication hia.tests.test_worker_proc_arm_source_publication hia.tests.test_worker_proc_children_source_history -v
~~~

[The command receipt](validation/original51-command.json), [unabridged verbose stream](validation/original51.stderr.raw), [stdout](validation/original51.stdout.raw), and [execution controller](validation/execution-driver.py.txt) preserve its actual invocation and original 900-second outer budget. The installation result records the source, output, and Git intervals before and after the two original readers and all 51 tests.

## Reviewed source changes

The two original review diffs are retained losslessly as [registry-thirteen.patch.gz](sources/registry-thirteen.patch.gz) and [task-nine.patch.gz](sources/task-nine.patch.gz). Each gzip stream has a zero modification time and an empty filename. Decompression reproduces every original byte, including diff context whitespace. The original uncompressed identities remain in the historical manifests and in inventory.json; the repository-copy identities describe the gzip bytes.

To inspect the original diffs:

~~~sh
gzip -dc sources/registry-thirteen.patch.gz
gzip -dc sources/task-nine.patch.gz
~~~

The [seventeen-path transition](sources/final-seventeen-transition.json) joins three explicit review stages: the thirteen-file current-registry successor, the nine-file Task receipt successor, and the final one-call ARM source-row bridge. The joined paths have the exact final identities in [the frozen review map](sources/reviewed-seventeen.json).

The Task successor preserves the original wide-path guard and its bounded-receipt constant. It verifies the complete current receipts and the recorded one-leaf registry change, then runs the original guard in a separately identified historical proof view. The original Task and static-build function bodies, four native consumers, and 90-second command budgets remain covered by the independent reviews and 35 controls.

The final ARM reader passes each source row through the existing source_pin function before calculating the registry binding. This supports the original flush and snapshot nested identity/mode layout while retaining the existing per-input physical source checks. All nine shape controls and 36 negative controls are preserved under controls/.

## Preserved earlier evidence

The first attempt to install this latest x64 publication met an actual temporary-directory quota refusal in the original historical source reader. Its transaction rolled back. A subsequent full audit verified all 16,072 physical source files and the complete Git context against the pre-installation state. The successful retry used a dedicated task-owned temporary directory under the home filesystem, with unchanged reader logic and the original 900-second outer test budget. Both refusal and rollback audit are retained in summary.json and the complete external handoff.

The earlier collection stage exposed and repaired 115 original test bodies that had been invisible to flattening. Its own source-stage result, root validation, and five-source manifest appear under prior-collection/. They remain distinct from the final native runs and the final 51-test interval.

The first Task receipt rejection, the later ARM metadata-layout rejection, and the independent proof that the failed ARM installation fully restored its 15,793-file source tree and 30 destinations remain under failures/ and in the complete bundles. The failed ARM run's 22 successful commands retain their original partial-run scope.

## Complete evidence and transport

[The complete bundle index](complete-bundle-references.json) identifies the full source archive, all x64 native output and evidence trees, the full ARM native output and evidence tree, ordinary publisher evidence, earlier collection evidence, and failed-run audits.

The ARM complete archive contains 21,770 regular-file paths, four FIFO fixtures, four symbolic-link fixtures, and fifteen original hard-link relationships. The exporter verified the exact observed fixture node inventory, retained the archive node types and link relationships, and never opened FIFO streams or followed symbolic-link targets. The receiving host independently verified all archive members and recreated the fixture topology. The 30 published output files are regular files with mode 0644 and one link.

All compact files are at most 490,000 bytes. inventory.json records each copied artifact's original path, identity, and mode together with its repository copy identity. Full source snapshots, full Git listings, and large native trees remain in the complete external archives. Packaging occurred in an external evidence directory; the parent integration process controls any later repository installation.
