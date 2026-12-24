use anyhow::{anyhow, Result};
use std::path::Path;

#[cfg(any(not(worker_shell_program_hia), test))]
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

pub(crate) fn parse_command_spec(spec: &str) -> Result<(String, Vec<String>)> {
    let tokens = shlex::split(spec).ok_or_else(|| anyhow!("invalid command spec quoting"))?;
    if tokens.is_empty() {
        anyhow::bail!("empty command spec");
    }
    let program = tokens[0].clone();
    #[cfg(not(worker_shell_program_hia))]
    let forbidden = is_forbidden_shell_program(&program);
    #[cfg(worker_shell_program_hia)]
    let forbidden = trnm_worker_task_state_boundary::shell_program::is_forbidden(program.as_bytes())?;
    if forbidden {
        anyhow::bail!("shell interpreter is forbidden in adapter command spec");
    }
    let args = tokens[1..].to_vec();
    Ok((program, args))
}
