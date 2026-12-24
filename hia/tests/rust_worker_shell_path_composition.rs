//! Four-profile coexistence checks. These tests classify text and never execute a shell.
use anyhow::{anyhow, Result};

fn original_parse(spec: &str) -> Result<(String, Vec<String>)> {
    let tokens = shlex::split(spec).ok_or_else(|| anyhow!("invalid command spec quoting"))?;
    if tokens.is_empty() {
        anyhow::bail!("empty command spec");
    }
    let program = tokens[0].clone();
    if super::is_forbidden_shell_program_original(&program) {
        anyhow::bail!("shell interpreter is forbidden in adapter command spec");
    }
    let args = tokens[1..].to_vec();
    Ok((program, args))
}

fn programs() -> Vec<String> {
    let mut rows = [
        "",
        "/",
        "//",
        ".",
        "./",
        "..",
        "../",
        "/sh/..",
        "/sh/../",
        "/sh/./..",
        "a/../sh",
        "/a//sh/./",
        "\\sh",
        "x.sh",
        "fishy",
        "cmd.exe",
        "pwsh.exe",
        "sh\0",
        "x\0/sh",
        "é/sh",
        "ésh",
        "Ksh",
        "ß",
        "😀",
        "path with spaces/sh",
        "a\n/sh",
        "a\t/bash",
        "a\r/zsh",
        "a/././bash///",
    ]
    .into_iter()
    .map(str::to_owned)
    .collect::<Vec<_>>();
    for shell in [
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
    ] {
        for name in [shell.to_owned(), shell.to_ascii_uppercase()] {
            for prefix in ["", "./", "/usr/bin/", "a//", "é/../", "a\0/"] {
                for suffix in ["", "/", "///", "/.", "/././", "/..", ".exe", "x"] {
                    rows.push(format!("{prefix}{name}{suffix}"));
                }
            }
        }
    }
    rows
}

#[test]
fn lexical_contracts_preserve_original_policy_and_borrowed_inputs() {
    for program in programs() {
        let before = program.as_bytes().to_vec();
        let expected = super::is_forbidden_shell_program_original(&program);
        assert_eq!(
            super::is_forbidden_shell_program(&program),
            expected,
            "{program:?}"
        );
        #[cfg(worker_decisions_hia)]
        {
            let leaf = std::path::Path::new(&program)
                .file_name()
                .and_then(|value| value.to_str())
                .unwrap_or(&program);
            assert_eq!(
                trnm_worker_task_state_boundary::shell_program::is_forbidden(leaf).unwrap(),
                expected,
                "retained leaf: {program:?}"
            );
        }
        #[cfg(worker_shell_program_hia)]
        assert_eq!(
            trnm_worker_task_state_boundary::shell_program_path::is_forbidden(program.as_bytes())
                .unwrap(),
            expected,
            "raw path: {program:?}"
        );
        assert_eq!(program.as_bytes(), before);
    }
}

#[test]
fn command_spec_preserves_exact_results_arguments_and_error_order() {
    let mut specs = vec![
        "".to_owned(),
        "   ".to_owned(),
        "'".to_owned(),
        "\"".to_owned(),
        "sh '".to_owned(),
        "echo '".to_owned(),
        "sh -c echo".to_owned(),
        "echo 'argument value' tail".to_owned(),
    ];
    for program in programs() {
        let quoted = program.replace('\'', "'\\''");
        specs.push(format!("'{quoted}' 'argument value' tail"));
    }
    for spec in specs {
        let expected = original_parse(&spec).map_err(|error| error.to_string());
        let actual = super::parse_command_spec(&spec).map_err(|error| error.to_string());
        assert_eq!(actual, expected, "{spec:?}");
    }
}

#[test]
fn long_and_non_ascii_inputs_keep_complete_path_semantics() {
    let prefix = "é/😀/a/".repeat(16384);
    for tail in [
        "sh",
        "SH/./",
        "powershell",
        "pwsh/..",
        "not-shell",
        "x\0/sh",
    ] {
        let program = format!("{prefix}{tail}");
        let expected = super::is_forbidden_shell_program_original(&program);
        assert_eq!(super::is_forbidden_shell_program(&program), expected);
        #[cfg(worker_shell_program_hia)]
        assert_eq!(
            trnm_worker_task_state_boundary::shell_program_path::is_forbidden(program.as_bytes())
                .unwrap(),
            expected
        );
        let spec = format!("'{program}' argument");
        assert_eq!(
            super::parse_command_spec(&spec).map_err(|error| error.to_string()),
            original_parse(&spec).map_err(|error| error.to_string())
        );
    }
}
