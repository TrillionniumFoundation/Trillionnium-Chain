use super::*;

fn policy() -> CellBep52SourceWorkLimitsV1 {
    CellBep52SourceWorkLimitsV1 {
        max_chunk_loads: 8,
        max_reserved_read_bytes: 8 * READ_RESERVATION,
        max_reserved_chunk_hash_bytes: 32 * READ_RESERVATION,
        max_cpu_time: Duration::from_secs(2),
    }
}

#[test]
fn source_work_policy_rejects_unbounded_values_and_zero_cpu() {
    for field in 0..4 {
        let mut limits = policy();
        match field {
            0 => limits.max_chunk_loads = u64::MAX,
            1 => limits.max_reserved_read_bytes = u64::MAX,
            2 => limits.max_reserved_chunk_hash_bytes = u64::MAX,
            _ => limits.max_cpu_time = Duration::ZERO,
        }
        assert!(SourceWorkBudget::new(limits).is_err());
    }
}

#[cfg(target_os = "linux")]
#[test]
fn source_work_credit_admission_is_atomic_and_failure_latches() {
    for denied in 0..3 {
        let mut limits = policy();
        match denied {
            0 => limits.max_chunk_loads = 0,
            1 => limits.max_reserved_read_bytes = READ_RESERVATION - 1,
            _ => limits.max_reserved_chunk_hash_bytes = READ_RESERVATION - 1,
        }
        let mut work = SourceWorkBudget::new(limits).unwrap();
        work.begin_cpu_scope().unwrap();
        let error = work.chunk(1, 1, false).unwrap_err().to_string();
        assert!(error.contains(match denied {
            0 => "chunk-load budget",
            1 => "read reservation",
            _ => "chunk-hash reservation",
        }));
        assert_eq!(work.usage().chunk_loads, 0);
        assert_eq!(work.usage().reserved_read_bytes, 0);
        assert_eq!(work.usage().reserved_chunk_hash_bytes, 0);
        assert!(work.usage().refusal_latched);
        assert!(work.finish_cpu_scope().is_err());
        let before = work.usage().clone();
        assert!(work.begin_cpu_scope().is_err());
        assert_eq!(work.usage(), &before);
    }
}

#[cfg(target_os = "linux")]
fn burn_actual_cpu(nanos: u64) {
    let started = thread_cpu_ns().unwrap();
    let deadline = Instant::now() + Duration::from_secs(2);
    let mut value = 7_u64;
    while thread_cpu_ns().unwrap() - started < nanos {
        for _ in 0..1024 {
            value = std::hint::black_box(value.wrapping_mul(6364136223846793005).wrapping_add(1));
        }
        assert!(Instant::now() < deadline, "actual CPU test deadline");
    }
    std::hint::black_box(value);
}

#[cfg(target_os = "linux")]
#[test]
fn source_cpu_uses_actual_thread_work_retains_overshoot_and_refuses_reuse() {
    let mut limits = policy();
    limits.max_cpu_time = Duration::from_millis(1);
    let mut work = SourceWorkBudget::new(limits).unwrap();
    work.begin_cpu_scope().unwrap();
    burn_actual_cpu(2_000_000);
    assert!(work
        .checkpoint()
        .unwrap_err()
        .to_string()
        .contains("source CPU budget"));
    assert!(work.usage().cpu_time_ns >= 2_000_000);
    let charged = work.usage().cpu_time_ns;
    assert!(work.finish_cpu_scope().is_err());
    assert!(work.usage().cpu_time_ns >= charged);
    assert!(!work.usage().cpu_clock_fault);
    assert!(work.begin_cpu_scope().is_err());
}

#[cfg(target_os = "linux")]
#[test]
fn source_cpu_excludes_caller_work_between_scopes() {
    let mut work = SourceWorkBudget::new(policy()).unwrap();
    work.begin_cpu_scope().unwrap();
    work.finish_cpu_scope().unwrap();
    let before = work.usage().cpu_time_ns;
    burn_actual_cpu(10_000_000);
    work.begin_cpu_scope().unwrap();
    work.finish_cpu_scope().unwrap();
    assert!(work.usage().cpu_time_ns - before < 5_000_000);
    assert_eq!(work.usage().cpu_scopes, 2);
}

#[cfg(target_os = "linux")]
#[test]
fn source_cpu_active_scope_cannot_move_to_another_thread() {
    let mut work = SourceWorkBudget::new(policy()).unwrap();
    work.begin_cpu_scope().unwrap();
    let work = std::thread::spawn(move || {
        assert!(work
            .checkpoint()
            .unwrap_err()
            .to_string()
            .contains("thread changed"));
        assert!(work.finish_cpu_scope().is_err());
        work
    })
    .join()
    .unwrap();
    assert!(work.usage().cpu_clock_fault);
    assert!(work.usage().refusal_latched);
}

#[cfg(not(target_os = "linux"))]
#[test]
fn source_cpu_profile_refuses_without_its_native_clock() {
    assert!(SourceWorkBudget::new(policy()).is_err());
}
