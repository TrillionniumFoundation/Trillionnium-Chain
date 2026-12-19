//! Wire-to-Value adapter calling the complete unchanged original public function.
use std::collections::BTreeSet;
use std::io::{BufRead, Write};
use serde_json::{json, Value};
use trnm_mvcc_fee::{model_evolution_v5, pon_executor::Config, public_evaluation};

fn u64_at(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}
fn hash(raw: &[u8], at: usize) -> [u8; 32] { raw[at..at + 32].try_into().unwrap() }
fn slot(raw: &[u8], at: usize, size: usize) -> String {
    assert!(size <= 64 && raw[at..at + size].is_ascii());
    assert!(raw[at + size..at + 64].iter().all(|&b| b == 0));
    String::from_utf8(raw[at..at + size].to_vec()).unwrap()
}
fn atom(raw: &[u8], kind_at: usize, size_at: usize, at: usize) -> Option<Value> {
    let kind = u64_at(raw, kind_at); let size = u64_at(raw, size_at) as usize;
    let value = slot(raw, at, size);
    if kind != 0 { assert_eq!(size, 0); }
    Some(match kind {
        0 => json!(value), 1 => Value::Null, 2 => json!(false), 3 => json!(true),
        4 => json!(0_u64), 5 => json!(-1_i64), 6 => json!(1.0_f64),
        7 => json!([]), 8 => json!({}), 9 => return None,
        _ => panic!("private diagnostic atom kind"),
    })
}
fn status(error: &str) -> u32 {
    match error {
        "PUBLIC_EVAL_CANDIDATE_PHASE" => 1, "PUBLIC_EVAL_STATE" => 2,
        "PUBLIC_EVAL_ROSTER" => 3, "PUBLIC_EVAL_RECORD_KEY" => 4,
        other => panic!("unmapped actual original error: {other}"),
    }
}
fn main() {
    let input = std::env::args().nth(1).expect("required exact input path");
    let input = std::io::BufReader::new(std::fs::File::open(input).unwrap());
    for line in input.lines() {
        let request: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let raw = hex::decode(request["frame_hex"].as_str().unwrap()).unwrap();
        assert!(raw.len() >= 456 && &raw[..8] == b"MEF00001");
        let count = u64_at(&raw, 24) as usize; let excluded_count = u64_at(&raw, 32) as usize;
        assert!(count <= 32 && excluded_count <= 32);
        assert_eq!(raw.len(), 456 + (count + excluded_count)*72);
        let mut cfg = Config::installed_with_model_profiles(public_evaluation::QUORUM_PROFILE,
            "legacy-task-v1", model_evolution_v5::PROFILE).expect("unchanged original development configuration");
        assert_eq!(cfg.params["candidate_round_blocks"].as_u64(), Some(128));
        assert_eq!(cfg.params["evaluation_profile"], public_evaluation::QUORUM_PROFILE);
        assert_eq!(cfg.params["model_profile"], model_evolution_v5::PROFILE);
        assert!(cfg.task_windows.is_none());
        cfg.network = hash(&raw, 72); cfg.parameters = hash(&raw, 104);
        cfg.family = hash(&raw, 136); cfg.plan = hash(&raw, 168);
        cfg.params["model_evidence_tasks_hash"] = json!(hex::encode(hash(&raw, 200)));
        cfg.params["max_evidence_score"] = json!(u64_at(&raw, 16));
        cfg.evaluators = (0..count).map(|i| {
            let at = 456+i*72; slot(&raw, at+8, u64_at(&raw, at) as usize)
        }).collect();
        let excluded: BTreeSet<_> = (0..excluded_count).map(|i| {
            let at = 456+(count+i)*72; slot(&raw, at+8, u64_at(&raw, at) as usize)
        }).collect();
        let mut contribution = json!({"artifact":hex::encode(hash(&raw, 264)),
            "components_root":hex::encode(hash(&raw, 296))});
        if let Some(owner) = atom(&raw, 40, 48, 328) { contribution["owner"] = owner; }
        if let Some(parent) = atom(&raw, 56, 64, 392) { contribution["parent"] = parent; }
        let before = contribution.clone();
        let result = public_evaluation::freeze(&cfg, hash(&raw, 232), &contribution, u64_at(&raw, 8), &excluded);
        assert_eq!(contribution, before);
        let (code, error, encoded) = match result {
            Ok(value) => {
                assert_eq!(value["storage_revision"], 3);
                public_evaluation::quorum_v2::validate_plan(&value["plan"]).unwrap();
                assert_eq!(value["round"], hex::encode(public_evaluation::expected_round(&value).unwrap()));
                (0, None, serde_json::to_vec(&value).unwrap())
            },
            Err(error) => (status(error), Some(error), Vec::new()),
        };
        println!("{}", serde_json::to_string(&json!({"name":request["name"], "status":code,
            "error":error,"result_json_hex":hex::encode(encoded), "actual_original_public_freeze":true})).unwrap());
        std::io::stdout().flush().unwrap();
    }
}
