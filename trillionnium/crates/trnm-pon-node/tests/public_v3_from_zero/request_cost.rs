//! Bounded diagnostics around one existing inline synchronous replay call.
//! Reuses the harness process CPU clock; no counter is allocated to a request.
use serde::Serialize;
use std::{
    marker::PhantomData,
    rc::Rc,
    thread::{self, ThreadId},
    time::Instant,
};

#[derive(Clone, Copy, Debug, Serialize)]
pub(super) struct ReadBracketV1 {
    pub started_ns: Option<u64>,
    pub ended_ns: Option<u64>,
}
#[derive(Clone, Copy, Debug, Serialize)]
pub(super) struct ClosedWindowV1 {
    pub started_ns: Option<u64>,
    pub ended_ns: Option<u64>,
}
#[derive(Clone, Debug, Serialize)]
pub(super) struct ProcessSampleV1 {
    pub bracket: ReadBracketV1,
    pub process_id: u32,
    pub counter_ns: Option<u64>,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
struct ReadFailure {
    code: &'static str,
    os_error: Option<i32>,
}
impl ReadFailure {
    fn input(code: &'static str) -> Self {
        Self {
            code,
            os_error: None,
        }
    }
    #[cfg(target_os = "linux")]
    fn io(code: &'static str, error: std::io::Error) -> Self {
        Self {
            code,
            os_error: error.raw_os_error(),
        }
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
struct LinuxThreadIdentityV1 {
    process_id: u32,
    os_tid: u32,
    task_starttime_ticks: u64,
    pid_namespace_device: u64,
    pid_namespace_inode: u64,
}
#[derive(Clone, Debug, Serialize)]
struct ThreadEndpointV1 {
    bracket: ReadBracketV1,
    #[serde(skip)]
    rust_thread: ThreadId,
    rust_thread_debug: String,
    linux_identity: Option<LinuxThreadIdentityV1>,
    error: Option<ReadFailure>,
}
#[derive(Debug, Serialize)]
pub(super) struct RequestCostV1 {
    schema: &'static str,
    clock_scope: &'static str,
    counter_scope: &'static str,
    target: ClosedWindowV1,
    before: ProcessSampleV1,
    after: ProcessSampleV1,
    process_cpu_counter_window_upper_bound_ns: Option<u64>,
    upper_bound_error: Option<&'static str>,
    thread_before: ThreadEndpointV1,
    thread_after: ThreadEndpointV1,
    thread_endpoint_state: &'static str,
    continuous_tid_or_cgroup_residency_proven: bool,
    exact_request_cpu_ns: Option<u64>,
    physical_cpu_upper_bound_ns: Option<u64>,
    attribution_state: &'static str,
    child_or_deferred_work_coverage_claimed: bool,
    business_acceptance_authority: bool,
}

// This witness belongs to a live synchronous Rust stack, not endpoint data.
// It does not prove cgroup residency or ownership of spawned work.
struct InlineScope {
    process_id: u32,
    rust_thread: ThreadId,
    _not_send_or_sync: PhantomData<Rc<()>>,
}
impl InlineScope {
    fn new() -> Self {
        Self {
            process_id: std::process::id(),
            rust_thread: thread::current().id(),
            _not_send_or_sync: PhantomData,
        }
    }
    fn still_local(&self) -> bool {
        self.process_id == std::process::id() && self.rust_thread == thread::current().id()
    }
}
fn stamp(epoch: Instant) -> Option<u64> {
    Instant::now()
        .checked_duration_since(epoch)
        .and_then(|value| u64::try_from(value.as_nanos()).ok())
}
fn process_sample(epoch: Instant) -> ProcessSampleV1 {
    let started_ns = stamp(epoch);
    let process_id = std::process::id();
    let counter_ns = super::process_cpu_ns();
    let ended_ns = stamp(epoch);
    ProcessSampleV1 {
        bracket: ReadBracketV1 {
            started_ns,
            ended_ns,
        },
        process_id,
        counter_ns,
    }
}
fn counter_upper_bound(
    target: ClosedWindowV1,
    before: &ProcessSampleV1,
    after: &ProcessSampleV1,
    live_scope_local: bool,
) -> Result<u64, &'static str> {
    if !live_scope_local || before.process_id != after.process_id {
        return Err("process_or_inline_scope_identity_changed");
    }
    let s = target.started_ns.ok_or("target_clock_missing")?;
    let e = target.ended_ns.ok_or("target_clock_missing")?;
    let b0 = before.bracket.started_ns.ok_or("sample_clock_missing")?;
    let b1 = before.bracket.ended_ns.ok_or("sample_clock_missing")?;
    let a0 = after.bracket.started_ns.ok_or("sample_clock_missing")?;
    let a1 = after.bracket.ended_ns.ok_or("sample_clock_missing")?;
    if !(b0 <= b1 && b1 <= s && s <= e && e <= a0 && a0 <= a1) {
        return Err("samples_do_not_enclose_target_window");
    }
    let first = before.counter_ns.ok_or("process_cpu_clock_unavailable")?;
    let last = after.counter_ns.ok_or("process_cpu_clock_unavailable")?;
    last.checked_sub(first).ok_or("process_cpu_counter_rewind")
}
fn positive_u32(raw: &str) -> Result<u32, ReadFailure> {
    if raw.is_empty() || !raw.bytes().all(|b| b.is_ascii_digit()) {
        return Err(ReadFailure::input("invalid_proc_identifier"));
    }
    raw.parse::<u32>()
        .ok()
        .filter(|value| *value != 0)
        .ok_or(ReadFailure::input("invalid_proc_identifier"))
}
fn parse_thread_link(text: &str, process_id: u32) -> Result<u32, ReadFailure> {
    if text.len() > 128 {
        return Err(ReadFailure::input("thread_link_too_large"));
    }
    let mut words = text.split('/');
    let pid = positive_u32(
        words
            .next()
            .ok_or(ReadFailure::input("thread_link_shape"))?,
    )?;
    if words.next() != Some("task") {
        return Err(ReadFailure::input("thread_link_shape"));
    }
    let tid = positive_u32(
        words
            .next()
            .ok_or(ReadFailure::input("thread_link_shape"))?,
    )?;
    if words.next().is_some() || pid != process_id {
        return Err(ReadFailure::input("thread_link_process_mismatch"));
    }
    Ok(tid)
}
fn parse_starttime(text: &str, os_tid: u32) -> Result<u64, ReadFailure> {
    if text.len() > 4096 {
        return Err(ReadFailure::input("task_stat_too_large"));
    }
    let open = text
        .find(" (")
        .ok_or(ReadFailure::input("task_stat_shape"))?;
    let close = text
        .rfind(") ")
        .ok_or(ReadFailure::input("task_stat_shape"))?;
    if close <= open || positive_u32(&text[..open])? != os_tid {
        return Err(ReadFailure::input("task_stat_identity_mismatch"));
    }
    // Suffix starts at field 3 (state); starttime is field 22, index 19.
    let raw = text[close + 2..]
        .split_ascii_whitespace()
        .nth(19)
        .ok_or(ReadFailure::input("task_starttime_missing"))?;
    if !raw.bytes().all(|b| b.is_ascii_digit()) {
        return Err(ReadFailure::input("task_starttime_invalid"));
    }
    raw.parse::<u64>()
        .map_err(|_| ReadFailure::input("task_starttime_overflow"))
}
#[cfg(target_os = "linux")]
fn linux_thread_identity() -> Result<LinuxThreadIdentityV1, ReadFailure> {
    use std::{fs, io::Read, os::unix::fs::MetadataExt};
    let process_id = std::process::id();
    let link = fs::read_link("/proc/thread-self")
        .map_err(|error| ReadFailure::io("thread_self_read_failed", error))?;
    let text = link
        .to_str()
        .ok_or(ReadFailure::input("thread_link_not_utf8"))?;
    let os_tid = parse_thread_link(text, process_id)?;
    let file = fs::File::open("/proc/thread-self/stat")
        .map_err(|error| ReadFailure::io("task_stat_open_failed", error))?;
    let mut bytes = Vec::with_capacity(4097);
    file.take(4097)
        .read_to_end(&mut bytes)
        .map_err(|error| ReadFailure::io("task_stat_read_failed", error))?;
    let text = std::str::from_utf8(&bytes).map_err(|_| ReadFailure::input("task_stat_not_utf8"))?;
    let task_starttime_ticks = parse_starttime(text, os_tid)?;
    let namespace = fs::metadata("/proc/thread-self/ns/pid")
        .map_err(|error| ReadFailure::io("pid_namespace_unavailable", error))?;
    Ok(LinuxThreadIdentityV1 {
        process_id,
        os_tid,
        task_starttime_ticks,
        pid_namespace_device: namespace.dev(),
        pid_namespace_inode: namespace.ino(),
    })
}
#[cfg(not(target_os = "linux"))]
fn linux_thread_identity() -> Result<LinuxThreadIdentityV1, ReadFailure> {
    Err(ReadFailure::input("linux_thread_identity_unsupported"))
}
fn thread_endpoint(epoch: Instant) -> ThreadEndpointV1 {
    let started_ns = stamp(epoch);
    let rust_thread = thread::current().id();
    let rust_thread_debug = format!("{rust_thread:?}");
    let (linux_identity, error) = match linux_thread_identity() {
        Ok(identity) => (Some(identity), None),
        Err(error) => (None, Some(error)),
    };
    let ended_ns = stamp(epoch);
    ThreadEndpointV1 {
        bracket: ReadBracketV1 {
            started_ns,
            ended_ns,
        },
        rust_thread,
        rust_thread_debug,
        linux_identity,
        error,
    }
}
fn endpoint_state(before: &ThreadEndpointV1, after: &ThreadEndpointV1) -> &'static str {
    match (before.linux_identity, after.linux_identity) {
        (Some(left), Some(right)) if left == right && before.rust_thread == after.rust_thread => {
            "matching_endpoints_only"
        }
        (Some(_), Some(_)) => "changed_or_reused_endpoint_identity",
        _ => "endpoint_identity_unavailable",
    }
}

/// Executes exactly the supplied inline action once. Sampling errors are data;
/// they do not replace the action's return value or catch/turn a panic into Ok.
/// An unwind yields no completed report and must remain a failed outer test.
pub(super) fn observe_sync<T>(epoch: Instant, action: impl FnOnce() -> T) -> (T, RequestCostV1) {
    let scope = InlineScope::new();
    let thread_before = thread_endpoint(epoch);
    let before = process_sample(epoch);
    let started_ns = stamp(epoch);
    let value = action();
    let ended_ns = stamp(epoch);
    let after = process_sample(epoch);
    let thread_after = thread_endpoint(epoch);
    let target = ClosedWindowV1 {
        started_ns,
        ended_ns,
    };
    let (upper, upper_bound_error) =
        match counter_upper_bound(target, &before, &after, scope.still_local()) {
            Ok(value) => (Some(value), None),
            Err(error) => (None, Some(error)),
        };
    let thread_endpoint_state = endpoint_state(&thread_before, &thread_after);
    (value, RequestCostV1 {
        schema: "pon-sync-replay-counter-window-v1",
        clock_scope: "caller-supplied harness Instant epoch; local process only",
        counter_scope: "CLOCK_PROCESS_CPUTIME_ID cumulative reported counter of all threads in this same process; a containing interval bounds its increment during the inline target window; unrelated concurrent work and sampler overhead may be included; no coverage of child processes or target-derived work after this window is claimed; other same-process deferred work inside this window may be included without attribution; clock quantization is not a physical CPU error bound",
        target, before, after,
        process_cpu_counter_window_upper_bound_ns: upper,
        upper_bound_error,
        thread_before, thread_after, thread_endpoint_state,
        continuous_tid_or_cgroup_residency_proven: false,
        exact_request_cpu_ns: None,
        physical_cpu_upper_bound_ns: None,
        attribution_state: "unknown_request_ownership_not_established",
        child_or_deferred_work_coverage_claimed: false,
        business_acceptance_authority: false,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::Cell;

    fn sample(start: u64, end: u64, value: Option<u64>) -> ProcessSampleV1 {
        ProcessSampleV1 {
            bracket: ReadBracketV1 {
                started_ns: Some(start),
                ended_ns: Some(end),
            },
            process_id: 7,
            counter_ns: value,
        }
    }
    fn target() -> ClosedWindowV1 {
        ClosedWindowV1 {
            started_ns: Some(20),
            ended_ns: Some(80),
        }
    }
    fn stat(tid: u32, start_ticks: &str) -> String {
        let mut fields = vec!["S".to_owned()];
        fields.extend((4..=21).map(|_| "0".to_owned()));
        fields.push(start_ticks.to_owned());
        format!("{tid} (name with ) parentheses) {}\n", fields.join(" "))
    }
    fn endpoint(identity: Option<LinuxThreadIdentityV1>) -> ThreadEndpointV1 {
        ThreadEndpointV1 {
            bracket: ReadBracketV1 {
                started_ns: Some(0),
                ended_ns: Some(1),
            },
            rust_thread: thread::current().id(),
            rust_thread_debug: "opaque-rust-instance".into(),
            linux_identity: identity,
            error: None,
        }
    }

    #[test]
    fn enclosing_counter_reads_bound_only_the_reported_process_increment() {
        let before = sample(10, 15, Some(40));
        let after = sample(90, 95, Some(140));
        assert_eq!(
            counter_upper_bound(target(), &before, &after, true),
            Ok(100)
        );
    }

    #[test]
    fn incomplete_inside_and_reversed_sample_brackets_do_not_become_zero() {
        let mut missing = sample(10, 15, Some(40));
        missing.bracket.ended_ns = None;
        for before in [missing, sample(10, 25, Some(40)), sample(15, 10, Some(40))] {
            assert!(
                counter_upper_bound(target(), &before, &sample(90, 95, Some(140)), true).is_err()
            );
        }
        for after in [sample(75, 90, Some(140)), sample(95, 90, Some(140))] {
            assert!(
                counter_upper_bound(target(), &sample(10, 15, Some(40)), &after, true).is_err()
            );
        }
    }

    #[test]
    fn unavailable_rewound_or_different_process_counter_is_unknown() {
        let before = sample(10, 15, Some(40));
        for after in [sample(90, 95, None), sample(90, 95, Some(39))] {
            assert!(counter_upper_bound(target(), &before, &after, true).is_err());
        }
        let mut other = sample(90, 95, Some(140));
        other.process_id = 8;
        assert!(counter_upper_bound(target(), &before, &other, true).is_err());
        assert!(counter_upper_bound(target(), &before, &sample(90, 95, Some(140)), false).is_err());
        let absent = sample(10, 15, None);
        assert!(counter_upper_bound(target(), &absent, &sample(90, 95, Some(140)), true).is_err());
    }

    #[test]
    fn thread_link_is_real_pid_task_tid_shape_not_a_rust_thread_id() {
        assert_eq!(parse_thread_link("7/task/19", 7), Ok(19));
        for raw in [
            "ThreadId(19)",
            "7/19",
            "8/task/19",
            "7/task/0",
            "7/task/-1",
            "7/task/19/more",
            "/7/task/19",
        ] {
            assert!(parse_thread_link(raw, 7).is_err());
        }
        assert!(parse_thread_link(&"1".repeat(129), 7).is_err());
    }

    #[test]
    fn task_starttime_handles_parenthesized_comm_and_rejects_mismatch() {
        assert_eq!(parse_starttime(&stat(19, "991"), 19), Ok(991));
        assert!(parse_starttime(&stat(20, "991"), 19).is_err());
        for ticks in ["-1", "x", "18446744073709551616"] {
            assert!(parse_starttime(&stat(19, ticks), 19).is_err());
        }
        assert!(parse_starttime("19 (short) S 0", 19).is_err());
        assert!(parse_starttime(&"x".repeat(4097), 19).is_err());
    }

    #[test]
    fn equal_endpoints_are_only_endpoint_evidence_and_reuse_is_distinct() {
        let identity = LinuxThreadIdentityV1 {
            process_id: 7,
            os_tid: 19,
            task_starttime_ticks: 991,
            pid_namespace_device: 1,
            pid_namespace_inode: 2,
        };
        assert_eq!(
            endpoint_state(&endpoint(Some(identity)), &endpoint(Some(identity))),
            "matching_endpoints_only"
        );
        let mut reused = identity;
        reused.task_starttime_ticks += 1;
        assert_eq!(
            endpoint_state(&endpoint(Some(identity)), &endpoint(Some(reused))),
            "changed_or_reused_endpoint_identity"
        );
        let mut other_namespace = identity;
        other_namespace.pid_namespace_inode += 1;
        assert_eq!(
            endpoint_state(&endpoint(Some(identity)), &endpoint(Some(other_namespace))),
            "changed_or_reused_endpoint_identity"
        );
        let mut another_rust_thread = endpoint(Some(identity));
        another_rust_thread.rust_thread = thread::spawn(|| thread::current().id()).join().unwrap();
        // The display label is deliberately equal: it is not the identity.
        assert_eq!(
            endpoint_state(&endpoint(Some(identity)), &another_rust_thread),
            "changed_or_reused_endpoint_identity"
        );
        assert_eq!(
            endpoint_state(&endpoint(Some(identity)), &endpoint(None)),
            "endpoint_identity_unavailable"
        );
    }

    #[test]
    fn inline_action_runs_once_and_original_error_is_preserved() {
        let calls = Cell::new(0);
        let (value, record) = observe_sync(Instant::now(), || {
            calls.set(calls.get() + 1);
            Err::<(), _>("original-native-error")
        });
        assert_eq!(calls.get(), 1);
        assert_eq!(value, Err("original-native-error"));
        assert_eq!(record.exact_request_cpu_ns, None);
        assert_eq!(record.physical_cpu_upper_bound_ns, None);
        assert!(!record.continuous_tid_or_cgroup_residency_proven);
        assert!(!record.business_acceptance_authority);
    }

    #[test]
    fn future_epoch_fails_measurement_without_replacing_action() {
        let epoch = Instant::now()
            .checked_add(std::time::Duration::from_secs(60))
            .unwrap();
        let calls = Cell::new(0);
        let (value, record) = observe_sync(epoch, || {
            calls.set(calls.get() + 1);
            23
        });
        assert_eq!(value, 23);
        assert_eq!(calls.get(), 1);
        assert_eq!(record.process_cpu_counter_window_upper_bound_ns, None);
        assert!(record.upper_bound_error.is_some());
    }

    #[test]
    fn action_unwind_is_not_changed_into_completed_observation() {
        let calls = Cell::new(0);
        let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            observe_sync(Instant::now(), || {
                calls.set(calls.get() + 1);
                panic!("original-action-panic");
            })
        }));
        assert!(result.is_err());
        assert_eq!(calls.get(), 1);
    }
}
