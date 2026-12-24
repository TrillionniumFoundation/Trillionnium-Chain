# Worker runtime activation

This layer activates the canonical command and transaction-adapter modules in the actual Worker binary. It adds no HIA object and no process policy.

command_runtime re-exports the one root command_runtime_exec collector. There is one descendant owner and one process-wide subreaper OnceLock. The actual transaction entry uses llm_runtime_exec::run_adapter_with_retry_bounded; actual LLM JSON entry and both command parsers reach that same collector.

The existing selected/original retry inner functions, receipt precedence, non-retriable error ordering, LLM response parsing and diagnostic formatting remain byte-identical. The shell policy is Rust in the unselected configuration, the retained leaf HIA classifier in decisions-only, and the separate raw-path HIA classifier in shell-selected configurations.

The formerly inactive ProcCommand::output transaction body had no deadline, aggregate output bound, process-group cleanup or descendant closure. The active module now inherits the existing per-attempt timeout (zero is rejected before spawn), shared 8 MiB stdout-plus-stderr budget, fair bounded drain, original error types, one owned process group and existing cleanup deadline. No retry is added to a syscall. The legacy finite-child behavior is retained as an exact-source test reference; it is not claimed equivalent to these newly enforced bounds.

This module delegates to the actual retained retry state machine instead of activating the older duplicate Rust retry loop. Thus the live Worker's existing prior-receipt precedence and HIA transitions are preserved. llm_runtime_retry.rs, llm_runtime_tx.rs and their old facade remain historical extraction files, not parallel production implementations.

The collector, its four HIA steps/transports, and all ownership checks are unchanged. A test in the existing native group-signal module counts real cleanup calls from both production entry points. The component validation requires fresh complete crate builds in four shell configurations, real entry tests, original collector tests, ordinary binaries and exact loaded native code. This is not full Worker 9/27/36 qualification and does not close a global migration gate.
