# Actual normal acceptance retained for owner v6

The first v6 normal run completed with exit 0 and PASS. It built the provider
fresh; no retained-provider reuse was selected. All 59 captured source identities
were equal before and after execution. The source-bound README and executable
sources have not been edited after this run.

| Actual profile | Fresh path | Original cold reopen | Original Prepare replay / Begin / Bind |
| --- | --- | --- | --- |
| Direct, plain | Absent | PASS | PASS |
| Direct, observed | Physically empty | PASS | PASS |
| Selfhost, plain | Absent | PASS | PASS |
| Selfhost, observed | Physically empty | PASS | PASS |

Each invocation published the actual stored random identity, sequence 1 and its
canonical root. Both observed streams contain exactly 128 actual provider calls
and are byte-identical to the retained v5 ordinary traces. They include one
initialization OPEN and one final CLOSE. Input/output guards, WAL/configuration
and physical first-Event readback passed in all four cases.

Both native backends actually executed the new nine-function HIA emitter.
Plain emission produced the same 4,656-byte carrier object; observed emission
produced the same 4,888-byte object. Each matched its independently assembled
reference exactly. Final readback checked the complete 2,009-byte plain carrier
text with 20 relocations, or 2,082-byte observed text with 22 relocations.
Every one of the five journal state-machine instruction hashes matched the
corresponding frozen v5 native build.

The ordinary report SHA-256 is
fabf6228a3b61b798f0b4484b4898c802b675777fad6ae4a3955828fe8d42c45.
The fresh provider image SHA-256 is
13433e5cb10e21991ae365666f24a7f91ee27f2f9aa77dc2941d22149cadd887.

| Actual final image | SHA-256 |
| --- | --- |
| Direct, plain | 8db9eacf4d1e0e78ae8838ea57d737182cac316d46d09608fbdd17e5f4346b0f |
| Direct, observed | 1f8002f61ced91fd794b7d262eb8ba1adca02eed69cbaf20ecac328b66cea4e6 |
| Selfhost, plain | bb2a3b049b5cca910438215dd0bf35a7023a424bea34d60ef353c219f08eddb6 |
| Selfhost, observed | 023df124b9380e96ac51adc44df9167c9ea4bd8b7bbd1a0a15ee1170ca898ce7 |

[normal-fresh01/index.json](normal-fresh01/index.json) records hashes of the
retained raw ordinary result, four complete build receipts, fresh provider build
receipt, two traces, runtime streams and initial authoring streams.
[native-emission-raw.zip](normal-fresh01/native-emission-raw.zip) retains 60 exact
members: actual emitter images, emitted and independent reference objects,
authoring receipts and native-execution/assembler/disassembly/relocation streams.
Each member is listed with byte count and SHA-256 in the index.

These are actual retained outputs, not reconstructed observations. The old v5
baseline was read as frozen prior evidence and was not reexecuted by this run.
This report establishes the stated ordinary component behavior. It does not
claim full owner/failure/interruption/power-loss qualification, complete public
make/Replay migration, production Node activation or Rust owner retirement.
