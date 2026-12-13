// Observation suffix only. The exact original fixture is prepended unchanged.
// Records allocator-time real mutex state without allocating in the observer.
struct PoisonObservationAllocator;
static POISON_NATIVE_ROLE: std::sync::atomic::AtomicBool =
    std::sync::atomic::AtomicBool::new(false);
static POISON_OBSERVE: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static POISON_EVENTS_NEXT: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
static POISON_EVENTS: [std::sync::atomic::AtomicU64; 2048] =
    [const { std::sync::atomic::AtomicU64::new(0) }; 2048];

fn record_poison_allocation(bytes: usize) {
    use std::sync::atomic::Ordering::SeqCst;
    if !POISON_OBSERVE.load(SeqCst) {
        return;
    }
    let (state, poisoned) = if POISON_NATIVE_ROLE.load(SeqCst) {
        let owner = custody_boundary::Owner::global();
        let state = match owner.lock_observation() {
            custody_boundary::LockObservation::Uninitialized => 0,
            custody_boundary::LockObservation::Available => 1,
            custody_boundary::LockObservation::Held => 2,
            custody_boundary::LockObservation::Poisoned => 3,
        };
        (state, owner.is_poisoned() == Some(true))
    } else {
        match LOCAL_OWNER.get() {
            None => (0u64, false),
            Some(lock) => {
                let poisoned = lock.is_poisoned();
                let state = match lock.try_lock() {
                    Ok(_) => 1,
                    Err(std::sync::TryLockError::WouldBlock) => 2,
                    Err(std::sync::TryLockError::Poisoned(_)) => 3,
                };
                (state, poisoned)
            }
        }
    };
    let index = POISON_EVENTS_NEXT.fetch_add(1, SeqCst);
    if let Some(slot) = POISON_EVENTS.get(index) {
        slot.store(
            ((bytes as u64) << 16) | (u64::from(poisoned) << 8) | state,
            SeqCst,
        );
    }
}

unsafe impl std::alloc::GlobalAlloc for PoisonObservationAllocator {
    unsafe fn alloc(&self, layout: std::alloc::Layout) -> *mut u8 {
        record_poison_allocation(layout.size());
        unsafe { std::alloc::System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: std::alloc::Layout) -> *mut u8 {
        record_poison_allocation(layout.size());
        unsafe { std::alloc::System.alloc_zeroed(layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: std::alloc::Layout, new_size: usize) -> *mut u8 {
        record_poison_allocation(new_size);
        unsafe { std::alloc::System.realloc(ptr, layout, new_size) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: std::alloc::Layout) {
        unsafe { std::alloc::System.dealloc(ptr, layout) }
    }
}

#[global_allocator]
static POISON_ALLOCATOR: PoisonObservationAllocator = PoisonObservationAllocator;

unsafe extern "C" {
    fn trnm_clock_fixture_set(mode: u64, seconds: i64, nanoseconds: i64, error: i32);
    fn trnm_clock_fixture_calls() -> u64;
}

fn observe_native_poison_call(
    operation: &str,
    path: &std::path::Path,
    result: &str,
    salt: &str,
) -> anyhow::Result<()> {
    let owner = custody_boundary::Owner::global();
    if operation == "automatic" {
        let pending = owner
            .prepare_automatic_v5(
                path,
                private_owner::AutomaticSubmission {
                    task_id: 9102,
                    worker: "poison-observer",
                    result_hash: result,
                    proposed_salt: salt,
                },
                None,
            )
            .unwrap();
        let pending = pending.acquire().unwrap();
        let poisoned = pending
            .poisoned_owner()
            .expect("actual automatic failed-lock guard");
        let error = automatic_poison_error_bridge::map_poisoned_owner(&poisoned).unwrap();
        drop(pending);
        return Err(error);
    }
    let pending = if operation == "raw" {
        owner.prepare_raw(path, "{}", None).unwrap()
    } else {
        owner
            .prepare_typed(
                path,
                private_owner::TypedSubmission {
                    task_id: 9101,
                    worker: "poison-observer",
                    commit_hash: result,
                    result_hash: result,
                    salt,
                },
                None,
            )
            .unwrap()
            .sample_and_prepare(now_ms)
            .unwrap()
    }
    .acquire()
    .unwrap();
    let poisoned = pending.poisoned_owner().expect("actual failed lock guard");
    let error = manual_pending_error_bridge::map_poisoned_owner(&poisoned).unwrap();
    drop(pending);
    Err(error)
}

fn main() {
    use std::sync::atomic::Ordering::SeqCst;
    assert!(cfg!(panic = "unwind"));
    let args = std::env::args().collect::<Vec<_>>();
    assert_eq!(args.len(), 3);
    let native = args[1] == "native";
    assert!(native || args[1] == "original");
    POISON_NATIVE_ROLE.store(native, SeqCst);
    let root = std::path::Path::new(&args[2]);
    assert!(LOCAL_OWNER.get().is_none());
    let result = "11".repeat(32);
    let salt = "22".repeat(32);
    unsafe {
        trnm_clock_fixture_set(2, 1_700_000_000, 123_456_789, 5);
    }
    let caught = std::panic::catch_unwind(|| {
        if native {
            let path = root.join("poison.log");
            let pending = custody_boundary::Owner::global()
                .prepare_automatic_v5(
                    &path,
                    private_owner::AutomaticSubmission {
                        task_id: 9100,
                        worker: "poison-observer",
                        result_hash: &result,
                        proposed_salt: &salt,
                    },
                    None,
                )
                .unwrap()
                .acquire()
                .unwrap();
            let _ = pending.sample_and_resume(now_ms);
            panic!("clock did not panic");
        } else {
            let _ = journal_automatic_submission(
                &root.join("poison.log"),
                9100,
                "poison-observer",
                &result,
                &salt,
            );
        }
    });
    assert!(caught.is_err());
    assert!(if native {
        custody_boundary::Owner::global().is_poisoned() == Some(true)
    } else {
        LOCAL_OWNER.get().unwrap().is_poisoned()
    });
    unsafe {
        trnm_clock_fixture_set(1, 1_700_000_000, 123_456_789, 0);
    }
    let mut observations = Vec::new();
    for (operation, file) in [
        ("raw", "raw.log"),
        ("typed", "typed.log"),
        ("automatic", "automatic.log"),
    ] {
        let path = root.join(file);
        let before = unsafe { trnm_clock_fixture_calls() };
        POISON_EVENTS_NEXT.store(0, SeqCst);
        POISON_OBSERVE.store(true, SeqCst);
        let outcome = if native {
            observe_native_poison_call(operation, &path, &result, &salt)
        } else {
            match operation {
                "raw" => append_private_manual_submission(&path, "{}"),
                "typed" => {
                    append_submission(&path, 9101, "poison-observer", &result, &result, &salt)
                }
                "automatic" => {
                    journal_automatic_submission(&path, 9102, "poison-observer", &result, &salt)
                        .map(|_| ())
                }
                _ => unreachable!(),
            }
        };
        POISON_OBSERVE.store(false, SeqCst);
        let error = outcome.unwrap_err();
        assert_eq!(
            error.downcast_ref::<&'static str>(),
            Some(&"submission owner lock poisoned")
        );
        let count = POISON_EVENTS_NEXT.load(SeqCst);
        assert!(count <= POISON_EVENTS.len());
        let events = POISON_EVENTS[..count].iter().map(|slot| {
            let raw = slot.load(SeqCst);
            serde_json::json!({"bytes":raw >> 16,"poisoned":(raw >> 8)&1 == 1,"lock_state":raw&255})
        }).collect::<Vec<_>>();
        observations.push(serde_json::json!({
            "operation":operation,"clock_calls":unsafe {trnm_clock_fixture_calls()}-before,
            "error":error.to_string(),"events":events,
            "owner_poisoned_after":if native {custody_boundary::Owner::global().is_poisoned()==Some(true)}else{LOCAL_OWNER.get().unwrap().is_poisoned()},
            "journal_exists":path.exists(),
        }));
    }
    println!(
        "{}",
        serde_json::json!({"role":args[1],"original_body_modified":false,"ptrace":false,
        "lock_states":{"0":"Uninitialized","1":"Available","2":"Held","3":"PoisonedAvailable"},
        "observations":observations})
    );
}
