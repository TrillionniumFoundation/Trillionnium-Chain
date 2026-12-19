use super::*;
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::BTreeSet;
use std::fs::{self, File, OpenOptions};
use std::io::{BufRead, BufReader, Read, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use trnm_worker_task_state_boundary::private_owner::{
    failed_drop_releases, AutomaticSubmission, SharedOwner,
};

static SERIAL: AtomicU64 = AtomicU64::new(0);
const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const NEXT: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";

struct Scratch(PathBuf);
impl Scratch {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "trnm-private-error-{}-{}",
            std::process::id(),
            SERIAL.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn path(&self, name: &str) -> PathBuf {
        self.0.join(name)
    }
}
impl Drop for Scratch {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn seed(path: &Path, history: &[u8]) {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
        .unwrap();
    file.write_all(history).unwrap();
    file.sync_all().unwrap();
}
fn request() -> AutomaticSubmission<'static> {
    AutomaticSubmission {
        task_id: 7,
        worker: "worker",
        result_hash: HASH,
        proposed_salt: SALT,
    }
}
fn report(name: &str, observation: &Value) {
    let root = PathBuf::from(std::env::var_os("HIA_PRIVATE_OWNER_ERROR_OBSERVATIONS").unwrap());
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(name))
        .unwrap();
    serde_json::to_writer(&mut file, observation).unwrap();
    file.write_all(b"\n").unwrap();
}
fn serde_observation(error: &serde_json::Error) -> Value {
    json!({
        "display": error.to_string(),
        "debug": format!("{error:?}"),
        "category": format!("{:?}", error.classify()),
        "line": error.line(), "column": error.column(),
        "io_error_kind": error.io_error_kind().map(|kind| format!("{kind:?}")),
        "source": std::error::Error::source(error).map(ToString::to_string),
        "is_data": error.is_data(), "is_syntax": error.is_syntax(),
        "is_eof": error.is_eof(), "is_io": error.is_io(),
    })
}
fn anyhow_observation(error: &anyhow::Error) -> Value {
    json!({
        "display": error.to_string(),
        "alternate_display": format!("{error:#}"),
        "debug": format!("{error:?}"),
        "chain": error.chain().map(ToString::to_string).collect::<Vec<_>>(),
        "chain_debug": error.chain().map(|cause| format!("{cause:?}")).collect::<Vec<_>>(),
        "root_cause": error.root_cause().to_string(),
        "serde_downcast": error.downcast_ref::<serde_json::Error>().map(serde_observation),
        "root_serde_downcast": error.root_cause().downcast_ref::<serde_json::Error>().map(serde_observation),
        "backtrace_status": format!("{:?}", error.backtrace().status()),
    })
}
fn mapped(address: u64, buffer: &mut [u8]) -> bool {
    let mut file = File::open("/proc/self/maps").unwrap();
    let mut used = 0;
    loop {
        assert!(used < buffer.len(), "mapping observation buffer exhausted");
        let count = file.read(&mut buffer[used..]).unwrap();
        if count == 0 {
            break;
        }
        used += count;
    }
    std::str::from_utf8(&buffer[..used])
        .unwrap()
        .lines()
        .any(|line| {
            let (begin, end) = line.split_once(' ').unwrap().0.split_once('-').unwrap();
            u64::from_str_radix(begin, 16).unwrap() <= address
                && address < u64::from_str_radix(end, 16).unwrap()
        })
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct CorpusRow {
    name: String,
    request_hex: String,
}
struct Arguments<'a> {
    task: u64,
    worker: &'a str,
    result: &'a str,
    salt: &'a str,
    history: &'a [u8],
}
fn arguments(raw: &[u8]) -> Result<Arguments<'_>, &'static str> {
    if raw.len() < 48 || &raw[..8] != b"WARPQ001" {
        return Err("not a complete original-call frame");
    }
    let mut ranges = Vec::new();
    let mut at = 48usize;
    for offset in [16, 24, 32, 40] {
        let length = usize::try_from(word(raw, offset)).map_err(|_| "frame length exceeds host")?;
        let end = at.checked_add(length).ok_or("frame extent overflow")?;
        if end > raw.len() {
            return Err("truncated original-call frame");
        }
        ranges.push(at..end);
        at = end;
    }
    if at != raw.len() {
        return Err("frame has a trailing extent");
    }
    Ok(Arguments {
        task: word(raw, 8),
        worker: std::str::from_utf8(&raw[ranges[0].clone()])
            .map_err(|_| "worker is not a Rust string")?,
        result: std::str::from_utf8(&raw[ranges[1].clone()])
            .map_err(|_| "result is not a Rust string")?,
        salt: std::str::from_utf8(&raw[ranges[2].clone()])
            .map_err(|_| "salt is not a Rust string")?,
        history: &raw[ranges[3].clone()],
    })
}

#[test]
fn live_owned_json_errors_match_unchanged_complete_automatic_calls() {
    let corpus = File::open(std::env::var_os("HIA_PRIVATE_OWNER_ERROR_CORPUS").unwrap()).unwrap();
    let mut total = 0;
    let mut pairs = 0;
    let mut exclusions = 0;
    let mut codes = BTreeSet::new();
    let owner = SharedOwner::new();
    for (index, line) in BufReader::new(corpus).lines().enumerate() {
        let row: CorpusRow = serde_json::from_str(&line.unwrap()).unwrap();
        let raw = hex::decode(&row.request_hex).unwrap();
        total += 1;
        let arguments = match arguments(&raw) {
            Ok(value) => value,
            Err(reason) => {
                exclusions += 1;
                report(
                    &format!("case-{index:04}.json"),
                    &json!({
                        "name": row.name, "scope": "not representable by original Rust arguments",
                        "reason": reason, "native_executed": false,
                    }),
                );
                continue;
            }
        };
        let scratch = Scratch::new();
        let original_path = scratch.path("original.jsonl");
        seed(&original_path, arguments.history);
        let original = crate::journal_automatic_submission(
            &original_path,
            arguments.task,
            arguments.worker,
            arguments.result,
            arguments.salt,
        );
        let original_error = match original {
            Err(error) if error.downcast_ref::<serde_json::Error>().is_some() => error,
            other => {
                exclusions += 1;
                report(
                    &format!("case-{index:04}.json"),
                    &json!({
                        "name": row.name, "scope": "original complete operation has no Serde JSON error",
                        "original_success": other.is_ok(),
                        "original_error": other.err().as_ref().map(anyhow_observation),
                        "native_executed": false,
                    }),
                );
                continue;
            }
        };
        let native_path = scratch.path("native.jsonl");
        seed(&native_path, arguments.history);
        let mut outcome = owner
            .automatic(
                &native_path,
                AutomaticSubmission {
                    task_id: arguments.task,
                    worker: arguments.worker,
                    result_hash: arguments.result,
                    proposed_salt: arguments.salt,
                },
            )
            .unwrap();
        assert_eq!(outcome.status().category, Category::Domain, "{}", row.name);
        assert_eq!(outcome.status().detail, 9, "{}", row.name);
        let diagnostic = outcome.diagnostic().unwrap();
        let code = word(diagnostic.decoder_bytes(), 40);
        codes.insert(code);
        let transport = json!({
            "physical_row": diagnostic.physical_row(), "row_offset": diagnostic.row_offset(),
            "row_bytes": diagnostic.row_bytes(), "history_bytes": diagnostic.history_bytes(),
            "active_field": diagnostic.active_field(), "decoder_hex": hex::encode(diagnostic.decoder_bytes()),
            "decoded_utf8": diagnostic.decoded_string(), "published_bytes": diagnostic.bytes().len(),
        });
        let actual_error = original_submission_error(&outcome).unwrap();
        let before_release = anyhow_observation(&actual_error);
        outcome.try_release().unwrap();
        assert!(outcome.diagnostic().is_none());
        let original_observation = anyhow_observation(&original_error);
        let actual_observation = anyhow_observation(&actual_error);
        let original_bytes = fs::read(&original_path).unwrap();
        let native_bytes = fs::read(&native_path).unwrap();
        let equal = original_observation == actual_observation
            && actual_observation == before_release
            && original_bytes == arguments.history
            && native_bytes == arguments.history;
        report(
            &format!("case-{index:04}.json"),
            &json!({
                "name": row.name, "scope": "live complete-owner JSON error",
                "original": original_observation, "candidate": actual_observation,
                "candidate_before_release": before_release, "transport": transport,
                "original_journal_unchanged": original_bytes == arguments.history,
                "native_journal_unchanged": native_bytes == arguments.history,
                "native_executed": true, "mapping_released": true, "equal": equal,
            }),
        );
        assert!(
            equal,
            "complete original/native JSON error differs for {}",
            row.name
        );
        pairs += 1;
    }
    let required: BTreeSet<_> = (1..=19).filter(|code| *code != 13).chain(40..=46).collect();
    report(
        "coverage.json",
        &json!({
            "original_corpus_cases": total, "live_owned_json_pairs": pairs,
            "explicit_scope_exclusions": exclusions, "codes": codes,
            "all_reachable_original_json_codes": codes == required,
            "all_corpus_rows_accounted": total == pairs + exclusions,
            "original_complete_function_used": true,
        }),
    );
    assert_eq!(codes, required);
    assert!(pairs > 0);
    assert_eq!(total, pairs + exclusions);
}

#[test]
fn decoded_tokens_and_genuine_errors_survive_replacement_move_and_release() {
    let owner = SharedOwner::new();
    let drops_before = failed_drop_releases();
    let mut maps = vec![0_u8; 256 * 1024];
    let mut observations = Vec::new();
    for (index, history, expected) in [
        (0, r#"{"task_id":"abc\u0000界"}"#, Some("abc\0界")),
        (1, r#"{"task_id":""}"#, Some("")),
        (2, r#"{"task_id":null}"#, None),
    ] {
        let scratch = Scratch::new();
        let native_path = scratch.path("native.jsonl");
        let original_path = scratch.path("original.jsonl");
        let history = format!("{history}\n").into_bytes();
        seed(&native_path, &history);
        seed(&original_path, &history);
        let original = crate::journal_automatic_submission(&original_path, 7, "worker", HASH, SALT)
            .unwrap_err();
        let value = owner.automatic(&native_path, request()).unwrap();
        let address = value.words()[35];
        assert!(mapped(address, &mut maps));
        let snapshot = value.diagnostic().unwrap().bytes().to_vec();
        assert_eq!(value.diagnostic().unwrap().decoded_string(), expected);
        fs::rename(&native_path, scratch.path("old-native.jsonl")).unwrap();
        let replacement = owner
            .automatic(
                &native_path,
                AutomaticSubmission {
                    proposed_salt: NEXT,
                    ..request()
                },
            )
            .unwrap();
        assert!(replacement.status().is_success());
        fs::rename(&native_path, scratch.path("replacement.jsonl")).unwrap();
        assert!(!native_path.exists());
        let mut moved = value;
        assert_eq!(moved.diagnostic().unwrap().bytes(), snapshot);
        let error = original_submission_error(&moved).unwrap();
        let before = anyhow_observation(&error);
        if index == 1 {
            drop(moved);
        } else {
            moved.try_release().unwrap();
            moved.try_release().unwrap();
        }
        assert!(!mapped(address, &mut maps));
        let after = anyhow_observation(&error);
        let expected_error = anyhow_observation(&original);
        assert_eq!(before, after);
        assert_eq!(after, expected_error);
        observations.push(json!({
            "case": index, "decoded_utf8": expected, "error": after,
            "complete_payload_preserved_across_calls": true,
            "path_absent_during_error_reconstruction": true,
            "mapping_disappeared": true, "error_survived_release": true,
            "release_by_drop": index == 1,
        }));
    }
    assert_eq!(failed_drop_releases(), drops_before);
    report(
        "lifetime.json",
        &json!({"cases": observations, "failed_drop_releases_changed": false}),
    );
}

#[test]
fn copied_invalid_diagnostic_fields_are_refused_without_mutating_the_owner() {
    let scratch = Scratch::new();
    let path = scratch.path("native.jsonl");
    seed(&path, b"{\"task_id\":\"abc\"}\n");
    let mut outcome = SharedOwner::new().automatic(&path, request()).unwrap();
    let original = outcome.diagnostic().unwrap().bytes().to_vec();
    let mut controls = Vec::new();
    let mutations = [
        ("total", 8, original.len() as u64 + 1),
        ("row-number-zero", 16, 0),
        ("first-row-offset", 16, 2),
        ("row-empty", 32, 0),
        ("row-overflow", 24, u64::MAX),
        ("history-zero", 40, 0),
        ("history-cap", 40, MAX_HISTORY + 1),
        ("payload-extent", 48, u64::MAX),
        ("active-field", 56, 2),
        ("decoder-extent", 72, 255),
        ("line", 80, 2),
        ("column-zero", 88, 0),
        ("column-overflow", 88, u64::MAX),
        ("category", 96, 1),
        ("code", 104, 0),
        ("non-string-kind", 112, 7),
        ("string-length", 120, 4),
        ("token-begin", 128, u64::MAX),
        ("token-end", 136, u64::MAX),
        ("reserved-word", 160, 1),
    ];
    for (name, offset, value) in mutations {
        let mut changed = original.clone();
        changed[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        let error = checked_diagnostic(&changed).unwrap_err();
        controls.push(json!({"name": name, "refused": true, "reason": error.to_string()}));
    }
    for (name, offset) in [
        ("outer-magic", 0),
        ("decoder-magic", 64),
        ("decoded-utf8", 320),
    ] {
        let mut changed = original.clone();
        changed[offset] = 0xff;
        let error = checked_diagnostic(&changed).unwrap_err();
        controls.push(json!({"name": name, "refused": true, "reason": error.to_string()}));
    }
    for length in [0, 7, 63, 255, 319] {
        let error = checked_diagnostic(&original[..length]).unwrap_err();
        controls.push(json!({"name": format!("truncated-{length}"), "refused": true, "reason": error.to_string()}));
    }
    assert_eq!(outcome.diagnostic().unwrap().bytes(), original);
    assert!(original_submission_error(&outcome)
        .unwrap()
        .is::<serde_json::Error>());
    outcome.try_release().unwrap();
    report(
        "controls.json",
        &json!({
            "controls": controls, "live_owned_payload_unchanged": true,
            "actual_owner_released": true, "mutated_native_record_executed": false,
        }),
    );
}

#[test]
fn unrelated_and_released_outcomes_are_not_normalized_into_json_errors() {
    let scratch = Scratch::new();
    let path = scratch.path("native.jsonl");
    let owner = SharedOwner::new();
    let success = owner.automatic(&path, request()).unwrap();
    assert!(success.status().is_success());
    assert!(original_submission_error(&success).is_err());
    let unrelated = owner
        .automatic(
            &scratch.path("absent"),
            AutomaticSubmission {
                worker: "",
                ..request()
            },
        )
        .unwrap();
    assert_eq!(unrelated.status().detail, 1);
    assert!(original_submission_error(&unrelated).is_err());
    let bad_path = scratch.path("bad.jsonl");
    seed(&bad_path, b"null\n");
    let mut outcome = owner.automatic(&bad_path, request()).unwrap();
    let error = original_submission_error(&outcome).unwrap();
    outcome.try_release().unwrap();
    assert!(original_submission_error(&outcome).is_err());
    assert!(error.downcast_ref::<serde_json::Error>().is_some());
    report(
        "unrelated-refusals.json",
        &json!({
            "success_refused": true, "unrelated_domain_refused": true,
            "released_diagnostic_refused": true, "previous_genuine_error_survived": true,
        }),
    );
}
