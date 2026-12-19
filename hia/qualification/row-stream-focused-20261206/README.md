# Fresh private row-stream observations

This is a focused development observation of the restored row-stream source,
not a complete qualification. The canonical full report remains **FAIL**;
mandatory physical controls remain required and unexecuted in this local scope.

The fresh run took 69.392215998 seconds and completed eight semantic controls,
22 calls to the original Rust oracle, 832 commands across eight actual native
processes, and seven guarded native calls. Three real SQLite cases covered a
cold six-row snapshot with a complete 16 MiB value, a held WAL generation with
the same complete value, and a cold five-row successor. Each six-row scan read
261 actual BLOB chunks. The native owner retained complete row bytes and
matched original metadata and digests; all eight native processes closed
cleanly. The provider resource count after each completed SQLite close was zero.

The count admission check accepts the original 100,000,000-row bound while
actually exercising one row. It does not claim a 100-million-row execution.
The SQLite-to-row transport in this run is qualification-only. A production
single-process snapshot owner, external finality, and application-root
verification remain separate work.

## Evidence and source identity

- [Development record](report.json) gives the exact scope, counts, executable,
  source identities, and independent archive readback result.
- [Focused observations](focused-semantics.json) include the actual invocation,
  environment, source fences, original outcomes, provider observations, and
  native process records.
- [Canonical full report](canonical-full-report.json) preserves its FAIL result.
- [Captured local runner](focused-runner.py) is the exact observed 3,892-byte
  source, SHA-256 `4a2663d9542ab15966080c666d27cfb25cdc193d1f252bf6c4ce537038e92259`.
  Its guard stops before creating the first traced child. It does not modify the
  repository qualifier or its mandatory CI entrance.
- [Semantic-stage record](semantic-stage.json) and [controls](controls.json)
  are captured before the scope boundary. The final physical status is
  `NOT_EXECUTED_BY_AUTHORIZED_SCOPE`, not a fresh ptrace refusal or a pass.
- [Complete observations archive manifest](archive-parts.json) retains every captured
  file, including original/native binaries and raw calls. No files were omitted.
  [The member manifest](archive-members.json) records all 753 archive members,
  including 682 regular or hardlinked files and 355,547,006 logical file bytes.

The archive is 40,643,778 bytes with SHA-256
`fb065d181695ab0584da3981335a24f16f4cd61b7417c5d93edfe7a85671b10e`.
Both the producing worker and the integrating worker independently read back
every file member and compared its exact length and SHA-256. The native ELF is
405,008 bytes, SHA-256
`5a5724b5e807dddaca8efbda99bb1820605f4f6b59b054d9227288ae8af1dd97`.

The source checkpoint tree is
`64b8a1da28159ed768e53a529a34e94199969c56`; its local commit when tested was
`fec0a0b9e9c1ddbcfc90cf896fe9fa42c35f8b26`. The source-set identity is
`8edafdb6fd2843f37e8f37b1fe5952feb7badca54602ff88b31b09f6b867b2ac`.
These observations do not transfer qualification to later source changes.

## Reassemble the complete archive

The upload interface accepts request bodies up to 16 MiB. The exact original
archive is retained as five ordered parts of at most 8 MiB each; no evidence
was removed or recompressed. Every part has independent SHA-256 and Git blob
identities in the manifest. From this directory, choose a new output path:

```sh
python3 -B reassemble.py --output /tmp/row-stream-observations.tar.gz
```

[The reassembler](reassemble.py) refuses existing outputs, changed parts,
incorrect offsets, and a different complete archive identity.
