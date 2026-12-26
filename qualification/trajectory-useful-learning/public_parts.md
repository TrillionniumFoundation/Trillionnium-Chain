# Read-only replay of the two public HIA archives

At the 14:45 UTC snapshot on 2026-12-26 both new tips came with provenance manifests. The first full pack transfer exceeded local disk capacity. We discarded that incomplete temporary pack and repeated both checks from the start with bounded packs. No binary from either archive was executed.

| Head | File references | Objects in manifest | Encoded bytes | Original object bytes | Parts | Fetch groups |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Journal](public_parts_journal.json) bd3be275 | 4,657 | 2,567 | 173,308,088 | 1,514,978,800 | 2,576 | 2 |
| [Ingress](public_parts_ingress.json) 4feb3e84 | 93,960 | 17,404 | 2,567,134,659 | 5,136,269,364 | 17,641 | 21 |

Both manifests account for all 98,617 file references. Summing lengths at those references gives 23,772,458,808 bytes. Repeated references count repeatedly here. We count each object once per archive for the object columns. The ingress archive also contains a separate 18,047,898-byte compact public input view, checked as one more identity stream. That explains both the extra stream in the checker output and the difference between the 2,740,442,747 encoded object bytes and 2,758,490,645 part bytes read.

[Verifier](public_parts.py) checks shard identities, object coverage, ordered offsets, part hashes, lengths and hashes before and after decompression. Stream state survives crossing fetch groups. Each temporary Git object directory holds one group of at most 2,500 part entries and 128 MiB of declared payload. These limits exclude Git overhead and the in-memory metadata index. The result establishes internal consistency with these pinned manifests. Native reproducibility, execution on an independent worker and utility of a decision each need their own evidence.

## Replay

Use a bare clone with the pinned commits, trees, manifests and JSON shards available locally, and an origin that can serve requested blobs. Use a Git version supporting `--no-lazy-fetch`. From this directory run

```sh
python -B -m unittest test_public_parts
python -B public_parts.py "$BARE" "$TEMP" bd3be27517db3f92de07a059d20dd6ef3e88b30d >journal.json
python -B public_parts.py "$BARE" "$TEMP" 4feb3e84a070651ffebc225e588f90ecc977217a >ingress.json
cmp journal.json public_parts_journal.json
cmp ingress.json public_parts_ingress.json
```

The four unit tests passed on the replay host. Two completed real runs matched every part, stream and file reference. Missing material or a failed transfer invalidates the entire run.
