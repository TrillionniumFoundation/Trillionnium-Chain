# Fetch one pinned tensor release via local provider directories

This experimental Python 3.10+ adapter composes the Unix development CLIs. A trusted operator supplies the expected tensor release, context and member IDs. Discovery resolves locations for missing members. Every acquisition writes to the same finite cache. A final native cache-only pass publishes the exact TMA1 completion marker. No operation selects CURRENT, installs a model, authenticates a release owner or authorizes use.

## Run the self-contained positive check

Build trnm-cell and trnm-cell-discovery from the same workspace revision. Run from the repository root with the two executable paths. The test uses only Python's standard library, synthetic two-file F32 content, a temporary development key and local loopback. It gives the adapter exactly the required six connections and 1,386 response bytes. After both services exit it opens the same cache under a new output name with zero network activity.

```bash
python3 -B scripts/check_fetch_discovered_tensor.py \
  trillionnium/target/debug/trnm-cell \
  trillionnium/target/debug/trnm-cell-discovery
```

## Supply trusted inputs

Use a private local working directory with distinct paths for the store, directory database, operator metadata and output. Use trusted executables. Prepare the canonical TMA1 with the existing native owner tools. Supply a separate, trusted JSON object via --pins. Its exact fields are listed below. Digest strings are 64 lowercase hexadecimal characters. TMA1, closure and member IDs are the domain-separated native IDs, not plain SHA256 checksums of the files.

| Fields | Expected values |
|---|---|
| tensor_model, closure | Independent owner pins for TMA1 and TCD1 |
| loader_generation, loader_profile | Positive integer and native profile digest |
| family | Owner model family |
| base, parent, tokenizer, layout, runtime | The five context digests supplied to pack |
| required_roles | Nonempty array of distinct role names from base, tokenizer, preprocessor, adapter, router, configuration |
| members | Array of all distinct TCM1 manifest IDs committed by TCR1, in any order |

The adapter requires a regular pins file of at most 65,536 bytes and one regular TMA1 file within the native format bound. It extracts the declared member IDs, sizes and payload digests and checks the exact operator context and membership. Before discovery, it calls prepare-tensor-model on the nested TMR1 and TMT1 and confirms byte-for-byte reconstruction of the pinned TMA1. The native tools own format and tensor validation. The pins file must come from an independent trusted source. Deriving policy from a discovered endpoint would discard that trust boundary.

## Fetch and reopen

This Bash example assumes that the uppercase placeholders are already set. The four cache limits must match on every reopen. Use an absent output path each time. The output parent must allow creation of a private temporary directory and a same-filesystem hard link.

```bash
set -eu
common=(
  --cell "$CELL" --pins "$PINS" --tensor-model-file "$TMA"
  --authentication-profile content-cache-v1 --store "$STORE"
  --cache-max-bytes 1048576 --cache-max-chunks 64
  --cache-max-manifests 16 --cache-max-db-bytes 8388608
  --overall-ms 10000 --max-bytes 524288 --max-chunks 64
)
python3 -B scripts/fetch_discovered_tensor.py "${common[@]}" \
  --loopback-dev --discovery "$DISCOVERY" --directory "$DIRECTORY" \
  --discovery-profile cell-provider-discovery-dev-v1 \
  --bootstraps "$SEEDS" --ports "$PORTS" --namespace "$NAMESPACE" \
  --network "$NETWORK" --parameters "$PARAMETERS" --genesis "$GENESIS" \
  --max-connections 64 --max-response-bytes 1048576 --output "$FIRST"

python3 -B scripts/fetch_discovered_tensor.py "${common[@]}" \
  --offline --output "$SECOND"
cmp "$FIRST" "$SECOND"
```

- Use one to four numeric loopback seed addresses including ports, comma separated. The explicit list of up to sixteen distinct allowed ports must cover both seeds and provider service ports. No provider addresses are passed to the adapter. The four discovery context pins are operator inputs.
- Online mode also supports cell-provider-discovery-pq-v2 with an explicit --pq-keys-file pointing to the operator's CPK2 public roster. Use distinct directory databases for different profiles. No private key is needed by the adapter. No profile fallback occurs. The content release profile is explicitly content-cache-v1 in either case. Signed provider hints confer no authority over a release.
- In offline mode omit all discovery and connection budget arguments. Each member is read through the native verify command. A successful member verification avoids discovery entirely. In online mode only the current CLI's exact unavailable result permits acquisition. Any other failure stops the command. A version change to its diagnostic will require review.

## Limits and accounting

A release contains 1 to 256 files in this profile. The adapter processes one file at a time. It reads each completed file for verification and repeats a full native validation at the end. Discovery temporarily materializes at most one member at a time beside the output. Allow space separately for that file, metadata, database, journal and temporary files. No global disk or memory quota is provided.

The declared payload total is checked against --max-bytes before any discovery. Each download uses its committed size as the native cell byte limit. The exact --max-chunks limit applies during final native release validation because the actual TCM1 chunk counts can be unknown until discovery. Cache row and byte quotas apply independently throughout. A failed command may leave verified chunks or members for a subsequent run.

The overall monotonic deadline spans native commands and hashing. Native timeouts are restricted to the remaining interval. Process teardown, blocking local filesystem calls and cleanup may extend wall time. Use --overall-ms from 10 to 86400000, --request-ms from 10 to 30000 and --parallelism from 1 to 4. Maximums for the online invocation are 100000 connections and 512 GiB of response bytes. These totals include discovery and are decremented after each successful fetch. An unsuccessful fetch stops the operation with no further attempts. Independent CLI calls have separate internal validation limits. This adapter does not impose an aggregate signature-verification or CPU quota.

The output JSON reports complete member hits, total connection attempts and total received response bytes including directory responses. A member hit means that the entire manifest and content verified locally. A newly discovered manifest can still reuse chunks from another version. The final fetch-tensor-model runs with no peers and zero response bytes. Only its exact verified marker is linked into the requested output path. No durability guarantee against a system crash is made.
