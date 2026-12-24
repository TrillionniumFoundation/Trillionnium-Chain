use trnm_worker_task_state_static::{advance, AdvanceError};

#[test]
fn default_disabled_or_fixed_selfhost_selected() {
    let enabled = option_env!("TRNM_WORKER_TASK_STATE_PROFILE") == Some("selfhost");
    let values = [0, 999, 1000, u64::MAX / 2, u64::MAX - 1];
    for old in values {
        if enabled {
            let got = advance(old).unwrap().unwrap();
            let next = old + 1;
            assert_eq!(got.identity(), next);
            assert_eq!(got.json(), format!("{{\n  \"last_task_id\": {next}\n}}\n").as_bytes());
        } else {
            assert!(advance(old).is_none());
        }
    }
    if enabled {
        assert!(matches!(advance(u64::MAX), Some(Err(AdvanceError::Exhausted))));
    } else {
        assert!(advance(u64::MAX).is_none());
    }
}
