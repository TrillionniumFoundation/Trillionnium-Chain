# Retained shard plan recovery on persistent storage

Run this opt-in Linux check from the repository root. Use Python 3.10 or newer, util-linux findmnt and a writable persistent filesystem. The run directory must be new. Keep the directory, including the logs of the initial attempt, even if a later request succeeds.

```bash
set -eu
kit=scripts/cell_transition/retention_resume
work=$(mktemp -d ./retention-run.XXXXXXXX)
cargo test --manifest-path trillionnium/Cargo.toml --locked --all-features \
  -p trnm-data-availability --lib --no-run --message-format=json > "$work/build.jsonl"
binary=$(python3 - "$work/build.jsonl" <<'PY'
import json
import sys
with open(sys.argv[1]) as lines:
    records = [json.loads(line) for line in lines]
[executable] = [r["executable"] for r in records
                if r.get("reason") == "compiler-artifact" and r.get("executable")
                and r["target"]["name"] == "trnm_data_availability" and r["profile"]["test"]]
print(executable)
PY
)
status=0
python3 -IB "$kit/run.py" --binary "$binary" --run "$work/attempt" --admit-resume || status=$?
python3 -IBO "$kit/replay.py" "$work/attempt" --require-wire
exit "$status"
```

The first process uses the existing ten-second request deadline for 128 groups. Exit 101 from that process remains 101 after successful recovery. Omit `--admit-resume` to observe the first result without admitting a new request. A separate request is eligible only after a recognized deadline error, no published output and positive group progress. It has its own budget. The final reader opens the result in another process. A successful replay of the logs checks consistency and does not grant a deadline pass.

Only `reused_partial_readback_verified` demonstrates partial progress followed by successful reuse. The final file has 1,440,802 bytes and covers 768 funding entries. Inspect the prefix length, changed row count, individual process exits and durations. A prebuilt prefix, a cold success, a complete cache awaiting publication, and a timed-out request with no progress are separate outcomes. Keep every attempt in the denominator. These tests exercise a local fixture with synthetic identities. They do not authorize production recovery or measure availability across operators.
