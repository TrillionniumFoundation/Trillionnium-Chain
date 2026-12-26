# Cold recovery just beyond 65,536 permanent accounts

The original release [control at V10b](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/growth_reference_tests.rs#L241) passed once in 2,660.81 seconds of Rust harness time. The repository's named-execution validator also passed. Selector 539 was ignored in the default run. This separate selection used the [same executable](../v10b_release_capacity/records/execution.json) as the three opt-in capacity controls.

Four genesis accounts and 65,533 signed transfers produced 65,537 permanent accounts. The first 255 blocks contain 256 transfers each, followed by 252 in block 256 and one in block 257. The recorded nonces are 16,384, 16,383, 16,383 and 16,383. The original test interrupted publication before the final switch. The old active pointer remained at generation 256. The first cold open recovered the new generation and compared the complete expected state. Another cold open returned the same root, tip and generation.

The final commitment separates **65,537 permanent accounts** from **25 working keys**. The declared maxima are 1,000,000 accounts and 65,536 working keys. The two balances of 38,783,561 and 1,473,439 test units plus zero escrow reconcile to 40,257,000 issued units. The increase over genesis is 257 block subsidies. The retained transcript does not carry every account leaf.

This is the complete-state development reference, with a cooperative interruption. It does not demonstrate bounded witnesses, service at the maximum, survival of physical power loss, any imposed host resource envelope or production activation. Harness time includes setup and recovery. It is not a sustained transaction rate.

## Repeat

Run `python3 -B verify.py` for the normalized transcript, balance and commitment checks. The directory prefix of the test executable is removed. File size and SHA-256 refer to the original combined log. With that same raw log and the clean candidate, `python3 -B verify.py --source "$V" --log "$LOG"` checks identity, normalization and the original case gate. A new execution has a different elapsed time and may use a different executable path. For a fresh run on an appropriately provisioned development host, use the original test and gate directly.

```sh
set -eo pipefail
name=store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen
cd "$V/trillionnium"
cargo +1.95.0 test --offline --locked --release -p trnm-pon-node --lib "$name" -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$LOG"
cd "$V"
python3 -B scripts/ci/check_required_native_test.py "$LOG" --test "$name"
```
