# Reproduction

## Offline

Run from this directory with the sibling experiments available. Python 3.10 or later and its standard library are sufficient. No compiler or connection is needed.

```sh
python3 -B verify_refusals.py
python3 -B probe_engine.py
python3 -B -m unittest test_engine
python3 -B release_box.py --finite
```

The verifier succeeds only when both original timing refusals are reproduced. Calling verify_engine.py smoke --initial or verify_engine.py smoke directly returns the original sampled RSS failure. The dense and conditional holdout calculations require a passing smoke result and remain unavailable. The unit tests check that these branches stay blocked.

Each timed observation folder contains the exact observer stdout as ordered, framed zlib/base64 pieces, the per-process receipt and independent wait4 result, a medium log and the portable Cargo inventory. Inspecting the stdout requires restoring its raw pieces in order. Their length, digest, completeness and original process receipt are checked. The inventories are path-free extractions of the raw builds. The unfiltered Cargo streams, which can contain machine paths, are represented by digests. Offline verification can check their consistency with the excerpts, not reconstruct those build streams or independently attest the remote host.

[The two distinct decisions](CARGO.md) cover the earlier rejection and qualified Cargo settings. Do not introduce compiler environment overrides. They are explicitly rejected by the original native I/O boundary. The previous unqualified build is not part of the replay.

## New Linux development measurement

Use a fresh, self-contained public checkout of V10b revision 7f00287d4b0a1a6af9bc55d33b002afc1de5556c. Supply Rust 1.95.0, locked offline Cargo dependencies, the standard native Linux build tools, GNU time, nm and ar. The scripts expect a private, executable tmpfs directory under /dev/shm. The original project audit preflight runs before the source is copied. The isolated source changes are exactly the earlier progress-observation patch. Neither the source checkout nor its target directory is written.

Use a **separate copy** of this experiment in the same sibling layout for new captures. Exclude the published smoke, recheck and probe folders and generated owner.json and refusals.json from that fresh copy. Keep the plans, rejected.json and scripts. Captures refuse to overwrite existing evidence. Set SOURCE to the checkout and run these commands from the fresh copy.

```sh
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_NET_OFFLINE=true
PARENT=$(mktemp -d /dev/shm/pon-profile-XXXXXXXX)
export TMPDIR="$PARENT"
WORK="$PARENT/qualified"
python3 -B build_engine.py "$SOURCE" "$WORK" base
python3 -B build_engine.py "$SOURCE" "$WORK" opt
python3 -B run_stage.py "$SOURCE" "$WORK" initial
```

A measurement is independent of the archive. The first pair and its build evidence are preserved before strict readback. The recorded initial pair stopped with a sampled RSS refusal. The following single reversed replication is permitted only after that specific refusal. It retains both arms separately.

```sh
python3 -B run_stage.py "$SOURCE" "$WORK" recheck
```

The second recorded pair also stopped with a sampled RSS refusal. The independent confirmation probe can then run using the same qualified builds. It uses a valid original default case for checking the reference payload and compares each probe against its own linked libraries.

```sh
python3 -B run_stage.py "$SOURCE" "$WORK" probe
```

The dense command requires successful independent probes, all the original smoke checks and a sufficient predeclared cost reduction. Neither archived timing pair passed, so this command was never launched on the captured builds. Different measurements must retain their own identities and decisions. No command requires external traffic or real transactions.
