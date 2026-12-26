// Exact selected/default classifier bodies generated from the bound main.rs.
use std::path::Path;

fn is_forbidden_shell_program(program: &str) -> bool {
    #[cfg(worker_decisions_hia)]
    {
        let leaf = Path::new(program)
            .file_name()
            .and_then(|v| v.to_str())
            .unwrap_or(program);
        trnm_worker_task_state_boundary::shell_program_leaf::is_forbidden(leaf)
            .expect("selected native Worker shell classifier refused its typed request")
    }
    #[cfg(not(worker_decisions_hia))]
    {
        is_forbidden_shell_program_original(program)
    }
}

#[cfg(any(not(worker_decisions_hia), test))]
fn is_forbidden_shell_program_original(program: &str) -> bool {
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

const SHELL_NAMES: [&str; 11] = [
    "sh",
    "bash",
    "zsh",
    "dash",
    "ksh",
    "csh",
    "tcsh",
    "fish",
    "cmd",
    "powershell",
    "pwsh",
];
