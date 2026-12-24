//! Actual adapter entry points, including the old unbounded path as a fixed reference.
use crate::{AdapterErrorKind, RetryPolicy};
use std::{
    fs,
    path::Path,
    time::{Duration, Instant},
};

const PYTHON: &str = "/usr/bin/python3.12";
const LIMIT: usize = 8 * 1024 * 1024;
fn quoted(value: &str) -> String {
    format!("'{}'", value.replace('\'', "'\\''"))
}
fn command(code: &str) -> String {
    format!("{PYTHON} -c {}", quoted(code))
}
fn literal(path: &Path) -> String {
    serde_json::to_string(path.to_str().unwrap()).unwrap()
}
fn read_count(path: &Path) -> u32 {
    fs::read_to_string(path).unwrap().parse().unwrap()
}
fn counter_code(path: &Path, tail: &str) -> String {
    format!("import pathlib,sys,json,time,os\np=pathlib.Path({})\nn=int(p.read_text())+1 if p.exists() else 1\np.write_text(str(n))\n{tail}\n", literal(path))
}
fn assert_gone(tokens: &Path) {
    let rows: Vec<(u32, u64)> = serde_json::from_slice(&fs::read(tokens).unwrap()).unwrap();
    assert!(!rows.is_empty());
    for (pid, started) in rows {
        match fs::read_to_string(format!("/proc/{pid}/stat")) {
            Ok(text) => {
                let suffix = text.rsplit_once(')').unwrap().1;
                let actual: u64 = suffix.split_whitespace().nth(19).unwrap().parse().unwrap();
                assert_ne!(
                    actual, started,
                    "created child or zombie still belongs to this adapter"
                );
            }
            Err(error) => assert_eq!(error.kind(), std::io::ErrorKind::NotFound),
        }
    }
}
fn owned_family(tokens: &Path, marker: &Path, tail: &str) -> String {
    format!(
        r#"import os,time,json
r,w=os.pipe()
child=os.fork()
if child==0:
 os.close(r)
 os.close(1);os.close(2)
 os.write(w,b'x');os.close(w)
 time.sleep(0.7)
 open({},'w').write('escaped')
else:
 os.close(w);os.read(r,1);os.close(r)
 def token(p): return [p,int(open('/proc/%d/stat'%p).read().rsplit(')',1)[1].split()[19])]
 open({},'w').write(json.dumps([token(os.getpid()),token(child)]))
 {}
"#,
        literal(marker),
        literal(tokens),
        tail
    )
}

#[test]
fn shared_parser_preserves_policy_arguments_and_error_order() {
    type Collector =
        fn(&str, &[String], &[String], Duration) -> anyhow::Result<std::process::Output>;
    assert!(
        std::ptr::fn_addr_eq(
            crate::command_runtime::run_command_with_timeout as Collector,
            crate::command_runtime_exec::run_command_with_timeout as Collector,
        ),
        "both frontends must share one collector module"
    );
    for value in [
        "sh",
        "/bin//BASH/./",
        "/tmp/sh/..",
        "python3",
        "é/sh",
        "cmd.exe",
        "x\0/sh",
    ] {
        let expected = crate::is_forbidden_shell_program_original(value);
        assert_eq!(
            crate::llm_runtime_exec::is_forbidden_shell_program(value),
            expected
        );
        assert_eq!(legacy_reference::classify(value), expected);
        assert_eq!(
            crate::command_runtime::is_forbidden_shell_program(value),
            expected
        );
    }
    for spec in [
        "",
        "   ",
        "'",
        "sh '",
        "sh -c ignored",
        "/bin//BASH/./ ignored",
        "python3 'argument value' 'é'",
    ] {
        let expected = legacy_reference::parse_command_spec(spec).map_err(|e| e.to_string());
        assert_eq!(
            crate::parse_command_spec(spec).map_err(|e| e.to_string()),
            expected
        );
        assert_eq!(
            crate::llm_runtime_exec::parse_command_spec(spec).map_err(|e| e.to_string()),
            expected
        );
    }
    let directory = tempfile::tempdir().unwrap();
    let marker = directory.path().join("should-not-exist");
    let bad = format!("sh -c {}", quoted(&format!("touch {}", marker.display())));
    let error = crate::run_adapter_with_retry_bounded(&bad, &[], 2, 0, Duration::ZERO).unwrap_err();
    assert!(error.to_string().contains("shell interpreter is forbidden"));
    assert!(!marker.exists());
}

#[test]
fn transaction_entry_keeps_retry_receipts_arguments_and_terminal_order() {
    let directory = tempfile::tempdir().unwrap();
    let counter = directory.path().join("attempts");
    let code=counter_code(&counter,
        "assert sys.argv[1:]==['base value','tail value','é']\nif n==1:\n print('tx_hash=0123abcd');sys.exit(2)\nsys.exit(0)");
    let cmd = format!("{} {}", command(&code), quoted("base value"));
    let result = crate::run_adapter_with_retry_bounded(
        &cmd,
        &["tail value".into(), "é".into()],
        3,
        0,
        Duration::from_secs(4),
    )
    .unwrap();
    assert!(result.ok && result.terminal);
    assert_eq!(result.rc, crate::RC_OK);
    assert_eq!(result.tx_hash.as_deref(), Some("0123abcd"));
    assert_eq!(read_count(&counter), 2);
    for rc in [9, 10, 11, 2] {
        fs::remove_file(&counter).unwrap();
        let cmd = command(&counter_code(
            &counter,
            &format!("print('tx_hash=abcde123',file=sys.stderr)\nsys.exit({rc})"),
        ));
        let result =
            crate::run_adapter_with_retry_bounded(&cmd, &[], 2, 0, Duration::from_secs(4)).unwrap();
        assert!(!result.ok);
        assert_eq!(result.rc, rc);
        assert_eq!(result.tx_hash.as_deref(), Some("abcde123"));
        assert_eq!(result.terminal, rc != 2);
        assert_eq!(read_count(&counter), if rc == 2 { 3 } else { 1 });
    }
}

#[test]
fn aggregate_budget_and_deadline_replace_unbounded_output() {
    // Exactly the original dormant ProcCommand::output body is used below.
    // Finite, self-created children make its unbounded contract safe to observe.
    fn output_code(total: usize) -> String {
        format!("import os\nfor fd,n in [(1,{}),(2,{})]:\n b=b'x'*n\n while b:\n  used=os.write(fd,b);b=b[used:]\n",LIMIT/2,total-LIMIT/2)
    }
    let exact = command(&output_code(LIMIT));
    let accepted =
        crate::run_adapter_with_retry_bounded(&exact, &[], 0, 0, Duration::from_secs(8)).unwrap();
    assert!(accepted.ok);
    let over = command(&output_code(LIMIT + 1));
    assert!(
        legacy_reference::run_adapter_with_retry(&over, &[], 0, 0)
            .unwrap()
            .ok
    );
    let error = crate::run_adapter_with_retry_bounded(&over, &[], 0, 0, Duration::from_secs(8))
        .unwrap_err();
    assert!(
        error
            .to_string()
            .contains("worker adapter output limit exceeded (8388608 bytes)"),
        "{error}"
    );
    let sleep = command("import time;time.sleep(.25)");
    let before = Instant::now();
    assert!(
        legacy_reference::run_adapter_with_retry(&sleep, &[], 0, 0)
            .unwrap()
            .ok
    );
    assert!(before.elapsed() >= Duration::from_millis(200));
    let error = crate::run_adapter_with_retry_bounded(&sleep, &[], 0, 0, Duration::from_millis(80))
        .unwrap_err();
    assert!(error.to_string().contains("timeout"), "{error}");
    let error =
        crate::run_adapter_with_retry_bounded(&sleep, &[], 0, 0, Duration::ZERO).unwrap_err();
    assert!(error.to_string().contains("must be positive"), "{error}");
}

fn descriptors() -> std::collections::BTreeMap<u32, (String, u64)> {
    let numbers: Vec<u32> = fs::read_dir("/proc/self/fd")
        .unwrap()
        .map(|entry| {
            entry
                .unwrap()
                .file_name()
                .to_str()
                .unwrap()
                .parse()
                .unwrap()
        })
        .collect();
    let mut result = std::collections::BTreeMap::new();
    for number in numbers {
        let target = match fs::read_link(format!("/proc/self/fd/{number}")) {
            Ok(target) => target.to_string_lossy().into_owned(),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
            Err(error) => panic!("{error}"),
        };
        let info = fs::read_to_string(format!("/proc/self/fdinfo/{number}")).unwrap();
        let flags = info
            .lines()
            .find_map(|line| line.strip_prefix("flags:"))
            .unwrap();
        result.insert(
            number,
            (target, u64::from_str_radix(flags.trim(), 8).unwrap()),
        );
    }
    result
}

#[test]
fn both_entry_points_cleanup_owned_families_before_return() {
    let directory = tempfile::tempdir().unwrap();
    let tokens = directory.path().join("tokens.json");
    let marker = directory.path().join("effect");
    let success = command(&owned_family(
        &tokens,
        &marker,
        "print('tx_hash=0123abcd',flush=True)",
    ));
    // wait-timeout 0.2.1 installs one process-wide nonblocking UnixStream pair
    // on its first call. Observe that initialization explicitly, then require
    // exact descriptor identities/flags to remain stable across each owner.
    let initial = descriptors();
    let warmup =
        crate::run_adapter_with_retry_bounded(&command("pass"), &[], 0, 0, Duration::from_secs(4))
            .unwrap();
    assert!(warmup.ok);
    let before = descriptors();
    for (fd, value) in &initial {
        assert_eq!(before.get(fd), Some(value));
    }
    let added: Vec<_> = before
        .iter()
        .filter(|(fd, _)| !initial.contains_key(fd))
        .collect();
    assert_eq!(
        added.len(),
        2,
        "only the original wait-timeout notification pair persists"
    );
    for (_, (target, flags)) in &added {
        assert!(target.starts_with("socket:["), "{target}");
        assert_ne!(
            *flags & 0o4000,
            0,
            "notification sockets remain nonblocking"
        );
        assert_ne!(
            *flags & 0o2000000,
            0,
            "notification sockets remain close-on-exec"
        );
    }
    println!("original_wait_timeout_initialization={added:?}");

    let result =
        crate::run_adapter_with_retry_bounded(&success, &[], 0, 0, Duration::from_secs(4)).unwrap();
    assert!(result.ok);
    assert_gone(&tokens);
    let json = command(&owned_family(
        &tokens,
        &marker,
        r#"print('{"output_text":"bounded"}',flush=True)"#,
    ));
    let response = crate::run_llm_adapter_once(
        &json,
        "",
        Duration::from_secs(4),
        &crate::proof_adapter::StandardProofAdapter,
    )
    .unwrap();
    assert_eq!(response.output_text, "bounded");
    assert_gone(&tokens);
    let stalled = command(&owned_family(&tokens, &marker, "time.sleep(30)"));
    let started = Instant::now();
    let error =
        crate::run_adapter_with_retry_bounded(&stalled, &[], 0, 0, Duration::from_millis(200))
            .unwrap_err();
    assert!(error.to_string().contains("timeout"), "{error}");
    assert!(started.elapsed() < Duration::from_secs(2));
    assert_gone(&tokens);
    assert_eq!(
        descriptors(),
        before,
        "adapter calls must release every owned descriptor"
    );
    std::thread::sleep(Duration::from_millis(800));
    assert!(
        !marker.exists(),
        "owned descendant performed a delayed side effect after return"
    );
}

#[test]
fn llm_error_classes_retry_counts_and_deadlines_remain_exact() {
    let adapter = crate::proof_adapter::StandardProofAdapter;
    for (cmd, prefix) in [
        ("'", "invalid llm adapter command:"),
        ("sh ignored", "invalid llm adapter command:"),
    ] {
        let error = crate::run_llm_adapter_once(cmd, "", Duration::ZERO, &adapter).unwrap_err();
        assert_eq!(error.kind, AdapterErrorKind::NonRetriable);
        assert!(error.context.starts_with(prefix));
    }
    let error = crate::run_llm_adapter_once(
        "/path/that/does/not/exist",
        "",
        Duration::from_secs(4),
        &adapter,
    )
    .unwrap_err();
    assert_eq!(error.kind, AdapterErrorKind::Retriable);
    let directory = tempfile::tempdir().unwrap();
    let counter = directory.path().join("attempts");
    for (body, kind, prefix, count) in [
        (
            "print('not-json')",
            AdapterErrorKind::NonRetriable,
            "llm adapter invalid payload:",
            1,
        ),
        (
            "print('retained error',file=sys.stderr);sys.exit(7)",
            AdapterErrorKind::Retriable,
            "llm adapter failed rc=Some(7)",
            3,
        ),
        (
            "time.sleep(30)",
            AdapterErrorKind::Retriable,
            "llm adapter timeout",
            3,
        ),
    ] {
        if counter.exists() {
            fs::remove_file(&counter).unwrap();
        }
        let cmd = command(&counter_code(&counter, body));
        let before = Instant::now();
        let result = crate::run_llm_adapter_with_retry(
            &cmd,
            "",
            RetryPolicy {
                max_retries: 2,
                backoff_ms: 0,
            },
            Duration::from_millis(150),
            &adapter,
        )
        .unwrap_err();
        assert_eq!(result.kind, kind);
        assert!(result.context.starts_with(prefix), "{result:?}");
        assert_eq!(read_count(&counter), count);
        assert!(before.elapsed() < Duration::from_secs(5));
    }
    let code = format!(
        "import os\nb=b'x'*{}\nwhile b:\n n=os.write(1,b);b=b[n:]",
        LIMIT + 1
    );
    let error = crate::run_llm_adapter_once(&command(&code), "", Duration::from_secs(8), &adapter)
        .unwrap_err();
    assert_eq!(error.kind, AdapterErrorKind::Retriable);
    assert!(error
        .context
        .contains("worker adapter output limit exceeded"));
}

mod legacy_reference {
    use crate::{
        backoff_delay_ms, is_deterministic_rejection, parse_tx_hash, AdapterExecResult, RC_OK,
    };
    use anyhow::{anyhow, Result};
    use std::{path::Path, process::Command as ProcCommand, thread, time::Duration};
    fn is_forbidden_shell_program(program: &str) -> bool {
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
        let forbidden =
            trnm_worker_task_state_boundary::shell_program_path::is_forbidden(program.as_bytes())?;
        if forbidden {
            anyhow::bail!("shell interpreter is forbidden in adapter command spec");
        }
        let args = tokens[1..].to_vec();
        Ok((program, args))
    }

    pub(crate) fn run_adapter_with_retry(
        adapter_cmd: &str,
        action_args: &[String],
        max_retries: u32,
        backoff_ms: u64,
    ) -> Result<AdapterExecResult> {
        let (program, base_args) = parse_command_spec(adapter_cmd)?;
        let mut last_rc = 1;
        let mut last_tx_hash: Option<String> = None;

        for attempt in 0..=max_retries {
            let out = ProcCommand::new(&program)
                .args(&base_args)
                .args(action_args)
                .output()?;
            let rc = out.status.code().unwrap_or(1);
            let stdout = String::from_utf8_lossy(&out.stdout);
            let stderr = String::from_utf8_lossy(&out.stderr);
            let tx_hash = parse_tx_hash(&stdout).or_else(|| parse_tx_hash(&stderr));

            if out.status.success() {
                return Ok(AdapterExecResult {
                    ok: true,
                    rc: RC_OK,
                    tx_hash,
                    terminal: true,
                });
            }

            last_rc = rc;
            if tx_hash.is_some() {
                last_tx_hash = tx_hash;
            }

            if is_deterministic_rejection(rc) {
                return Ok(AdapterExecResult {
                    ok: false,
                    rc,
                    tx_hash: last_tx_hash,
                    terminal: true,
                });
            }

            if attempt < max_retries {
                thread::sleep(Duration::from_millis(backoff_delay_ms(backoff_ms, attempt)));
            }
        }

        Ok(AdapterExecResult {
            ok: false,
            rc: last_rc,
            tx_hash: last_tx_hash,
            terminal: false,
        })
    }

    pub(super) fn classify(program: &str) -> bool {
        is_forbidden_shell_program(program)
    }
}
