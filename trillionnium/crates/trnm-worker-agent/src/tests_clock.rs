//! The same actual crate-root clock call is exercised in both Worker profiles.

#[test]
fn active_clock_preserves_original_observation() {
    if std::env::var_os("TRNM_WORKER_CLOCK_OBSERVE").as_deref() == Some(std::ffi::OsStr::new("1")) {
        // A separately qualified libc provider supplies a timespec or errno.
        // This test does not manufacture a timestamp or replace the active call.
        let observed = std::panic::catch_unwind(crate::now_ms);
        let record = match observed {
            Ok(value) => serde_json::json!({"kind": "value", "millis": value.to_string()}),
            Err(error) => {
                let payload = error
                    .downcast_ref::<String>()
                    .cloned()
                    .or_else(|| error.downcast_ref::<&str>().map(|text| (*text).to_owned()))
                    .expect("clock panic must retain its string payload");
                serde_json::json!({"kind": "panic", "payload": payload})
            }
        };
        println!("TRNM_WORKER_CLOCK_OBSERVATION={record}");
    } else {
        let before = crate::now_ms_original();
        let actual = crate::now_ms();
        let after = crate::now_ms_original();
        assert!((before.min(after)..=before.max(after)).contains(&actual));
    }
}
