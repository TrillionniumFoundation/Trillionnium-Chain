//! Restored private wire and fixed-owner boundary controls on authored data.
//! The wire-only checks do not claim live child execution or authority.
use super::super::current_security_tests::FreshCase;
use super::*;

fn refusal<T>(result: Result<T>, reason: &str) {
    match result {
        Ok(_) => panic!("accepted negative: {reason}"),
        Err(error) => assert!(error.to_string().contains(reason), "{reason}: {error}"),
    }
}
fn output(c: &FreshCase) -> WireOutput {
    WireOutput {
        profile: "trnm-hepta-head-process-output-v1".into(),
        process_id: 123,
        kernel_process_cpu_seconds: 1,
        process_cpu_before_input_ns: 1,
        prediction: serde_json::from_value(serde_json::to_value(c.prediction().unwrap()).unwrap())
            .unwrap(),
    }
}
fn wire(output: &WireOutput) -> Vec<u8> {
    let mut bytes = serde_json::to_vec(output).unwrap();
    bytes.push(b'\n');
    bytes
}
#[test]
fn private_wire_accepts_exact_authored_prediction_but_not_retyped_action_family() {
    for name in ["unsigned-gain", "unique-tie"] {
        let c = FreshCase::load(name);
        let value = output(&c);
        let accepted =
            prediction_from_live_output(c.identity().unwrap(), &wire(&value), 1).unwrap();
        assert_eq!(
            serde_json::to_value(accepted).unwrap(),
            serde_json::to_value(c.prediction().unwrap()).unwrap()
        );
    }
    let c = FreshCase::load("unique-tie");
    let mut value = output(&c);
    assert!(value.prediction.rows[0].candidate_action_id.is_none());
    value.prediction.profile = "trnm-hepta-head-panel-prediction-v1".into();
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &wire(&value), 1),
        "HEAD_LIVE_NATIVE_IDENTITY",
    );
    let mut value = output(&c);
    value.prediction.action_rule = "argmax-lowest-unless-abstain-v1".into();
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &wire(&value), 1),
        "HEAD_LIVE_NATIVE_IDENTITY",
    );
}
#[test]
fn private_wire_rejects_all_rehashed_row_and_pair_identity_substitutions() {
    let c = FreshCase::load("unsigned-gain");
    for (which, reason) in [
        (0, "HEAD_LIVE_NATIVE_ROW"),      // panel
        (1, "HEAD_LIVE_NATIVE_ROW"),      // order
        (2, "HEAD_LIVE_NATIVE_ROW"),      // input digest
        (3, "HEAD_LIVE_NATIVE_ROW"),      // request id
        (4, "HEAD_LIVE_NATIVE_ACTION"),   // unknown candidate action
        (5, "HEAD_LIVE_NATIVE_ACTION"),   // unknown parent action
        (6, "HEAD_LIVE_NATIVE_IDENTITY"), // generation
        (7, "HEAD_LIVE_NATIVE_IDENTITY"), // action order
        (8, "HEAD_LIVE_NATIVE_IDENTITY"), // worker digest
        (9, "HEAD_LIVE_NATIVE_IDENTITY"), // row count
    ] {
        let mut p = output(&c);
        match which {
            0 => p.prediction.rows[0].panel = Panel::Retention,
            1 => p.prediction.rows.swap(0, 1),
            2 => p.prediction.rows[0].input_digest[0] ^= 1,
            3 => p.prediction.rows[0].request_id = "foreign-row".into(),
            4 => p.prediction.rows[0].candidate_action_id = Some("unknown".into()),
            5 => p.prediction.rows[0].parent_action_id = Some("unknown".into()),
            6 => p.prediction.pair.candidate_generation -= 1,
            7 => p.prediction.pair.candidate_ids.reverse(),
            8 => p.prediction.worker_request_sha256[0] ^= 1,
            9 => {
                p.prediction.rows.pop();
            }
            _ => unreachable!(),
        }
        refusal(
            prediction_from_live_output(c.identity().unwrap(), &wire(&p), 1),
            reason,
        );
    }
}
#[test]
fn private_wire_refuses_noncanonical_float_duplicate_and_authorization_fields() {
    let c = FreshCase::load("unsigned-gain");
    let original = String::from_utf8(wire(&output(&c))).unwrap();
    for changed in [
        original.replace(
            "\"process_id\":123",
            "\"process_id\":123,\"process_id\":123",
        ),
        original.replace("\"process_id\":123", "\"process_id\":true"),
        original.replace("\"process_id\":123", "\"process_id\":123.0"),
        original.replace("\"process_id\":123", "\"process_id\":NaN"),
        original.replace(
            "\"process_id\":123",
            "\"process_id\":123,\"authorized\":true",
        ),
        format!(" {original}"),
        format!("{original}\n"),
    ] {
        assert_ne!(changed, original);
        assert!(prediction_from_live_output(c.identity().unwrap(), changed.as_bytes(), 1).is_err());
    }
    let mut value = output(&c);
    value.process_id = 0;
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &wire(&value), 1),
        "HEAD_LIVE_NATIVE_CANONICAL",
    );
    let mut value = output(&c);
    value.process_cpu_before_input_ns = 1_000_000_000;
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &wire(&value), 1),
        "HEAD_LIVE_NATIVE_CANONICAL",
    );
    let value = output(&c);
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &wire(&value), 0),
        "HEAD_LIVE_NATIVE_CANONICAL",
    );
    let mut bare = serde_json::to_vec(&value.prediction).unwrap();
    bare.push(b'\n');
    assert!(prediction_from_live_output(c.identity().unwrap(), &bare, 1).is_err());
    let mut invalid = wire(&value);
    invalid.pop();
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &invalid, 1),
        "HEAD_LIVE_NATIVE_BYTES",
    );
    let mut too_large = vec![b' '; 1_048_577];
    *too_large.last_mut().unwrap() = b'\n';
    refusal(
        prediction_from_live_output(c.identity().unwrap(), &too_large, 1),
        "HEAD_LIVE_NATIVE_BYTES",
    );
}
#[test]
fn fixed_owner_refuses_retarget_rehashed_image_or_adapter_and_aliases() {
    let temp = tempfile::tempdir().unwrap();
    let base = fs::canonicalize(temp.path()).unwrap();
    let root = base.join("owner");
    let id = [1; 32];
    let limits = ProcessLimits::new(1, 1_000_000_000).unwrap();
    FixedProcessOwner::create(&root, id, limits).unwrap();
    assert!(FixedProcessOwner::open(&root, id).is_ok());
    refusal(
        FixedProcessOwner::open(&root, [2; 32]),
        "HEAD_LIVE_OWNER_BINDING",
    );
    let owner_path = root.join("OWNER.json");
    let original = fs::read(&owner_path).unwrap();
    for which in 0..3 {
        let mut config: Configuration = serde_json::from_slice(&original).unwrap();
        match which {
            0 => config.native.sha256[0] ^= 1,
            1 => config.adapter_sha256[0] ^= 1,
            2 => config.bridge_sha256[0] ^= 1,
            _ => unreachable!(),
        }
        fs::write(&owner_path, canonical(&config).unwrap()).unwrap();
        refusal(
            FixedProcessOwner::open(&root, id),
            "HEAD_LIVE_OWNER_BINDING",
        );
    }
    fs::write(&owner_path, &original).unwrap();
    let alias = base.join("alias");
    std::os::unix::fs::symlink(&root, &alias).unwrap();
    assert!(FixedProcessOwner::open(&alias, id).is_err());
    let hardlink = base.join("owner-hardlink.json");
    fs::hard_link(&owner_path, &hardlink).unwrap();
    refusal(FixedProcessOwner::open(&root, id), "HEAD_LIVE_FILE_ALIAS");
    fs::remove_file(hardlink).unwrap();
    assert!(FixedProcessOwner::open(&root, id).is_ok());
    assert!(FixedProcessOwner::create(&root, id, limits).is_err());
}
