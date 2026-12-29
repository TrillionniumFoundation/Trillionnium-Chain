# Worker child-list and Profile source epoch

This package binds the ordinary Worker child-list caller to the complete
current Worker, ARM and Node source domains. It composes the retained
[Profile relation](../executor_profile_source_v1/source-transition.json)
with the finite [caller registry relation](../../../config/hia-migration-worker-children-v1.json).
Both parent commits are real Git objects: Profile publication
`077571a9a85f6ef8901c62e782a8f1ff44a630c3` and ordinary child-list integration
`92bb1ffc7bae2567ec53fc2da89fb618e920a473`.

## Source contract

The [combined relation](source-transition.json) retains the original Profile
reader and all its guards. The migration registry changes one caller list:
the preceding seven callers are followed by fourteen exact ordinary caller
paths. The complete remaining registry object and the HIA component registry
remain unchanged. The fourteen actual caller inputs match their committed
Worker blobs; relative to the Profile parent these comprise ten additions,
three owner changes, and the retained Worker entry point.

The finite registry helper, registry files and checker inputs, and the
preceding Profile publishers and controls are explicit inputs. Each current
file must match its actual committed blob before production or committed
verification. Both source parents must be ancestors of the declared current
HEAD. Source and baseline physical identities must remain unchanged through
each operation.

The C1 execution root is an independent clean worktree at
`bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48`, tree
`7dcbaee45bb3e432ceb4c96816874d952a24fba4`. The relation performs no file
projection and does not change the old source contracts.

## Publications and dependency order

| Module | Native execution host | Native archives | Published files |
| --- | --- | ---: | ---: |
| `publish` | Linux x86-64 | 18 | 56 |
| `arm` | Linux AArch64 | 9 | 30 |
| `node` | Linux x86-64 | 6, with 49 members | 18 |

All three modules provide `verify_existing(root, head, baseline_root)`.
Their normal production entry points are available with
`python3 -B -m hia.platform.worker_proc_children_profile_source_v1.publish`,
and the corresponding `arm` and `node` module names. Use each module's
`--help` output for its exact compiler, toolchain and fixture arguments.

Commit the source relation and finite caller registration first. Refresh
the original current dependency publications, including the ordinary
[child-list consumer](../worker_proc_children_consumer_v1/CONTRACT.md).
Worker and ARM production bind that complete child-list source and its two
outputs. They retain their existing fifty-six and thirty-file output
rosters. Node then requires both complete Worker and ARM publications to be
verified against actual committed sources and outputs.

The original producers execute in genuine C1. Every newly emitted archive is
read back and compared with the retained native bytes. The ARM path invokes
all nine original components through the unchanged component helper and
keeps the complete prior source union. Original command streams and native
receipts remain external, with their actual execution roots and identities.

The new envelope has its own schema and source-transition reference. Typed
Rust bindings preserve the existing constant interfaces, including complete
source extents, modes where required, and hashes. Ack/Log dependencies are
rendered in their original order. The five ordinary Worker I/O loaders
continue checking the complete source list, manifest and native archive.

## Installation and execution acceptance

Normal production supports `install=False`; publication candidates can be
reviewed before installation. Installation uses the unchanged owned output
transaction. Complete candidate readback remains inside that transaction,
and committed-output verification follows an actual Git commit.

The new [ordinary composition](../worker_proc_children_profile_v1/CONTRACT.md)
checks the existing eighteen-archive Worker publication and the separate
child-list archive. The separate archive is not counted as one of the
eighteen carriers.

A source envelope records source and archive binding. Ordinary Worker,
whole-Node, cross-target execution and production activation require their
own complete original or explicitly versioned execution gates. The retained
publication readers and earlier failed observations keep their original
source domains.

The [development plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md)
remains the sole project plan.
