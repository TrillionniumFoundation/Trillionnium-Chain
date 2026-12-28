# Replaying native packet observation in separate test processes

Linux engineering control at 43c7de4414a54b6030d5e5f6acd9612dbb34df69.
The original test executable and its node CLI were compiled with the workspace,
all targets, all features, locked Rust 1.95.0, pinned OpenSSL 3.5.9, development
and test debuginfo off, incremental off and two build jobs. The reviewed
native tree is a60131473c1c9e2780703eec8b4c58e192b174ce. A workspace rerun
reported RESOURCE_OWNER_NODE_BUSY while initializing the observer store.
Immediate individual, full single-thread and full two-thread rechecks all
passed. Those three observations motivated repeated measurements.

| Sequence | libtest processes per round | Parallelism | Failed rounds / 20 | Failed cases / 300 | Median round ms |
|---|---:|---:|---:|---:|---:|
| Discovery, 2 threads | 1 | 2 | 5 | 6 | 652.22 |
| Discovery, 1 thread | 1 | 1 | 0 | 0 | 1221.74 |
| Follow-up, shared | 1 | 2 | 6 | 6 | 621.19 |
| Follow-up, isolated | 15 | 2 | 0 | 0 | 600.03 |

All rows used one executable with SHA256
`92545af19e17a423bd33ff56389580267024cd533e327416848cd5b782b21877`.
Each sequence used ten ABBA blocks. The discovery run invoked the binary
directly with the designated test thread count. Its busy field counts only
the literal RESOURCE_OWNER_NODE_BUSY. The follow-up measured complete rounds
including process launch and output parsing. It checks the exact test roster
against both the source and libtest. Each isolated invocation deliberately
filters fourteen cases and executes one, with the union checked exactly once.
Across six shared failures in the follow-up, five reported
RESOURCE_OWNER_NODE_BUSY and one RESOURCE_OWNER_BUSY. No retries or change of
admission rules are involved.

Nonblocking lock acquisition and concurrent CLI creation in a shared process
are a plausible interaction. The measurements do not identify an OS-level
cause. Rounds shared a single loaded host and are temporally dependent.
Zero observed failures does not establish reliability in a different
environment. These controls preserve the red workspace records. No release
gate, live service, activation, permission or native lock was changed.

## Reproduction

From the repository root, select the actual executable from the
`compiler-artifact` record of the reviewed build. Its CLI must still exist at
the compile-time path. Run only a locally built trusted artifact. The runner
accepts a new executable hash for independent builds and records that hash.
The reader pins the archived run byte for byte.

```bash
bash scripts/project-preflight.sh
d=scripts/experiments/native_observer_isolation_v1
s=trillionnium/crates/trnm-pon-node/tests/native_packet_observer.rs
python3 -OB "$d/test_readback.py"
python3 -OB "$d/readback.py"
python3 -OB "$d/isolated.py" "$binary"
out="$(mktemp -d)"
python3 -OB "$d/replay.py" "$binary" "$s" "$out/rounds"
python3 -OB "$d/readback.py" "$out/rounds/paired.jsonl" "$binary"
```

The isolated command exits nonzero on any failure. The comparison harness
retains failed cases and emits a dataset. Its exit code indicates collection
integrity only. Inspect failed case counts separately. The two JSONL files
contain the measured rounds. The test case list and names of failing tests
are public project identifiers. No host paths, private configuration or raw
service logs are included.
