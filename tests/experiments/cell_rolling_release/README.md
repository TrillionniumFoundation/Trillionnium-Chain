# Two pinned Cell releases after removal of the originating store

This local integration experiment uses the public M09 API. The publisher prepares two small dense F32 releases. Both declare a tensor, composition rules, tokenizer and environment. A single F32 value at the end of the base tensor changes in the second generation. The test checks the direct parent root and independently keeps the release plan, TCV2 content commitment and CTS1 snapshot for each generation.

Run from the repository root with Python 3, Cargo, a native C toolchain for bundled SQLite, a writable temporary directory and loopback TCP. The reference run used Linux x86_64 and Rust 1.95.0 on source commit `660e56ddb933c9a30740599d86ea932d07dc6f5e`.

```sh
python3 tests/experiments/cell_rolling_release/run.py --offline
```

Omit `--offline` if Cargo needs to obtain the dependencies pinned in the repository lockfile. The launcher copies the Cargo workspace sources and work profile into a fresh temporary directory and runs the test there. This leaves the embedded source inventory in the checkout untouched. The experiment is separate from the regular Cargo and CI test lists.

## What the test checks

Each of the four files is placed at exactly two of three stores by stable file ordinal. Each store alone fails complete content verification. The originating store and all its input files are removed. Each choice of one unavailable store is then tested with a fresh receiving cache. The test chooses the source by inspecting the two remaining local indices and serves actual BEP52 traffic on loopback sockets. It checks the byte counters at both ends.

Every row below was observed for all three choices of the unavailable store. Byte counts are application bytes. They exclude TCP/IP and the separately supplied plan and owner pins.

| Operation | Downloaded payload | Downloaded chunks | TCP connections | Received | Sent |
| --- | ---: | ---: | ---: | ---: | ---: |
| First generation into an empty cache | 32,958 | 6 | 4 | 34,347 | 658 |
| Second generation using the first cache | 78 | 1 | 1 | 421 | 156 |
| Reopen cache and read the second version offline | 0 | 0 | 0 | 0 | 0 |
| Read the first version offline | 0 | 0 | 0 | 0 | 0 |

Each operation performs the complete 32,958-byte verification, a separate TCV2 scan and local CTS1 admission. It checks all 8,193 typed values and the composition bytes. The original snapshot pin rejects the new version. A cache containing only the old generation fails verification against the new content. All operations share a 30-second wall-clock deadline.

The 78-byte update is specific to this short final chunk. Arbitrarily positioned or dense changes can require a much larger transfer. The three SQLite files share a single physical host. These results cover the declared two-copy layout and local byte access only. They do not establish independent custody, DHT discovery, WAN performance, model quality, publisher authorization, CURRENT selection, FinalUse, consensus or payment.
