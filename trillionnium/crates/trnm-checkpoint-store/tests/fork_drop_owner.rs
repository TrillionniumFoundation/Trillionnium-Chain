//! Single-threaded process control for inherited authority destruction.
//!
//! Cargo runs this harness-free executable separately from parallel libtest
//! workers. The child exits with _exit so it cannot remove the parent's TempDir.

#[cfg(unix)]
fn main() {
    use std::{
        fs, io,
        os::unix::fs::PermissionsExt,
        thread,
        time::{Duration, Instant},
    };
    use trnm_checkpoint_store::{
        ExternalCheckpointAuthorityErrorV2, ExternalCheckpointAuthorityV2,
    };

    let directory = tempfile::tempdir().unwrap();
    fs::set_permissions(directory.path(), fs::Permissions::from_mode(0o700)).unwrap();
    let log = fs::canonicalize(directory.path())
        .unwrap()
        .join("checkpoint.log");
    let authority = ExternalCheckpointAuthorityV2::register_new(&log).unwrap();

    // SAFETY: This harness-free executable creates no threads before fork.
    // No other Rust worker or allocator operation can be active in the parent.
    let child = unsafe { libc::fork() };
    assert!(child >= 0, "fork failed: {}", io::Error::last_os_error());
    if child == 0 {
        drop(authority);
        let contender = ExternalCheckpointAuthorityV2::open(&log);
        let excluded = matches!(
            &contender,
            Err(ExternalCheckpointAuthorityErrorV2::Io {
                stage: "lock authority namespace",
                source,
            }) if source.kind() == io::ErrorKind::WouldBlock
        );
        if !excluded {
            eprintln!(
                "forked child Drop released or obscured the live parent's lock: {:?}",
                contender.as_ref().err(),
            );
        }
        // SAFETY: Exit this forked child without unwinding or destroying the
        // inherited TempDir. All checks above ran in the single-threaded copy.
        unsafe { libc::_exit(if excluded { 0 } else { 1 }) };
    }

    let deadline = Instant::now() + Duration::from_secs(5);
    let mut status = 0;
    loop {
        // SAFETY: child is the positive PID returned by fork; status is valid.
        let waited = unsafe { libc::waitpid(child, &mut status, libc::WNOHANG) };
        if waited == child {
            break;
        }
        if waited < 0 {
            let error = io::Error::last_os_error();
            assert_eq!(error.kind(), io::ErrorKind::Interrupted, "waitpid: {error}");
        }
        if Instant::now() >= deadline {
            // SAFETY: The unreaped positive child PID is still ours. Terminate
            // and reap it before failing this bounded test.
            unsafe {
                libc::kill(child, libc::SIGKILL);
                libc::waitpid(child, &mut status, 0);
            }
            panic!("forked owner-drop probe exceeded its five-second deadline");
        }
        thread::sleep(Duration::from_millis(1));
    }
    assert!(
        libc::WIFEXITED(status),
        "forked probe did not exit normally"
    );
    assert_eq!(
        libc::WEXITSTATUS(status),
        0,
        "forked probe rejected ownership"
    );
    authority
        .journal_checkpoint_v1()
        .expect("the parent authority must remain valid after its child drops");
    drop(authority);
    ExternalCheckpointAuthorityV2::open(&log)
        .expect("the namespace must reopen after the acquiring parent drops");
    println!("fork_drop_owner: PASS (child Drop preserved the live parent owner)");
}

#[cfg(not(unix))]
fn main() {
    eprintln!("fork_drop_owner: NOT_RUN (requires Unix fork and checkpoint authority)");
}
