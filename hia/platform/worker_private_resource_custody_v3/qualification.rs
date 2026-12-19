// Observation-only suffix after the byte-exact original fixture prefix and
// the separate custody_boundary module. No original function is instrumented.
unsafe extern "C" {
    fn trnm_clock_fixture_set(mode: u64, seconds: i64, nanoseconds: i64, error: i32);
    fn trnm_clock_fixture_calls() -> u64;
}

static CUSTODY_HOOKS: std::sync::Mutex<Vec<serde_json::Value>> = std::sync::Mutex::new(Vec::new());
thread_local! {
    static CUSTODY_ACTIVE_PATH: std::cell::RefCell<std::path::PathBuf> = const {
        std::cell::RefCell::new(std::path::PathBuf::new())
    };
}

fn custody_owner_snapshot(role: &str) -> serde_json::Value {
    if role == "original" {
        let held = match LOCAL_OWNER.get() {
            None => "Uninitialized",
            Some(lock) => match lock.try_lock() {
                Ok(_) => "Available",
                Err(std::sync::TryLockError::WouldBlock) => "Held",
                Err(std::sync::TryLockError::Poisoned(_)) => "Poisoned",
            },
        };
        serde_json::json!({
            "initialized": LOCAL_OWNER.get().is_some(),
            "mutex_identity": LOCAL_OWNER.get().map(|lock| std::ptr::from_ref(lock) as usize),
            "poisoned": LOCAL_OWNER.get().map(|lock| lock.is_poisoned()),
            "lock": held,
        })
    } else {
        let owner = custody_boundary::Owner::global();
        serde_json::json!({
            "initialized": owner.mutex_identity().is_some(),
            "mutex_identity": owner.mutex_identity(),
            "poisoned": owner.is_poisoned(),
            "lock": format!("{:?}", owner.lock_observation()),
            "native_context": owner.native_context_identity(),
            "native_context_state": owner.native_context_state(),
        })
    }
}

fn custody_open_files(path: &std::path::Path) -> serde_json::Value {
    let mut rows = Vec::new();
    let Ok(directory) = std::fs::read_dir("/proc/self/fd") else {
        return serde_json::json!({"error": "self fd directory unavailable"});
    };
    for entry in directory.flatten() {
        if std::fs::read_link(entry.path()).ok().as_deref() != Some(path) {
            continue;
        }
        let name = entry.file_name().to_string_lossy().into_owned();
        let metadata = std::fs::metadata(entry.path()).expect("live observed File metadata");
        rows.push(serde_json::json!({
            "fd": name.parse::<i32>().unwrap(),
            "bytes": metadata.len(),
            "device": std::os::unix::fs::MetadataExt::dev(&metadata),
            "inode": std::os::unix::fs::MetadataExt::ino(&metadata),
            "mode": std::os::unix::fs::MetadataExt::mode(&metadata),
            "links": std::os::unix::fs::MetadataExt::nlink(&metadata),
            "fdinfo": std::fs::read_to_string(format!("/proc/self/fdinfo/{name}")).unwrap(),
        }));
    }
    rows.sort_by_key(|value| value["fd"].as_i64());
    serde_json::Value::Array(rows)
}

fn custody_phase(role: &str, path: &std::path::Path) -> serde_json::Value {
    serde_json::json!({
        "owner": custody_owner_snapshot(role),
        "open_files": custody_open_files(path),
        "clock_calls": unsafe { trnm_clock_fixture_calls() },
        "panicking": std::thread::panicking(),
    })
}

fn custody_payload(payload: &(dyn std::any::Any + Send)) -> serde_json::Value {
    let (kind, text) = if let Some(value) = payload.downcast_ref::<String>() {
        ("String", Some(value.clone()))
    } else if let Some(value) = payload.downcast_ref::<&'static str>() {
        ("str", Some((*value).to_owned()))
    } else {
        ("other", None)
    };
    serde_json::json!({"kind": "panic", "payload_type": kind, "payload_text": text,
                      "payload_type_id_debug": format!("{:?}", payload.type_id())})
}

fn custody_original_error(error: anyhow::Error) -> serde_json::Value {
    serde_json::json!({
        "kind": "error", "display": error.to_string(), "debug": format!("{error:?}"),
        "chain": error.chain().map(|value| value.to_string()).collect::<Vec<_>>(),
        "downcasts": {
            "String": error.downcast_ref::<String>(),
            "str": error.downcast_ref::<&'static str>(),
            "std_io": error.downcast_ref::<std::io::Error>().map(|value|
                serde_json::json!({"raw_os_error": value.raw_os_error(),
                                  "kind": format!("{:?}", value.kind()), "display": value.to_string()})),
            "rustix_errno": error.downcast_ref::<rustix::io::Errno>().map(|value|
                serde_json::json!({"raw_os_error": value.raw_os_error(), "display": value.to_string()})),
            "utf8": error.downcast_ref::<std::str::Utf8Error>().map(|value|
                serde_json::json!({"valid_up_to": value.valid_up_to(), "error_len": value.error_len(),
                                  "display": value.to_string()})),
            "serde_json": error.downcast_ref::<serde_json::Error>().map(|value|
                serde_json::json!({"line": value.line(), "column": value.column(),
                                  "category": format!("{:?}", value.classify()), "display": value.to_string()})),
        },
    })
}

fn custody_original_call(
    operation: &str,
    path: &std::path::Path,
    input: &serde_json::Value,
) -> anyhow::Result<serde_json::Value> {
    let task = input["task"].as_u64().unwrap();
    let worker = input["worker"].as_str().unwrap();
    let result = input["result"].as_str().unwrap();
    let salt = input["salt"].as_str().unwrap();
    match operation {
        "automatic" => journal_automatic_submission(path, task, worker, result, salt)
            .map(|value| serde_json::json!({"salt": value})),
        "typed" => append_submission(
            path,
            task,
            worker,
            input["commitment"].as_str().unwrap(),
            result,
            salt,
        )
        .map(|()| serde_json::Value::Null),
        "raw" => append_private_manual_submission(path, input["raw_line"].as_str().unwrap())
            .map(|()| serde_json::Value::Null),
        _ => unreachable!("fixed observation operation"),
    }
}

fn custody_release(value: Option<custody_boundary::ReleaseObservation>) -> serde_json::Value {
    value.map_or(serde_json::Value::Null, |row| {
        serde_json::json!({
            "during_unwind": row.during_unwind,
            "rust_lock_before_native_release": format!("{:?}", row.rust_lock_before_native_release),
            "rust_lock_after_native_release": format!("{:?}", row.rust_lock_after_native_release),
            "rust_poison_before_native_release": row.rust_poison_before_native_release,
            "rust_poison_after_native_release": row.rust_poison_after_native_release,
            "native_status": row.native_status,
            "native": {
                "magic": row.native.magic, "version": row.native.version,
                "file_close_return": row.native.file_close_return,
                "context_before_close": row.native.context_before_close,
                "context_after_close": row.native.context_after_close,
                "fd_after_close": row.native.fd_after_close,
                "context_after_release": row.native.context_after_release,
                "mapping_release_return": row.native.mapping_release_return,
            },
        })
    })
}

fn custody_pending_snapshot(
    pending: &custody_boundary::Pending<'_>,
    path: &std::path::Path,
) -> serde_json::Value {
    let borrowed = pending.file();
    serde_json::json!({
        "phase": custody_phase("native-prerequisite", path),
        "borrowed_fd": std::os::fd::AsRawFd::as_raw_fd(&borrowed),
        "normalized_metadata_hex": hex::encode(pending.normalized_metadata()),
    })
}

fn custody_native_call(
    operation: &str,
    path: &std::path::Path,
    release: &std::cell::Cell<Option<custody_boundary::ReleaseObservation>>,
    clock_phase: &std::cell::RefCell<Option<serde_json::Value>>,
) -> Result<serde_json::Value, custody_boundary::AcquireError> {
    let raw_path =
        std::ffi::CString::new(std::os::unix::ffi::OsStrExt::as_bytes(path.as_os_str())).unwrap();
    let owner = custody_boundary::Owner::global();
    let clock = || {
        *clock_phase.borrow_mut() = Some(custody_phase("native-prerequisite", path));
        // This is the captured original now_ms function, once. It has not
        // sampled a clock earlier or converted a native returned errno.
        now_ms()
    };
    match operation {
        "raw" => {
            let pending = owner.raw(&raw_path, Some(release))?;
            let observation = custody_pending_snapshot(&pending, path);
            drop(pending);
            Ok(serde_json::json!({"kind": "resources-acquired", "held": observation}))
        }
        "typed" | "automatic" => {
            let sampled = if operation == "typed" {
                owner.typed_clock(&raw_path, Some(release), clock)?
            } else {
                owner.automatic_clock(&raw_path, Some(release), clock)?
            };
            let observation = custody_pending_snapshot(&sampled.pending, path);
            let millis = sampled.millis;
            drop(sampled);
            Ok(
                serde_json::json!({"kind": "resources-acquired", "millis_decimal": millis.to_string(), "held": observation}),
            )
        }
        _ => unreachable!("fixed resource role"),
    }
}

fn custody_observe(
    role: &str,
    step: &str,
    operation: &str,
    path: &std::path::Path,
    input: &serde_json::Value,
) {
    CUSTODY_ACTIVE_PATH.with(|active| *active.borrow_mut() = path.to_owned());
    let release = std::cell::Cell::new(None);
    let clock_phase = std::cell::RefCell::new(None);
    let before = unsafe { trnm_clock_fixture_calls() };
    let caught = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        if role == "original" {
            match custody_original_call(operation, path, input) {
                Ok(value) => serde_json::json!({"kind": "ok", "value": value}),
                Err(error) => custody_original_error(error),
            }
        } else {
            match custody_native_call(operation, path, &release, &clock_phase) {
                Ok(value) => value,
                Err(error) => {
                    serde_json::json!({"kind": "resource-error", "error": format!("{error:?}")})
                }
            }
        }
    }));
    let outcome = match caught {
        Ok(value) => value,
        Err(payload) => custody_payload(payload.as_ref()),
    };
    let after = unsafe { trnm_clock_fixture_calls() };
    let row = serde_json::json!({
        "role": role, "step": step, "operation": operation,
        "path_name": path.file_name().unwrap().to_str(), "outcome": outcome,
        "clock_calls_before": before, "clock_calls_after": after, "clock_calls": after - before,
        "after": custody_phase(role, path), "before_clock": clock_phase.into_inner(),
        "release": custody_release(release.get()), "hooks": *CUSTODY_HOOKS.lock().unwrap(),
        "panic_strategy_unwind": cfg!(panic = "unwind"),
        "resource_only_scope": role != "original", "submission_completed_by_prerequisite": false,
    });
    println!("TRNM_RESOURCE_CUSTODY_OBSERVATION {row}");
    std::io::Write::flush(&mut std::io::stdout()).unwrap();
    let mut ack = [0_u8; 1];
    std::io::Read::read_exact(&mut std::io::stdin(), &mut ack).unwrap();
    assert_eq!(ack, [b'\n']);
}

fn main() {
    assert!(cfg!(panic = "unwind"));
    let args = std::env::args().collect::<Vec<_>>();
    assert_eq!(args.len(), 5, "role history root config");
    let role = args[1].clone();
    let history = args[2].as_str();
    assert!(matches!(role.as_str(), "original" | "native-prerequisite"));
    assert!(matches!(
        history,
        "automatic" | "typed" | "ordinary" | "open-error" | "wide-clock"
    ));
    let root = std::path::Path::new(&args[3]);
    let config: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&args[4]).unwrap()).unwrap();
    assert!(root.is_dir());
    assert!(LOCAL_OWNER.get().is_none());
    assert!(custody_boundary::Owner::global().mutex_identity().is_none());
    let original_hook = std::panic::take_hook();
    let hook_role = role.clone();
    std::panic::set_hook(Box::new(move |info| {
        let path = CUSTODY_ACTIVE_PATH.with(|active| active.borrow().clone());
        CUSTODY_HOOKS.lock().unwrap().push(serde_json::json!({
            "phase": custody_phase(&hook_role, &path),
            "payload": custody_payload(info.payload()),
        }));
        original_hook(info);
    }));
    let failed_clock = matches!(history, "automatic" | "typed");
    unsafe {
        trnm_clock_fixture_set(
            if failed_clock { 2 } else { 1 },
            config["seconds"].as_i64().unwrap(),
            config["nanoseconds"].as_i64().unwrap(),
            5,
        );
    }
    let initial = if history == "open-error" {
        root.join("absent/initial.log")
    } else {
        root.join("initial.log")
    };
    custody_observe(
        &role,
        "initial",
        if history == "typed" {
            "typed"
        } else {
            "automatic"
        },
        &initial,
        &config["initial"],
    );
    unsafe {
        trnm_clock_fixture_set(
            1,
            config["seconds"].as_i64().unwrap(),
            config["nanoseconds"].as_i64().unwrap(),
            0,
        );
    }
    for (name, operation, path) in [
        ("raw-followup", "raw", "raw.log"),
        ("typed-followup", "typed", "typed.log"),
        ("automatic-followup", "automatic", "automatic.log"),
    ] {
        custody_observe(&role, name, operation, &root.join(path), &config[name]);
    }
}
