//! Shared adapter parser and the single process-wide child collector.
#[path = "command_runtime_parse.rs"]
mod command_runtime_parse;

pub(crate) use crate::command_runtime_exec::run_command_with_timeout;
#[cfg(any(all(not(worker_decisions_hia), not(worker_shell_program_hia)), test))]
pub(crate) use command_runtime_parse::is_forbidden_shell_program;
pub(crate) use command_runtime_parse::parse_command_spec;
