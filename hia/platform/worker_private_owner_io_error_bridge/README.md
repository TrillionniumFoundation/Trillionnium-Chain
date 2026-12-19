# Genuine private-owner I/O error bridge

This prerequisite converts actual complete shared-owner I/O outcomes into the
original concrete Rust error types. It covers the raw manual, typed manual and
automatic entry points through their safe boundary outcomes. The adapter adds
no context: the unchanged original functions propagate these I/O errors with
the question-mark operator, without an additional Anyhow context.

Standard I/O and rustix errors remain different types, even when their errno
and displayed message are identical. The result owns either a std::io::Error
or rustix::io::Errno inside a real anyhow::Error. It survives dropping the
native outcome and making further calls through the shared owner.

No caller path, descriptor, original row, mutable native record, or error text
enters the adapter. All existing owner and Worker sources remain unchanged.
This package does not select ordinary Worker operations.

## Admitted error representations

| Native category and detail | Genuine public construction |
| --- | --- |
| Standard I/O, Linux errno 1 through 4095 | std::io::Error::from_raw_os_error |
| Rustix I/O, Linux errno 1 through 4095 | rustix::io::Errno::from_raw_os_error |
| Standard I/O, 65536 | Write::write_all on an empty mutable slice |
| Standard I/O, 65537 | Read::read_exact on std::io::empty |
| Standard I/O, 65538 | Standard-library path conversion on a fixed impossible NUL path |

The three special errors retain the standard library's real error
representation. Constructing an ErrorKind plus a copied message with
Error::new would produce a different Debug representation and inner error.
The NUL conversion uses a fixed input rejected before the filesystem closure
can execute; it never receives or reopens the original journal path.

Unknown details, allocation errors, clock errors, domain errors, ABI errors,
composition errors and success are refused. The adapter never turns an
unrelated category into an I/O error merely because its detail resembles errno.

## Qualification

Use the exact HIA compiler/toolchain, Rust 1.95, and isolated Cargo environment
required by the private-owner bridge. Put temporary compiler files in a
task-owned home directory. Start without either selected boundary or I/O
qualification profile:

~~~sh
python3 -B -m hia.platform.worker_private_owner_io_error_bridge.qualify \
  --output /absolute/fresh/private-owner-io-evidence \
  --target-dir /absolute/isolated/private-owner-io-target
~~~

The gate rebuilds the current source-bound complete owner package and compares
every current package file, without fixing an earlier manifest schema or a
host-dependent partial-link hash. An actual Rust test image must retain all
eleven complete HIA text bodies, the original section plan and one private
context/cache. Dynamic dependencies must match an unselected Rust image built
from the same locked graph. Every registry input and source interval is checked.

The generated reference contains the three complete original function bodies,
their one LOCAL_OWNER, the original SubmissionRecord derive, templates,
commitment and clock function, without changing any declaration bytes.
Only separate C observation transport and unused observation imports are omitted.

Forty-eight actual original/native pairs cover sixteen filesystem fixtures
through each of the three entry points: regular-file parent conflicts, missing
and looping symlinks, directory leaves, no-follow link failures, overlong
components, NUL in a parent or leaf, an empty path, and raw non-UTF-8 names.
These cases need no fault injection, permission change or ptrace.

Each pair compares the genuine typed errors, Display and Debug (including
alternate forms), complete Anyhow chain, root cause, source and inner error
queries, raw errno, ErrorKind, and actual reference/root downcasts. Observed
backtrace status is retained. Separate whole-error downcasts prove ownership.

Actual directory entries, file bytes, raw names, link targets, mode, link count
and owner/group are compared before and after failure. Independent fixtures
necessarily have different inode numbers and wall-clock metadata timestamps;
those are not presented as equal. The leaf-NUL cases retain the directories
created before the later open failure. Owned descriptor observations and
successful shared-owner followups check the ordinary cleanup path. A distinct
case proves that identical errno and Display do not flatten std and rustix types.

The standard-special test compares the factory with a real empty File's
read_exact, the standard Write::write_all zero-write branch and actual parent
NUL validation. The NUL branch also occurs in the complete-owner matrix.
The native owner's zero-write and truncated-tail syscall branches are not
executed by this gate and are explicitly reported as unqualified here.

Five actual native tests, fifteen copied-status refusal controls, five actual
unrelated-outcome refusals, strict selected Clippy, original source binding,
the exact locked graph and before/after input checks are required. Raw
observations and every command are retained.

## Open obligations

This is normal error-type adaptation, after the native owner has completed its
cleanup. The original Anyhow conversion and error allocation occurred while
different File or mutex guards could still be held. Allocation failure, panic
hooks, unwinding, mutex poisoning, cleanup ordering during such failures,
diagnostic timing and backtrace capture-location equivalence remain open.

The suite exercises ordinary early filesystem failures. It does not qualify
every possible kernel error at every owner syscall, retry the denied inode
observation, or certify the native zero-write/truncated-tail histories. The
standard-special constructors are qualified separately and are labelled as such.

Successful typed and automatic followups establish owner reuse and error
ownership. Their full file observations are retained, but different live clock
timestamps are not asserted equal. This is not clock equivalence.

Other native error categories, source-fence migration, ordinary Worker
selection, whole-Worker retirement and production activation remain separate.
