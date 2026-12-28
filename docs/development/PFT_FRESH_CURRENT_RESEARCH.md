# Fresh authored PFT research readout controls

Scope: bounded current synthetic inputs only. The six donor production modules are
integrated with fresh current tests; the historical donor fixture includes are
not imported. Existing typed-f64 core tests remain unchanged. Historical
qualification and branch inclusion remain separate and unverified.

The fixture generator independently frames deterministic 2x2 matrices, pinned
JSON, little-endian binary64 payload commitments, and TCV1 owner metadata. It
does not read old evidence. Wire bytes are embedded as hexadecimal in the fresh
fixture JSON to keep all test input bytes in the distributed source inventory.

Generate into a new destination (never overwrite retained bytes):

```sh
python3 scripts/generate_pft_fresh_current_fixture.py /fresh/scratch/directory
```

Compare the generated directory byte-for-byte with
`trillionnium/crates/trnm-pon-node/tests/fixtures/pft-fresh-current-v1`.
The new test module checks two integer oracles, binary64 byte outputs, pinned
loader refusals, real temporary SQLite owner inspection/readout, current owner
fences, cold reopening, resident cache clearing, and successor rebind. These
authored development controls establish no external source authentication,
training, useful work, production adoption, execution authority or settlement.
