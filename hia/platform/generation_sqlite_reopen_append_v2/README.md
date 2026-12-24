# Native cold readback after checked SQLite append (M12)

The fenced native physical CAS is unchanged through the write transaction.
The checked writer CLOSE response no longer publishes success. Instead HIA
opens a fresh read-only, no-follow SQLite connection on the same retained path.
The private fixture carrier ensures the write connection and all capabilities
have closed, then supplies a new provider owner for the second open.

HIA uses the retained native metadata observation's read transaction and
exact schema checks. It compares journal identity, configuration, committed
sequence and committed root to the native operands of the preceding write.
Success appears only after the second real CLOSE and exact comparison.
A changed or unobserved head after commit does not undo the durable write and
must not be treated as permission to retry. The cold readback observes a
point-in-time head, not continuing exclusivity, recovery authority, security
against path replacement, or production integration.

Both pinned HIA emitters compare with the unchanged Rust cold owner and real
TaskKernel provider. Controls cover cuts before and after commit, physical
writer close, fresh open and final close before publication, as well as a
controlled separate transaction that changes the candidate head after writer
close. An otherwise valid rewind, changed root, and changed configuration
reach the second close but publish no success. A changed journal identity
refuses during the observed journal read.
