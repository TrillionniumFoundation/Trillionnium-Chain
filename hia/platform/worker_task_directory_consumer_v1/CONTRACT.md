# Worker task-directory HIA consumer v1

This opt-in Linux x86-64 consumer replaces the directory enumeration in the
ordinary Worker `descendant_owner::child_ids` call. It uses the existing
independent `node_directory_names_v1/step.hepta` and Linux syscall transport as
source inputs. It emits its own two-member archive and renames the two exports
to Worker-owned names. No Node aggregate archive, Node18 publication, or
historical product is a build input.

## Preserved business and I/O semantics

The complete source relation is anchored to the genuine commit
`b54245c5628b9dca54714c88c8e605d94c494ccc`. The Cargo feature, build hook,
directory iterator selection, and two new selector tests are finite edits.
The source-transition record reverses all edits to the real Git blobs. The
original child parser adapter, its sixteen scan/data methods, both concrete
error conversion methods, and the old producer/loader remain unchanged.

HIA performs path admission, openat/fstat/getdents64/close selection, bounded
linux_dirent64 parsing, dot-entry exclusion, and cursor advancement. The
original transport handles the real file descriptors. Rust represents the
iterator, byte-valued names, paths, buffers, and io::Error. Entries retain a
shared directory owner so dropping the iterator while an entry remains live
preserves the original DirEntry descriptor lifetime. This local iterator is
used synchronously inside the original Worker scan; it does not introduce a
cross-thread or asynchronous directory API.

The original loop still checks its original deadline for each yielded item,
then propagates the iterator error, checks UTF-8 and u32 task names, reads the
same task children path, and treats only NotFound as task-set change. The
complete children union, UTF-8-before-integer error order, original one-MiB
reader limit, retry classifier, pidfd ownership functions, and all lifecycle
deadlines remain in the original caller. Subreaper setup's separate directory
probe is outside this selection.

Open follows the final directory symlink as std::fs::read_dir does. Names
remain arbitrary Unix bytes. Empty names, inode values and d_type values are
not newly interpreted by the Worker adapter. EOF and read errors are fused;
close occurs once when the final owner is dropped, and interrupted close is
never retried. The retained leaf contract bounds the directory buffer between
32768 and 1048576 bytes.

## Selection and publication

Selection requires both `worker-task-directory-candidate` and
`TRNM_WORKER_TASK_DIRECTORY_PROFILE=selfhost`, on actual native
`x86_64-unknown-linux-gnu` host and target. Missing, unpaired, unsupported, or
noncanonical profiles are errors. Other targets retain the original ordinary
code when this feature is absent.

The new loader checks the complete literal current source roster, physical
file identity, exact modes, full manifest, lowercase complete archive, and
the pinned Rust compiler. It uses the generated typed binding solely for the
whole archive and whole manifest identities. Sources cannot include their own
three outputs. Existing owned OUT_DIR archive bytes must match; a different
cache file is refused.

`publish.build` requires a clean real current commit, freshly emits the two
members, validates the complete original machine text and the sole original
transport relocation, then executes the retained 993 step cases, seven
transport ownership cases, three Rust ABI-wrapper methods, eleven native
filesystem methods, and six Worker adapter/FD comparisons. Every original
oracle assertion remains intact. Its outputs are external until an explicit
finite publication installation; it does not commit or push.

## Child-parser composition

The old child publisher's exact scan hash deliberately rejects the new
directory selector. It is never relaxed or presented as accepting this new
source. The new `coexist` module verifies the real b542 caller and the complete
finite current relation, uses the original callable source emitter, and
renders its existing literal 37-row loader format from actual current bytes.
The new complete source union also covers the directory implementation and
all new guards. The child parser's two outputs and directory's three outputs
remain independent. Inherited b542 products are not current qualification.

`qualify_ordinary` uses the unchanged 2400-second original command runner.
It runs unfiltered default, directory-selected and child+directory all-target
Worker suites, strict Clippy in each configuration, the sixteen original
scan/data obligations, both original conversions in the dual configuration,
and both actual new selector methods. Six complete CLI/test ELF images and
their text sections are retained. It validates complete native machine text,
the actual linked transport call target, real Cargo loader refusal cases and
four profile refusals. Artifact builds retain the original 900-second budget.
Only one same-UID physical Worker qualification runs at a time.

This is not whole-Worker or whole-chain HIA completion, AArch64 qualification,
production activation, or qualification of the independent bounded-read,
subreaper, collector, pipe, pidfd, waitid and group-signal combinations. Those
selectors retain their own source and composition obligations.
