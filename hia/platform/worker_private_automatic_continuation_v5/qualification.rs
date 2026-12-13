// Observation-only suffix after the byte-exact original fixture prefix and
// the separate continuation_boundary module. No original function is instrumented.
unsafe extern "C" {
    fn trnm_clock_fixture_set(mode: u64, seconds: i64, nanoseconds: i64, error: i32);
    fn trnm_clock_fixture_calls() -> u64;
    fn trnm_continuation_fixture_errno(mode: i32) -> i32;
}

static CONTINUATION_HOOKS: std::sync::Mutex<Vec<serde_json::Value>> =
    std::sync::Mutex::new(Vec::new());
thread_local! {
    static CONTINUATION_ACTIVE_PATH: std::cell::RefCell<std::path::PathBuf> = const {
        std::cell::RefCell::new(std::path::PathBuf::new())
    };
}

fn continuation_owner_snapshot(role: &str) -> serde_json::Value {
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

fn continuation_open_files(path: &std::path::Path) -> serde_json::Value {
    let mut rows = Vec::new();
    let Ok(directory) = std::fs::read_dir("/proc/self/fd") else {
        return serde_json::json!({"error": "self fd directory unavailable"});
    };
    for entry in directory.flatten() {
        if std::fs::read_link(entry.path()).ok().as_deref() != Some(path) {
            continue;
        }
        let name = entry.file_name().to_string_lossy().into_owned();
        let metadata = std::fs::metadata(entry.path());
        rows.push(serde_json::json!({
            "fd": name.parse::<i32>().unwrap(),
            "metadata_error": metadata.as_ref().err().map(|e| format!("{e:?}")),
            "bytes": metadata.as_ref().ok().map(|m| m.len()),
            "device": metadata.as_ref().ok().map(std::os::unix::fs::MetadataExt::dev),
            "inode": metadata.as_ref().ok().map(std::os::unix::fs::MetadataExt::ino),
            "mode": metadata.as_ref().ok().map(std::os::unix::fs::MetadataExt::mode),
            "links": metadata.as_ref().ok().map(std::os::unix::fs::MetadataExt::nlink),
            "fdinfo": std::fs::read_to_string(format!("/proc/self/fdinfo/{name}")).unwrap(),
        }));
    }
    rows.sort_by_key(|value| value["fd"].as_i64());
    serde_json::Value::Array(rows)
}

fn continuation_phase(role: &str, path: &std::path::Path) -> serde_json::Value {
    serde_json::json!({
        "owner": continuation_owner_snapshot(role),
        "open_files": continuation_open_files(path),
        "clock_calls": unsafe { trnm_clock_fixture_calls() },
        "panicking": std::thread::panicking(),
    })
}

fn continuation_payload(payload: &(dyn std::any::Any + Send)) -> serde_json::Value {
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

fn continuation_original_error(error: &anyhow::Error) -> serde_json::Value {
    serde_json::json!({
        "kind": "error", "display": error.to_string(), "debug": format!("{error:?}"),
        "chain": error.chain().map(|value| value.to_string()).collect::<Vec<_>>(),
        "chain_debug": error.chain().map(|value| format!("{value:?}")).collect::<Vec<_>>(),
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

fn continuation_original_call(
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

fn continuation_automatic_release(
    value: Option<private_automatic_continuation::ReleaseObservation>,
) -> serde_json::Value {
    value.map_or(serde_json::Value::Null, |r| {
        serde_json::json!({
            "during_unwind": r.during_unwind,
            "rust_lock_before_native_release": format!("{:?}", r.rust_lock_before_native_release),
            "rust_lock_after_native_release": format!("{:?}", r.rust_lock_after_native_release),
            "rust_poison_before_native_release": r.rust_poison_before_native_release,
            "rust_poison_after_native_release": r.rust_poison_after_native_release,
            "native_status": r.native_status,
            "native": {
                "magic": r.native.magic, "version": r.native.version,
                "previous_phase": r.native.previous_phase,
                "parent_close_return": r.native.parent_close_return,
                "file_close_return": r.native.file_close_return,
                "fd_after_close": r.native.fd_after_close,
                "context_before_close": r.native.context_before_close,
                "context_after_close": r.native.context_after_close,
                "context_after_release": r.native.context_after_release,
                "mapping_release_return": r.native.mapping_release_return,
            }
        })
    })
}

fn continuation_pending(
    p: &private_automatic_continuation::Pending<'_>,
    path: &std::path::Path,
) -> serde_json::Value {
    serde_json::json!({
        "phase": format!("{:?}",p.phase()),
        "resources": continuation_phase("native-continuation", path),
        "file": p.file().map(|fd| std::os::fd::AsRawFd::as_raw_fd(&fd)),
        "native_context_held": p.native_context_held(),
        "result_words": p.result_words(),
        "commitment_hex_ascii": String::from_utf8(p.commitment_bytes().to_vec()).ok(),
        "sampled_clock_calls": p.sampled_clock_calls(),
    })
}

fn continuation_boundary_error(
    error: private_automatic_continuation::BoundaryError,
) -> anyhow::Error {
    match error {
        private_automatic_continuation::BoundaryError::Poisoned => {
            anyhow::anyhow!("submission owner lock poisoned")
        }
        other => anyhow::anyhow!("continuation protocol refusal: {other:?}"),
    }
}

fn continuation_native_automatic(
    path: &std::path::Path,
    input: &serde_json::Value,
    release: &std::cell::Cell<Option<private_automatic_continuation::ReleaseObservation>>,
    phases: &std::cell::RefCell<Vec<serde_json::Value>>,
) -> anyhow::Result<serde_json::Value> {
    use private_automatic_continuation::Phase;
    let owner = custody_boundary::Owner::global();
    let submission = private_owner::AutomaticSubmission {
        task_id: input["task"].as_u64().unwrap(),
        worker: input["worker"].as_str().unwrap(),
        result_hash: input["result"].as_str().unwrap(),
        proposed_salt: input["salt"].as_str().unwrap(),
    };
    let mut pending = owner
        .prepare_automatic_v5(path, submission, Some(release))
        .map_err(continuation_boundary_error)?;
    phases
        .borrow_mut()
        .push(continuation_pending(&pending, path));
    if pending.phase() == Phase::NeedsResources {
        pending = pending.acquire().map_err(continuation_boundary_error)?;
        phases
            .borrow_mut()
            .push(continuation_pending(&pending, path));
    }
    if pending.phase() == Phase::AwaitClock {
        pending = pending
            .sample_and_resume(now_ms)
            .map_err(continuation_boundary_error)?;
        phases
            .borrow_mut()
            .push(continuation_pending(&pending, path));
    }
    if let Some(poisoned) = pending.poisoned_owner() {
        let before = continuation_phase("native-continuation", path);
        let stage = poisoned.operation_stage();
        let error = automatic_poison_error_bridge::map_poisoned_owner(&poisoned)
            .map_err(|e| anyhow::anyhow!("automatic poison mapper refusal: {e}"))?;
        let after = continuation_phase("native-continuation", path);
        phases.borrow_mut().push(
            serde_json::json!({"poison_factory_before":before,"poison_factory_after":after,
            "operation_stage":stage,"owned_error_while_held":continuation_original_error(&error)}),
        );
        drop(pending);
        return Err(error);
    }
    if let Some(failure) = pending.failure() {
        let before = continuation_phase("native-continuation", path);
        let history = failure.actual_history_bytes().map(hex::encode);
        let diagnostic = failure.actual_diagnostic().map(hex::encode);
        let status = failure.status();
        let stage = failure.operation_stage();
        let error = pending_error_bridge::map_pending_failure(&failure)
            .map_err(|e| anyhow::anyhow!("pending mapper refusal: {e}"))?;
        let after = continuation_phase("native-continuation", path);
        phases.borrow_mut().push(
            serde_json::json!({"factory_before":before,"factory_after":after,
            "native_category":format!("{:?}",status.category),"native_detail":status.detail,
            "operation_stage":stage,"actual_history_hex":history,"actual_diagnostic_hex":diagnostic,
            "owned_error_while_held":continuation_original_error(&error)}),
        );
        drop(pending);
        return Err(error);
    }
    let salt = pending.owned_salt().map_err(continuation_boundary_error)?;
    let held = continuation_pending(&pending, path);
    phases
        .borrow_mut()
        .push(serde_json::json!({"owned_success_while_held":held}));
    drop(pending);
    Ok(serde_json::json!({"salt":salt}))
}

fn continuation_manual_release(
    value: Option<private_manual_continuation::ReleaseObservation>,
) -> serde_json::Value {
    value.map_or(serde_json::Value::Null, |r| {
        serde_json::json!({
            "during_unwind":r.during_unwind,
            "rust_lock_before_native_release":format!("{:?}",r.rust_lock_before_native_release),
            "rust_lock_after_native_release":format!("{:?}",r.rust_lock_after_native_release),
            "rust_lock_after_guard_drop":format!("{:?}",r.rust_lock_after_guard_drop),
            "rust_poison_before_native_release":r.rust_poison_before_native_release,
            "rust_poison_after_native_release":r.rust_poison_after_native_release,
            "rust_poison_after_guard_drop":r.rust_poison_after_guard_drop,
            "native_status":r.native_status,"destroy_status":r.destroy_status,
            "mapping_release_return":r.mapping_release_return,
            "native":{
                "magic":r.native.magic,"version":r.native.version,
                "previous_phase":r.native.previous_phase,"parent_close_return":r.native.parent_close_return,
                "file_close_return":r.native.file_close_return,"fd_after_close":r.native.fd_after_close,
                "context_before_close":r.native.context_before_close,"context_after_close":r.native.context_after_close,
                "context_after_release":r.native.context_after_release,"reserved":r.native.reserved,
            }
        })
    })
}

fn continuation_manual_pending(
    p: &private_manual_continuation::Pending<'_>,
    path: &std::path::Path,
) -> serde_json::Value {
    serde_json::json!({
        "phase":format!("{:?}",p.phase()),"operation_role":format!("{:?}",p.role()),
        "resources":continuation_phase("native-continuation",path),
        "file":p.file().map(|fd|std::os::fd::AsRawFd::as_raw_fd(&fd)),
        "native_context_held":p.native_context_held(),
        "raw_result_words":p.raw_result_words(),"typed_result_words":p.typed_result_words(),
        "sampled_clock_calls":p.sampled_clock_calls(),"templates_completed":p.templates_completed(),
    })
}

fn continuation_manual_boundary(
    error: private_manual_continuation::BoundaryError,
) -> anyhow::Error {
    anyhow::anyhow!("manual continuation protocol refusal: {error:?}")
}

fn continuation_native_manual(
    operation: &str,
    path: &std::path::Path,
    input: &serde_json::Value,
    release: &std::cell::Cell<Option<private_manual_continuation::ReleaseObservation>>,
    phases: &std::cell::RefCell<Vec<serde_json::Value>>,
) -> anyhow::Result<serde_json::Value> {
    use private_manual_continuation::Phase;
    let owner = custody_boundary::Owner::global();
    let mut pending = if operation == "raw" {
        owner.prepare_raw(path, input["raw_line"].as_str().unwrap(), Some(release))
    } else {
        owner.prepare_typed(
            path,
            private_owner::TypedSubmission {
                task_id: input["task"].as_u64().unwrap(),
                worker: input["worker"].as_str().unwrap(),
                commit_hash: input["commitment"].as_str().unwrap(),
                result_hash: input["result"].as_str().unwrap(),
                salt: input["salt"].as_str().unwrap(),
            },
            Some(release),
        )
    }
    .map_err(continuation_manual_boundary)?;
    phases
        .borrow_mut()
        .push(continuation_manual_pending(&pending, path));
    if pending.phase() == Phase::AwaitClock {
        pending = pending
            .sample_and_prepare(now_ms)
            .map_err(continuation_manual_boundary)?;
        phases
            .borrow_mut()
            .push(continuation_manual_pending(&pending, path));
    }
    if pending.phase() == Phase::NeedsResources {
        pending = pending.acquire().map_err(continuation_manual_boundary)?;
        phases
            .borrow_mut()
            .push(continuation_manual_pending(&pending, path));
    }
    if let Some(poisoned) = pending.poisoned_owner() {
        let before = continuation_phase("native-continuation", path);
        let error = manual_pending_error_bridge::map_poisoned_owner(&poisoned)
            .map_err(|e| anyhow::anyhow!("poisoned owner mapper refusal: {e}"))?;
        let after = continuation_phase("native-continuation", path);
        phases.borrow_mut().push(serde_json::json!({
            "poison_factory_before":before,"poison_factory_after":after,
            "operation_stage":poisoned.operation_stage(),"typed_stage":poisoned.typed_stage(),
            "owned_error_while_held":continuation_original_error(&error),
        }));
        drop(pending);
        return Err(error);
    }
    if let Some(failure) = pending.failure() {
        let before = continuation_phase("native-continuation", path);
        let status = failure.status();
        let error = manual_pending_error_bridge::map_pending_failure(&failure)
            .map_err(|e| anyhow::anyhow!("manual pending mapper refusal: {e}"))?;
        let after = continuation_phase("native-continuation", path);
        phases.borrow_mut().push(serde_json::json!({
            "factory_before":before,"factory_after":after,
            "native_category":format!("{:?}",status.category),"native_detail":status.detail,
            "operation_stage":failure.operation_stage(),"typed_stage":failure.typed_stage(),
            "owned_error_while_held":continuation_original_error(&error),
        }));
        drop(pending);
        return Err(error);
    }
    assert_eq!(pending.phase(), Phase::SuccessHeld);
    phases.borrow_mut().push(serde_json::json!({"complete_success_while_held":continuation_manual_pending(&pending,path)}));
    drop(pending);
    Ok(serde_json::Value::Null)
}

fn continuation_observe(
    role: &str,
    step: &str,
    operation: &str,
    path: &std::path::Path,
    input: &serde_json::Value,
) {
    CONTINUATION_ACTIVE_PATH.with(|active| *active.borrow_mut() = path.to_owned());
    let release = std::cell::Cell::new(None);
    let manual_release = std::cell::Cell::new(None);
    let phases = std::cell::RefCell::new(Vec::new());
    let before = unsafe { trnm_clock_fixture_calls() };
    let caught = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let result = if role == "original" {
            continuation_original_call(operation, path, input)
        } else if operation == "automatic" {
            continuation_native_automatic(path, input, &release, &phases)
        } else {
            continuation_native_manual(operation, path, input, &manual_release, &phases)
        };
        match result {
            Ok(value) => serde_json::json!({"kind":"ok","value":value}),
            Err(error) => continuation_original_error(&error),
        }
    }));
    let outcome = match caught {
        Ok(value) => value,
        Err(payload) => continuation_payload(payload.as_ref()),
    };
    let after = unsafe { trnm_clock_fixture_calls() };
    let row = serde_json::json!({"role":role,"step":step,"operation":operation,"outcome":outcome,
        "clock_calls":after-before,"clock_calls_before":before,"clock_calls_after":after,
        "after":continuation_phase(role,path),"phases":phases.into_inner(),
        "release":if operation=="automatic"{continuation_automatic_release(release.get())}else{continuation_manual_release(manual_release.get())},"hooks":*CONTINUATION_HOOKS.lock().unwrap(),
        "panic_strategy_unwind":cfg!(panic="unwind"),
        "raw_typed_followup_scope":if operation=="automatic"{"not-applicable"}else{"complete-raw-typed-continuation"}});
    println!("TRNM_AUTOMATIC_V5_OBSERVATION {row}");
    std::io::Write::flush(&mut std::io::stdout()).unwrap();
    let mut ack = [0];
    std::io::Read::read_exact(&mut std::io::stdin(), &mut ack).unwrap();
    assert_eq!(ack, [b'\n']);
}

fn main() {
    assert!(cfg!(panic = "unwind"));
    let args = std::env::args().collect::<Vec<_>>();
    assert_eq!(args.len(), 5);
    let role = args[1].clone();
    let case = args[2].as_str();
    assert!(matches!(role.as_str(), "original" | "native-continuation"));
    let root = std::path::Path::new(&args[3]);
    let config: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&args[4]).unwrap()).unwrap();
    assert!(LOCAL_OWNER.get().is_none());
    assert!(custody_boundary::Owner::global().mutex_identity().is_none());
    let original_hook = std::panic::take_hook();
    let hook_role = role.clone();
    std::panic::set_hook(Box::new(move |info| {
        let path = CONTINUATION_ACTIVE_PATH.with(|active| active.borrow().clone());
        CONTINUATION_HOOKS.lock().unwrap().push(serde_json::json!({"phase":continuation_phase(&hook_role,&path),"payload":continuation_payload(info.payload())}));
        original_hook(info);
    }));
    unsafe {
        trnm_clock_fixture_set(
            if case.ends_with("clock-error") { 2 } else { 1 },
            config["seconds"].as_i64().unwrap(),
            config["nanoseconds"].as_i64().unwrap(),
            5,
        );
    }
    let initial = root.join(config["path"].as_str().unwrap());
    let fault = config["errno_fault"].as_i64().unwrap();
    if fault != 0 {
        assert_eq!(
            unsafe { trnm_continuation_fixture_errno(fault as i32) },
            0,
            "install own-process errno control"
        );
    }
    continuation_observe(
        &role,
        "initial",
        config["operation"].as_str().unwrap(),
        &initial,
        &config["initial"],
    );
    if config["followups"].as_bool().unwrap() {
        unsafe {
            trnm_clock_fixture_set(
                1,
                config["seconds"].as_i64().unwrap(),
                config["nanoseconds"].as_i64().unwrap(),
                0,
            );
        }
        for (name, operation, file) in [
            ("raw-followup", "raw", "raw.log"),
            ("typed-followup", "typed", "typed.log"),
            ("automatic-followup", "automatic", "automatic.log"),
        ] {
            let followup_path = if config["shared_history"].as_bool().unwrap() {
                initial.clone()
            } else {
                root.join(file)
            };
            continuation_observe(&role, name, operation, &followup_path, &config[name]);
        }
    }
}
