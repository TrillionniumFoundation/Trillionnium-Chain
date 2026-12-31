//! Real Node/journal/history controls, using the original signed Task fixture.
use super::super::result_history as retained;
use super::*;
use crate::pft_native_loader_v1::task_history::{
    NativePftRecordedTaskOutcomeV1, NativePftTaskHistoricalResultV1,
};

fn recorded(
    f: &mut NativeFixture,
    selection: &mut Selection,
    request: &NativePftTaskRequestV1,
) -> Box<NativePftTaskHistoricalResultV1> {
    match f
        .node
        .execute_selected_pft_task_recorded_v1(
            &mut f.journal,
            f.bindings[0].claim,
            request,
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        )
        .unwrap()
    {
        NativePftRecordedTaskOutcomeV1::Stored(value) => value,
        other => panic!("expected actual New/compute/store: {other:?}"),
    }
}

fn rejected<T>(result: Result<T>, needle: &str) {
    match result {
        Ok(_) => panic!("unexpected history acceptance; expected {needle}"),
        Err(error) => assert!(
            error.to_string().contains(needle),
            "{error}; expected {needle}"
        ),
    }
}

fn oracle() -> Vec<u8> {
    json_data("fresh-first-expected.json")["integer_oracle"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|value| (value.as_i64().unwrap() as f64).to_le_bytes())
        .collect()
}

#[test]
fn recorded_result_cold_recovers_exact_output_without_floor_or_dispatch() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let first = recorded(&mut f, &mut selection, &request);
    assert_eq!(first.output_le_bytes(), oracle());
    assert_eq!(first.request().preimage(), request.preimage());
    assert_eq!(first.binding(), &f.bindings[0]);
    assert_eq!(first.shape(), [2, 2]);
    let old_view = f
        .node
        .query_native_pft_task_result_v1(&f.journal, claim)
        .unwrap();
    assert_eq!(old_view.record_count(), 1);
    assert!(old_view.result_head().is_some());
    assert_eq!(
        old_view.result().unwrap().measurement_preimage(),
        first.measurement_preimage()
    );
    let checkpoint = f.journal.checkpoint().unwrap();
    no_accounting(&f.journal.snapshot(claim).unwrap());
    selection.floor.stop();
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let recovered = f
        .node
        .execute_selected_pft_task_recorded_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("historical readback invoked the computation resource callback"),
        )
        .unwrap();
    let NativePftRecordedTaskOutcomeV1::Recovered(recovered) = recovered else {
        panic!("cold retained result not recovered")
    };
    assert_eq!(
        recovered.measurement_preimage(),
        first.measurement_preimage()
    );
    assert_eq!(recovered.output_le_bytes(), first.output_le_bytes());
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    let after = f
        .node
        .query_native_pft_task_result_v1(&f.journal, claim)
        .unwrap();
    assert_eq!(after.result_head(), old_view.result_head());
    assert_eq!(after.record_count(), old_view.record_count());
    assert_eq!(
        after.observed_native_head(),
        old_view.observed_native_head()
    );
    assert_eq!(
        after.observed_native_generation(),
        old_view.observed_native_generation()
    );
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

#[test]
fn original_memory_only_and_begin_only_remain_pending_without_result() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    assert!(matches!(
        f.node
            .execute_selected_pft_task_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                &candidate(),
                &features(),
                || true,
            )
            .unwrap(),
        NativePftTaskOutcomeV1::Computed(_)
    ));
    let checkpoint = f.journal.checkpoint().unwrap();
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, claim)
        .unwrap()
        .result()
        .is_none());
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    selection.floor.stop();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_recorded_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("Begin-only history dispatched a second computation"),
            )
            .unwrap(),
        NativePftRecordedTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    assert_eq!(
        f.node
            .query_native_pft_task_result_v1(&f.journal, claim)
            .unwrap()
            .record_count(),
        0
    );
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

#[test]
fn historical_hit_rejects_changed_full_request_input_and_claim() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&[request.clone(), request.clone()], 2, |_, _, _, _| {});
    let claim = f.bindings[0].claim;
    recorded(&mut f, &mut selection, &request);
    let checkpoint = f.journal.checkpoint().unwrap();
    let mut variants = Vec::new();
    let mut version = request.version();
    version[0] ^= 1;
    variants.push(NativePftTaskRequestV1::new(version, execution(), expectations()).unwrap());
    for field in 0..6 {
        let mut e = execution();
        match field {
            0 => e.network[0] ^= 1,
            1 => e.consensus[0] ^= 1,
            2 => e.fees[0] ^= 1,
            3 => e.root_authority[0] ^= 1,
            4 => e.node_software[0] ^= 1,
            _ => e.protocol_configuration[0] ^= 1,
        }
        variants.push(NativePftTaskRequestV1::new(request.version(), e, expectations()).unwrap());
    }
    for field in 0..8 {
        let mut e = expectations();
        match field {
            0 => e.input.request_id[0] ^= 1,
            1 => e.input.source_sha256[0] ^= 1,
            2 => e.input.row_ids_sha256[0] ^= 1,
            3 => e.input.feature_packet_sha256[0] ^= 1,
            4 => e.parent_model_sha256[0] ^= 1,
            5 => e.objective_sha256[0] ^= 1,
            6 => e.feature_binary_sha256[0] ^= 1,
            _ => e.input.rows = 1,
        }
        variants.push(NativePftTaskRequestV1::new(request.version(), execution(), e).unwrap());
    }
    for changed in variants {
        rejected(
            f.node.execute_selected_pft_task_recorded_v1(
                &mut f.journal,
                claim,
                &changed,
                selection.choice(),
                &candidate(),
                &features(),
                || panic!("wrong historical request reached compute"),
            ),
            "PFT_RESULT_REQUEST_MISMATCH",
        );
    }
    for (c, x) in [(b"{".to_vec(), features()), (candidate(), b"{".to_vec())] {
        rejected(
            f.node.execute_selected_pft_task_recorded_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                &c,
                &x,
                || panic!("wrong historical input reached compute"),
            ),
            "PFT_RESULT_INPUT",
        );
    }
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, f.bindings[1].claim)
        .unwrap()
        .result()
        .is_none());
    assert!(f
        .journal
        .snapshot(f.bindings[1].claim)
        .unwrap()
        .begun
        .is_none());
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

#[test]
fn original_opaque_private_retention_is_exactly_idempotent_and_conflicts_refuse() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    let NativePftTaskOutcomeV1::Computed(mut output) = f
        .node
        .execute_selected_pft_task_v1(
            &mut f.journal,
            claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        )
        .unwrap()
    else {
        panic!("not New")
    };
    let first = retained::retain_for_test(&f.node, &f.journal, &output).unwrap();
    let checkpoint = f.journal.checkpoint().unwrap();
    let head = f
        .node
        .query_native_pft_task_result_v1(&f.journal, claim)
        .unwrap()
        .result_head();
    let second = retained::retain_for_test(&f.node, &f.journal, &output).unwrap();
    assert_eq!(first.measurement_preimage(), second.measurement_preimage());
    assert_eq!(
        f.node
            .query_native_pft_task_result_v1(&f.journal, claim)
            .unwrap()
            .result_head(),
        head
    );
    output.preimage.push(0);
    rejected(
        retained::retain_for_test(&f.node, &f.journal, &output),
        "PFT_RESULT_COMPUTED_BYTES",
    );
    output.preimage.pop();
    // A different, internally well-formed retained numeric history is not
    // silently overwritten. This is a local storage-corruption control, not an
    // execution-proof claim: there is no authenticated output oracle on disk.
    let mut conflicting = first.measurement_preimage().to_vec();
    let length = conflicting.len();
    conflicting[length - 8..].copy_from_slice(&17_f64.to_le_bytes());
    replace_record(&f.node.db, claim, &conflicting);
    rejected(
        retained::retain_for_test(&f.node, &f.journal, &output),
        "PFT_RESULT_CLAIM_CONFLICT",
    );
    replace_record(&f.node.db, claim, first.measurement_preimage());
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

const NS: &str = "pon-native-pft-task-result-history-v1:";
const PREFIX: &str = "pon-native-pft-task-result-history-v1:claim:";
const HEAD: &str = "pon-native-pft-task-result-history-v1:head";
fn replace_record(db: &rusqlite::Connection, claim: Hash, raw: &[u8]) {
    db.execute("DELETE FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-result-history-v1:*'", []).unwrap();
    db.execute(
        "INSERT INTO metadata(key,value) VALUES(?1,?2)",
        params![format!("{PREFIX}{}", hex::encode(claim)), raw],
    )
    .unwrap();
    let map = BTreeMap::from([(claim, raw.to_vec())]);
    let head = retained::head_for_test(&map).unwrap();
    db.execute(
        "INSERT INTO metadata(key,value) VALUES(?1,?2)",
        params![HEAD, head.as_slice()],
    )
    .unwrap();
}

fn bad_cold_record(mut f: NativeFixture, original: &[u8], bad: &[u8]) -> NativeFixture {
    let claim = f.bindings[0].claim;
    replace_record(&f.node.db, claim, bad);
    drop(f.node);
    let rejected = Node::open(&f.node_path, f.settings.clone(), 1).is_err();
    let db = rusqlite::Connection::open(f.node_path.join("native.sqlite")).unwrap();
    replace_record(&db, claim, original);
    drop(db);
    assert!(
        rejected,
        "cold-open accepted malformed observation of {} bytes",
        bad.len()
    );
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    f
}
fn fields(raw: &[u8]) -> Vec<(usize, usize, usize)> {
    let mut cursor = b"trnm.pft.native-task-observation.v1\0".len();
    (0..6)
        .map(|_| {
            let length_at = cursor;
            let length = u32::from_le_bytes(raw[cursor..cursor + 4].try_into().unwrap()) as usize;
            cursor += 4;
            let start = cursor;
            cursor += length;
            (length_at, start, cursor)
        })
        .collect()
}
fn replace_field(raw: &[u8], index: usize, replacement: &[u8]) -> Vec<u8> {
    let (length_at, start, end) = fields(raw)[index];
    let mut changed = raw[..length_at].to_vec();
    changed.extend_from_slice(&(replacement.len() as u32).to_le_bytes());
    assert_eq!(start, length_at + 4);
    changed.extend_from_slice(replacement);
    changed.extend_from_slice(&raw[end..]);
    changed
}

#[test]
fn cold_decoder_refuses_lengths_caps_trailing_json_numeric_and_original_owner_mismatch() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let original = recorded(&mut f, &mut selection, &request)
        .measurement_preimage()
        .to_vec();
    let spans = fields(&original);
    let mut bad = vec![
        Vec::new(),
        original[..1].to_vec(),
        original[..original.len() - 1].to_vec(),
    ];
    let mut trailing = original.clone();
    trailing.push(0);
    bad.push(trailing);
    let mut wrong_domain = original.clone();
    wrong_domain[0] ^= 1;
    bad.push(wrong_domain);
    for (length_at, start, end) in &spans {
        for cut in [*length_at, *length_at + 1, *start, *end - 1] {
            bad.push(original[..cut].to_vec());
        }
        let mut overflow = original.clone();
        overflow[*length_at..*length_at + 4].copy_from_slice(&u32::MAX.to_le_bytes());
        bad.push(overflow);
    }
    bad.push(vec![0; MAX_OBSERVATION_PREIMAGE_BYTES + 1]);
    let mut request_shape = original[spans[0].1..spans[0].2].to_vec();
    let n = request_shape.len();
    request_shape[n - 16..n - 12].copy_from_slice(&u32::MAX.to_le_bytes());
    bad.push(replace_field(&original, 0, &request_shape));
    let mut request_extra = original[spans[0].1..spans[0].2].to_vec();
    request_extra.push(0);
    bad.push(replace_field(&original, 0, &request_extra));
    let mut contract_spaces = vec![b' '];
    contract_spaces.extend_from_slice(&original[spans[2].1..spans[2].2]);
    bad.push(replace_field(&original, 2, &contract_spaces));
    let contract = &original[spans[2].1..spans[2].2];
    let mut duplicate = b"{\"budget\":2000,".to_vec();
    duplicate.extend_from_slice(&contract[1..]);
    bad.push(replace_field(&original, 2, &duplicate));
    for (field, key) in [(2, "unknown"), (5, "unknown")] {
        let mut value: Value =
            serde_json::from_slice(&original[spans[field].1..spans[field].2]).unwrap();
        value[key] = json!(1);
        bad.push(replace_field(&original, field, &canonical(&value).unwrap()));
    }
    let mut changed_binding = f.bindings[0].clone();
    changed_binding.operation[0] ^= 1;
    bad.push(replace_field(
        &original,
        1,
        &changed_binding.encode().unwrap(),
    ));
    let mut changed_contract: Value = serde_json::from_slice(contract).unwrap();
    changed_contract["budget"] = json!(2001);
    bad.push(replace_field(
        &original,
        2,
        &canonical(&changed_contract).unwrap(),
    ));
    let mut changed_source: Value =
        serde_json::from_slice(&original[spans[3].1..spans[3].2]).unwrap();
    changed_source["remaining"] = json!(1999);
    bad.push(replace_field(
        &original,
        3,
        &canonical(&changed_source).unwrap(),
    ));
    let mut changed_begin: Value =
        serde_json::from_slice(&original[spans[4].1..spans[4].2]).unwrap();
    changed_begin["generation"] = json!(u64::MAX);
    bad.push(replace_field(
        &original,
        4,
        &canonical(&changed_begin).unwrap(),
    ));
    for change in ["root", "sequence", "max_records"] {
        let mut checkpoint: Value =
            serde_json::from_slice(&original[spans[5].1..spans[5].2]).unwrap();
        match change {
            "root" => checkpoint["root"][0] = json!(255),
            "sequence" => checkpoint["sequence"] = json!(u64::MAX),
            _ => checkpoint["configuration"]["max_records"] = json!(u32::MAX),
        }
        bad.push(replace_field(
            &original,
            5,
            &canonical(&checkpoint).unwrap(),
        ));
    }
    let trailer = spans[5].2;
    let mut wrong_version = original.clone();
    wrong_version[trailer] ^= 1;
    bad.push(wrong_version);
    let mut shape = original.clone();
    shape[trailer + 80..trailer + 84].copy_from_slice(&u32::MAX.to_le_bytes());
    bad.push(shape);
    let mut output_length = original.clone();
    output_length[trailer + 88..trailer + 92].copy_from_slice(&u32::MAX.to_le_bytes());
    bad.push(output_length);
    let mut nan = original.clone();
    let n = nan.len();
    nan[n - 8..].copy_from_slice(&f64::NAN.to_le_bytes());
    bad.push(nan);
    let controls = bad.len();
    for raw in &bad {
        f = bad_cold_record(f, &original, raw);
    }
    let view = f
        .node
        .query_native_pft_task_result_v1(&f.journal, f.bindings[0].claim)
        .unwrap();
    assert_eq!(view.result().unwrap().measurement_preimage(), original);
    no_accounting(&f.journal.snapshot(f.bindings[0].claim).unwrap());
    println!("{controls} real cold-open malformed-history controls refused; original bytes reopen");
}
fn bad_cold_sql(
    mut f: NativeFixture,
    original: &[u8],
    label: &str,
    alter: impl FnOnce(&rusqlite::Connection),
) -> NativeFixture {
    eprintln!("namespace control before mutation: {label}");
    alter(&f.node.db);
    drop(f.node);
    let result = Node::open(&f.node_path, f.settings.clone(), 1);
    assert!(result.is_err(), "malformed namespace was accepted: {label}");
    drop(result);
    let db = rusqlite::Connection::open(f.node_path.join("native.sqlite")).unwrap();
    replace_record(&db, f.bindings[0].claim, original);
    drop(db);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    f
}

#[test]
fn cold_namespace_rejects_partial_head_content_nontext_keys_types_and_over_capacity() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let original = recorded(&mut f, &mut selection, &request)
        .measurement_preimage()
        .to_vec();
    let key = format!("{PREFIX}{}", hex::encode(f.bindings[0].claim));
    f = bad_cold_sql(f, &original, "missing head", |db| {
        db.execute("DELETE FROM metadata WHERE key=?1", [HEAD])
            .unwrap();
    });
    f = bad_cold_sql(f, &original, "missing content", |db| {
        db.execute("DELETE FROM metadata WHERE key=?1", [&key])
            .unwrap();
    });
    f = bad_cold_sql(f, &original, "text head", |db| {
        db.execute(
            "UPDATE metadata SET value=CAST(value AS TEXT) WHERE key=?1",
            [HEAD],
        )
        .unwrap();
    });
    f = bad_cold_sql(f, &original, "wrong head length", |db| {
        db.execute(
            "UPDATE metadata SET value=?1 WHERE key=?2",
            params![vec![0_u8; 33], HEAD],
        )
        .unwrap();
    });
    f = bad_cold_sql(f, &original, "unknown text key", |db| {
        db.execute(
            "INSERT INTO metadata(key,value) VALUES(?1,?2)",
            params![format!("{NS}unknown"), [0_u8].as_slice()],
        )
        .unwrap();
    });
    f = bad_cold_sql(f, &original, "BLOB key", |db| {
        let blob_key = format!("{PREFIX}{}", hex::encode([222; 32])).into_bytes();
        db.execute(
            "INSERT INTO metadata(key,value) VALUES(?1,?2)",
            params![blob_key, &original],
        )
        .unwrap();
    });
    f = bad_cold_sql(f, &original, "invalid UTF-8 BLOB key", |db| {
        let mut bad_key = format!("{NS}bad").into_bytes();
        bad_key.push(255);
        db.execute(
            "INSERT INTO metadata(key,value) VALUES(?1,?2)",
            params![bad_key, &original],
        )
        .unwrap();
    });
    f = bad_cold_sql(f, &original, "129 contents exceed capacity", |db| {
        db.execute("DELETE FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-result-history-v1:*'", []).unwrap();
        for i in 0..129_u16 {
            let mut claim = [0; 32];
            claim[0..2].copy_from_slice(&i.to_le_bytes());
            db.execute(
                "INSERT INTO metadata(key,value) VALUES(?1,?2)",
                params![format!("{PREFIX}{}", hex::encode(claim)), &original],
            )
            .unwrap();
        }
        db.execute(
            "INSERT INTO metadata(key,value) VALUES(?1,?2)",
            params![HEAD, [0_u8; 32].as_slice()],
        )
        .unwrap();
    });
    assert_eq!(
        f.node
            .query_native_pft_task_result_v1(&f.journal, f.bindings[0].claim)
            .unwrap()
            .record_count(),
        1
    );
}

#[test]
fn complete_result_namespace_loss_is_explicitly_pending_and_never_recomputed() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let claim = f.bindings[0].claim;
    recorded(&mut f, &mut selection, &request);
    let checkpoint = f.journal.checkpoint().unwrap();
    // No independent result-history floor exists: removing every row AND head
    // cannot prove no prior result. The original Begin still prohibits dispatch.
    f.node.db.execute("DELETE FROM metadata WHERE CAST(key AS TEXT) GLOB 'pon-native-pft-task-result-history-v1:*'", []).unwrap();
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let missing = f
        .node
        .query_native_pft_task_result_v1(&f.journal, claim)
        .unwrap();
    assert!(missing.result().is_none());
    assert_eq!(missing.record_count(), 0);
    assert_eq!(missing.result_head(), None);
    selection.floor.stop();
    assert!(matches!(
        f.node
            .execute_selected_pft_task_recorded_v1(
                &mut f.journal,
                claim,
                &request,
                selection.choice(),
                b"{",
                b"{",
                || panic!("lost result history caused recomputation"),
            )
            .unwrap(),
        NativePftRecordedTaskOutcomeV1::NoDispatch(NativeBudgetReplayV1::Pending)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    no_accounting(&f.journal.snapshot(claim).unwrap());
}

#[test]
fn warm_history_query_rechecks_original_storage_context() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    recorded(&mut f, &mut selection, &request);
    let before: Vec<u8> = f
        .node
        .db
        .query_row(
            "SELECT value FROM metadata WHERE key='parameters'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    f.node
        .db
        .execute(
            "UPDATE metadata SET value=?1 WHERE key='parameters'",
            [[199_u8; 32].as_slice()],
        )
        .unwrap();
    rejected(
        f.node
            .query_native_pft_task_result_v1(&f.journal, f.bindings[0].claim),
        "STORAGE_CONTEXT",
    );
    f.node
        .db
        .execute(
            "UPDATE metadata SET value=?1 WHERE key='parameters'",
            [before],
        )
        .unwrap();
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, f.bindings[0].claim)
        .unwrap()
        .result()
        .is_some());
}

#[test]
fn result_query_refuses_a_legitimate_older_journal_prefix() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let backup = f._directory.path().join("before-begin.sqlite");
    let db = rusqlite::Connection::open(&f.journal_path).unwrap();
    db.execute("VACUUM INTO ?1", [backup.to_str().unwrap()])
        .unwrap();
    drop(db);
    recorded(&mut f, &mut selection, &request);
    drop(f.journal);
    std::fs::copy(&backup, &f.journal_path).unwrap();
    for suffix in ["-wal", "-shm"] {
        let sidecar = PathBuf::from(format!("{}{suffix}", f.journal_path.display()));
        if sidecar.exists() {
            std::fs::remove_file(sidecar).unwrap();
        }
    }
    f.journal = NativeTaskOperationStoreV2::open(&f.journal_path, configuration(&f.node)).unwrap();
    assert!(f
        .journal
        .snapshot(f.bindings[0].claim)
        .unwrap()
        .begun
        .is_none());
    assert!(f
        .node
        .query_native_pft_task_result_v1(&f.journal, f.bindings[0].claim)
        .is_err());
}

fn lifecycle_transaction(settings: &Settings, signer: u64, tag: u8, payload: Vec<u8>) -> Vec<u8> {
    let mut tx = Envelope {
        network: settings.network(),
        sender: development_public(signer).unwrap(),
        nonce: 1,
        expiry: 2_000,
        fee_limit: 1_000_000,
        tag,
        payload,
        signature: [0; 64],
    };
    let key = signing_key_from_hex(&hex::encode(hash(
        b"DEV-ONLY-KEY",
        &[&signer.to_le_bytes()],
    )))
    .unwrap();
    tx.signature = hex::decode(sign_hex(&key, &tx.signing_digest().unwrap()))
        .unwrap()
        .try_into()
        .unwrap();
    tx.encode().unwrap()
}

fn declare_original_no_gain_payment(
    f: &mut NativeFixture,
    binding: &NativeTaskOperationBindingV2,
    history: &NativePftTaskHistoricalResultV1,
    consumer_epoch: u64,
) {
    use trnm_protocol::funded_service_task_v1::{FundedServiceDecisionV1, FundedServiceVerdictV1};
    use trnm_service_settlement::native_budget::task_operation_v2::NativeTaskCostBreakdownV2;
    use trnm_service_settlement::native_budget::NativeResourceOutcomeV1;
    let output = hash(
        b"actual-post-begin-fixture-output-v2",
        &[history.output_le_bytes()],
    );
    // Reuse the original native_task_operation_v2 integration fixture's authored
    // NoGain declarations. These are NOT authenticated target or physical-cost
    // evidence, and no production history API emits any of these commands.
    f.journal
        .record_costs(
            binding.claim,
            NativeResourceOutcomeV1::NoGain,
            NativeBudgetResourcesV1::Evaluation {
                evaluation_cpu_ns: 3,
                evaluated_examples: 2,
            },
            NativeTaskCostBreakdownV2 {
                training_units: 0,
                evaluation_units: 3,
                storage_units: 0,
                serving_units: 0,
                unit: [50; 32],
                measurement_receipt: [51; 32],
            },
        )
        .unwrap();
    f.journal
        .complete(binding.claim, binding.operation, output, [52; 32])
        .unwrap();
    let mut payload = binding.task.to_vec();
    payload.extend(output);
    let receipt = lifecycle_transaction(&f.settings, 1, 4, payload);
    append_local_block(&mut f.node, vec![receipt]);
    assert_eq!(
        f.journal.bind_delivery(&mut f.node, binding.claim).unwrap(),
        NativeBudgetReplayV1::New
    );
    let accept = lifecycle_transaction(
        &f.settings,
        2,
        5,
        FundedServiceDecisionV1 {
            task: binding.task,
            contract_digest: binding.contract_digest,
            output,
            evidence: [55; 32],
            verdict: FundedServiceVerdictV1::PayProvider,
        }
        .encode()
        .unwrap(),
    );
    let payment_operation = Envelope::decode(&accept).unwrap().id().unwrap();
    append_local_block(&mut f.node, vec![accept]);
    assert_eq!(
        f.journal
            .record_native_payment(&mut f.node, binding.claim, payment_operation)
            .unwrap(),
        NativeBudgetReplayV1::New
    );
    f.node
        .reconcile_native_task_operation_v2(&f.journal, binding.claim, consumer_epoch)
        .unwrap();
    let current = f
        .node
        .observe_current_native_task_operation_v3(
            &f.journal,
            binding,
            history.contract(),
            consumer_epoch,
        )
        .unwrap();
    assert_eq!(current["authenticated_target_receipt"], false);
    assert_eq!(current["physical_costs_verified"], false);
    assert_eq!(current["actual_consumer_use_verified"], false);
    assert_eq!(current["learning_improvement_bonus"], false);
}

#[test]
fn historical_result_survives_original_declared_no_gain_payment_lifecycle() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let binding = f.bindings[0].clone();
    let history = recorded(&mut f, &mut selection, &request);
    declare_original_no_gain_payment(&mut f, &binding, &history, 2);
    let paid = f.journal.snapshot(binding.claim).unwrap();
    assert!(paid.payment.is_some());
    let checkpoint = f.journal.checkpoint().unwrap();
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    let view = f
        .node
        .query_native_pft_task_result_v1(&f.journal, binding.claim)
        .unwrap();
    assert_eq!(
        view.result().unwrap().measurement_preimage(),
        history.measurement_preimage()
    );
    assert!(view.observed_native_generation() > history.original_begin().generation);
    selection.floor.stop();
    let replay = f
        .node
        .execute_selected_pft_task_recorded_v1(
            &mut f.journal,
            binding.claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || panic!("paid historical readback dispatched execution"),
        )
        .unwrap();
    assert!(matches!(
        replay,
        NativePftRecordedTaskOutcomeV1::Recovered(_)
    ));
    assert_eq!(f.journal.checkpoint().unwrap(), checkpoint);
    assert_eq!(f.journal.snapshot(binding.claim).unwrap(), paid);
}

#[test]
fn new_result_commits_when_another_task_already_has_original_delivery_and_payment() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::new(&[request.clone(), request.clone()], 2, |_, _, _, _| {});
    let first = recorded(&mut f, &mut selection, &request);
    let first_binding = f.bindings[0].clone();
    declare_original_no_gain_payment(&mut f, &first_binding, &first, 2);
    let paid = f.journal.snapshot(first_binding.claim).unwrap();
    assert!(paid.payment.is_some());
    let second_binding = f.bindings[1].clone();
    let second = f
        .node
        .execute_selected_pft_task_recorded_v1(
            &mut f.journal,
            second_binding.claim,
            &request,
            selection.choice(),
            &candidate(),
            &features(),
            || true,
        )
        .unwrap();
    let NativePftRecordedTaskOutcomeV1::Stored(second) = second else {
        panic!("second real Task did not compute and COMMIT its result");
    };
    assert_ne!(first.binding().claim, second.binding().claim);
    assert_ne!(first.measurement_preimage(), second.measurement_preimage());
    assert_eq!(first.output_le_bytes(), second.output_le_bytes());
    let second_snapshot = f.journal.snapshot(second_binding.claim).unwrap();
    assert!(second_snapshot.begun.as_ref().unwrap().new_execution);
    no_accounting(&second_snapshot);
    assert_eq!(f.journal.snapshot(first_binding.claim).unwrap(), paid);
    drop(f.node);
    f.node = Node::open(&f.node_path, f.settings.clone(), 1).unwrap();
    for historical in [&first, &second] {
        let view = f
            .node
            .query_native_pft_task_result_v1(&f.journal, historical.binding().claim)
            .unwrap();
        assert_eq!(view.record_count(), 2);
        assert_eq!(
            view.result().unwrap().measurement_preimage(),
            historical.measurement_preimage(),
        );
    }
}

#[test]
fn normal_and_borrowed_snapshot_history_readers_reject_same_actual_delivery_mutations() {
    let mut selection = Selection::new();
    let request = selection.request();
    let mut f = NativeFixture::one(&request);
    let history = recorded(&mut f, &mut selection, &request);
    let binding = f.bindings[0].clone();
    declare_original_no_gain_payment(&mut f, &binding, &history, 2);
    let pins = f.node.task_operation_pins_v1().unwrap();
    f.node.validate_task_operation_history_v1(&pins).unwrap();
    rejected(
        f.node.validate_task_operation_history_in_snapshot_v1(&pins),
        "TASK_OPERATION_READ_TRANSACTION_REQUIRED",
    );
    {
        let read = f.node.db.unchecked_transaction().unwrap();
        f.node
            .validate_task_operation_history_in_snapshot_v1(&pins)
            .unwrap();
        read.rollback().unwrap();
    }
    for mutation in 0..3 {
        let mut bad = pins.clone();
        let pin = bad.get_mut(&binding.task).unwrap();
        let source = pin.source.clone();
        let delivery = pin.delivery.as_mut().unwrap();
        match mutation {
            0 => delivery.output[0] ^= 1,
            1 => delivery.receipt_operation[0] ^= 1,
            _ => delivery.observed_anchor = source,
        }
        let ordinary = f.node.validate_task_operation_history_v1(&bad).unwrap_err();
        let read = f.node.db.unchecked_transaction().unwrap();
        let borrowed = f
            .node
            .validate_task_operation_history_in_snapshot_v1(&bad)
            .unwrap_err();
        read.rollback().unwrap();
        assert_eq!(ordinary.to_string(), borrowed.to_string());
    }
    assert_eq!(f.node.task_operation_pins_v1().unwrap(), pins);
    assert!(f.node.db.is_autocommit());
    assert_eq!(
        f.node
            .query_native_pft_task_result_v1(&f.journal, binding.claim)
            .unwrap()
            .result()
            .unwrap()
            .measurement_preimage(),
        history.measurement_preimage(),
    );
}

mod process;
