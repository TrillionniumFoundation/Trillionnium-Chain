//! The production transaction adapter uses the same bounded collector as LLM calls.
//! Retry decisions remain in the existing selected/original Worker state machine.
pub(crate) use crate::command_runtime::{parse_command_spec, run_command_with_timeout};
use crate::{run_adapter_with_retry_inner, AdapterExecResult};
use anyhow::Result;
#[cfg(test)]
use std::path::Path;
use std::{thread, time::Duration};

// Retained exact lexical reference for the original-source witness.
#[cfg(test)]
pub(crate) fn is_forbidden_shell_program(program: &str) -> bool {
    let leaf = Path::new(program)
        .file_name()
        .and_then(|v| v.to_str())
        .unwrap_or(program)
        .to_ascii_lowercase();
    matches!(
        leaf.as_str(),
        "sh" | "bash"
            | "zsh"
            | "dash"
            | "ksh"
            | "csh"
            | "tcsh"
            | "fish"
            | "cmd"
            | "powershell"
            | "pwsh"
    )
}

#[cfg(test)]
pub(crate) fn run_adapter_with_retry(
    adapter_cmd: &str,
    action_args: &[String],
    max_retries: u32,
    backoff_ms: u64,
) -> Result<AdapterExecResult> {
    run_adapter_with_retry_bounded(
        adapter_cmd,
        action_args,
        max_retries,
        backoff_ms,
        Duration::from_millis(crate::resolve_tx_adapter_timeout_ms()),
    )
}

pub(crate) fn run_adapter_with_retry_bounded(
    adapter_cmd: &str,
    action_args: &[String],
    max_retries: u32,
    backoff_ms: u64,
    timeout: Duration,
) -> Result<AdapterExecResult> {
    let (program, base_args) = parse_command_spec(adapter_cmd)?;
    run_adapter_with_retry_inner(
        max_retries,
        backoff_ms,
        || run_command_with_timeout(&program, &base_args, action_args, timeout),
        thread::sleep,
    )
}
