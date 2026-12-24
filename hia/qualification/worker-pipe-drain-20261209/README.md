# Worker pipe drain review evidence

This compact archive supports review of the Linux x86-64 native Worker pipe owner. It is a review subset; it is not the complete replayable qualification directory.

The unchanged original nonblocking and drain helpers are compared on real kernel pipes with the HIA-emitted native owner. Final v5 runs four tests, 26 paired original/native cases, five callable controls, ten ordinary protocol controls, two C/C++ callers, seven emitter refusals and 21 source-owned evidence-tamper controls. The independent reviewer additionally rejected all 13 previously accepted false proofs plus three final producer/query omissions.

Native runtime ownership covers GETFL/SETFL ordering, eight attempts of 8192 bytes per stream, actual EINTR/EAGAIN/error handling, stdout-before-stderr priority, one shared 8388608-byte budget, actual consumed over-limit reads, EOF close, borrowed-fd integer representability, and owned output/descriptor release. The runtime image is static and uses actual syscalls; no host program supplies the business decisions.

Full Worker spawn, command-loop deadlines, process-group signaling, leader wait integration, whole Worker/Node integration, production activation and Rust retirement remain open.

## Final identities

- Native image: 8192 bytes, SHA256 7de9e319232bee5e08fff2c22f5c394dc2c3886fdf73165b1b73e8ca0f70fc53.
- Original observer executable: SHA256 118ae3591d5cffab20d9f68044091cee5a07fab5563a1b6d488def769657a3b0.
- Full v5 qualification.json: SHA256 68dab08c0276babfdefc2eac35cf7828a641b185c57e1b59f4f2884c07f38de5.
- Canonical 29-input source map: SHA256 0d5b2c54f92bffbdd1b571be2764821b46da2b8f1dd0258c0f00c92b21dc5b0a.
- Independent 16-mutant report: SHA256 9cbfe5cb08068a1c5b122a970bc11a0397a31aa6d5155713459564437db89290.
- Complete original command_runtime_exec.rs: SHA256 c22179eee51a6d0bc5fd980c45eba7c02d554d2a8ff41ee51868c7bf69629040.

All 29 final source inputs were separately checked against the publishable local tree. Every file exists with matching bytes/hash; no transport lock or Python cache file is in this source closure.

## Retained complete evidence

The complete raw v5 proof remains on ai395 at /home/qq/trnm-hia-continuation-386149/worker-pipe-tests-v5/qualification. Its inventory lists 511 retained files totalling 158160048 bytes, excluding qualification.json itself. The sibling qualification-readback-mutants directory retains the 21 negative copies. The complete independent mutation report and retained refusal inputs remain under /home/qq/trnm-hia-continuation-386149/worker-pipe-independent-v5.

Durable final job 1a25e277e8d-10ced-c51 exited 0, with all four tests passing in 10.912 seconds. Independent job 1a25e29b87d-10ced-c83 rejected all 16 mutations in 4.881 seconds. The included wrapper streams are complete reads from those durable job records.

## Preserved failures

prior-defects retains the actual v2 fd alias vulnerability and the independent v1/v2 readback defect reports, where 13 malformed or omitted proofs had been accepted. The v4 producer run failed before any test methods due to Python local-variable shadowing; its raw failure log and failure explanation are included. Its output was preserved and v5 used a fresh output directory. These failures are not relabelled as passing evidence.

## Contents and limits

v5/qualification.json is the complete final report. v5 includes normal native construction, original compiler, Cargo invocation, emitter invocation, callable/protocol/C caller and tamper-control summaries. source-before.json and source-after.json preserve the exact capture maps. wrapper-logs contains raw job output; independent-v5 and prior-defects preserve independent observations. review-manifest.json identifies every included file.

Binary outputs, full fixture bytes, retained compiler/dependency binaries, individual source copies and every mutation tree stay in the complete remote proof rather than being duplicated here. To replay the complete validator, use that full directory and the exact frozen source. This archive alone does not claim complete readback or GitHub CI success.
