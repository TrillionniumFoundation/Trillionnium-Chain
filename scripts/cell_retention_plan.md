# Whole-domain retention drill for small Cell catalogs

This optional development tool plans two or three complete copies of each single-chunk payload and all its context-specific manifests. It can initialize local slot directories from one trusted cache and rebuild missing slot directories from other slots through bounded, loopback-only `trnm-cell serve`, `fetch` and `verify` processes. It uses no remote endpoints, registry or signing keys.

Use a private, disposable directory under a single operator's control with one writer and a trusted native binary. Python 3.10+ requires only its standard library. The self-test creates two tiny data-only releases locally, verifies the optimum, seeds, closes the publisher, removes each of the three temporary slots in turn, recovers each once, and checks that the final invocation transfers nothing.

```sh
python3 -B scripts/check_cell_retention_plan.py /path/to/trnm-cell
```

## Data contract

The planner reads two operator-supplied JSON objects, each limited to 1 MiB. Obtain the model and environment declarations from an independently verified owner catalog. Keep these declarations, all tensor contracts, version descriptors, history and any required authorization records outside the caches. Budget their storage and distribution separately. Do not pass any secrets.

* `catalog.json` has exactly `manifests` and `versions`. The former maps each lower-case TCM1 identifier to the full hex-encoded canonical manifest. `trnm-cell manifest --store STORE --manifest ID --output FILE` exports its binary contents. The set is the exact union across all versions. At most 16 manifests and eight distinct payloads are supported. Each must have exactly one chunk.
* `versions` is an array of one to eight objects with exactly `version`, `model_root`, `environment`, `tmr1`, `tcd1`. The first is a unique opaque 128-character lower-case hex label. The next two fields are lower-case IDs of the TMR1 model release root and TCD1 environment closure. The final fields are their complete hex-encoded binary declarations. The model closure is embedded in TMR1. Both closures must have the same family and generation, with the model runtime field equal to the environment ID. This is a restricted lab profile.
* The script checks the three kinds of content ID, framing and membership in each TCR1 and TCD1, equal manifest and release contexts, content digest and length. The label joins the operator's inputs only. The tool does not derive TCV1, validate router or ancestry semantics, interpret roles or paths, prove completeness of the owner's declarations, or establish model selection. The native release and version readers must verify the actual loader inputs separately.

Example `policy.json` with homogeneous positive integer limits

```json
{
  "domains": 4, "losses": 2,
  "logical": 70000, "chunks": 5, "manifests": 6,
  "source_connections": 15, "source_responses": 94562,
  "total_connections": 21, "total_responses": 131358
}
```

The three supported domain and loss pairs are (3,1), (4,1) and (4,2). Logical bytes, chunk rows and manifest rows are per slot. Connections and response bytes limit one entire repair event, both per original surviving source and in total. These are successful ordered single-request-v1 reads. The limits exclude seed traffic, request bytes, TCP/IP framing and other control traffic. Seed transfers have their own exact derived bounds. The native main DB image has an independent 8 MiB cap per slot. Logical admission does not ensure that the SQLite image, journal, temporary files or underlying disk fit. An observed native error stops the operation. Work with small objects and provide additional disk space.

## Commands

```sh
python3 -B scripts/cell_retention_plan.py catalog.json policy.json
mkdir slots
python3 -B scripts/repair_cell_domains.py catalog.json policy.json --root slots --cell /path/to/trnm-cell --seed-from /path/to/publisher.db
python3 -B scripts/repair_cell_domains.py catalog.json policy.json --root slots --cell /path/to/trnm-cell
```

The planner reports `layout: null` only for an exhaustive infeasibility result within this profile. Unsupported inputs and search sizes raise errors. The recovery tool always recomputes the same layout. Keep the catalog, policy and planner revision fixed. A seed operation requires an empty slot set and a publisher already holding the exact union. A repair invocation identifies absent directories named `slot-0` through `slot-(d-1)`. It verifies every required member on existing slots, transfers each missing group once per destination into fresh staging directories, verifies all staged slots, renames each into place and reopens every required member. A fully present layout only runs verification. No operator-supplied addresses, direct database edits, automatic retries or peer-discovery claims are involved. The tool never deletes existing slots. Replacement is per slot, with no atomic transaction across multiple directories. Partial or unreadable slots, excess losses and interrupted transfers are outside the supported profile.

## Why the bounds hold

Each group consists of one payload of length `n` and the unique manifest wires referencing it. For `m` such wires of total length `w`, their cache cost is `n + w + 32(m+1)` bytes, one chunk row and `m` manifest rows. Each initially empty destination fetches the payload once and reuses it for subsequent distinct contexts. That costs `m+1` connections and `n + w + 9(m+1)` native response bytes. The reader verifies every returned file and compares its counters against each donor's final report.

For a required group with holder set H and lost slots F, exactly the groups with H contained in F have no source. Therefore `f+1` separate complete copies are necessary and sufficient for static recovery under arbitrary loss of up to f slots, assuming functioning original holders, trusted declarations and unconstrained reads. Per-event bandwidth and slot admission add constraints. The search fixes exactly that minimum number of replicas for every group, places each on distinct slots, uses every slot, and forbids any slot from holding all payloads of any one complete version. Equal capacities allow relabeling to fix the first holder set. At most 100,000 remaining assignments are considered. Among feasible layouts it minimizes the descending vector of logical loads lexicographically.

For every nonempty lost subset of size at most f, each lost copy must be restored to a fresh replacement. Total cost is fixed by the missing copies. Depth-first enumeration selects exactly one original surviving source per missing copy and subtracts both limits from that donor's remaining budget. No relaying, coding or splitting of a group is allowed. This covers every assignment under these assumptions. The output is a deterministic plan for this finite model, with no availability guarantee for real independent machines, network delay, future service, or partial loss of individual cache rows. The process grants no selection, custody, payment, execution or rollback authority.
