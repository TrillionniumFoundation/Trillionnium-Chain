//! Complete canonical snapshot comparison without a second encoded snapshot.
//!
//! The caller still owns the freshly read SQLite bytes and the complete decoded
//! State. This writer retains neither bytes nor a validation result across calls.
use serde::Serialize;
use std::io::{self, Write};

struct Comparison<'a> {
    remaining: Option<&'a [u8]>,
}

impl Write for Comparison<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.remaining = self.remaining.and_then(|rest| rest.strip_prefix(bytes));
        // A mismatch is only a final comparison result, never an I/O error or
        // an early return from serialization. Later serde errors keep priority.
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

pub(super) fn matches<T: Serialize>(value: &T, expected: &[u8]) -> crate::Result<bool> {
    let mut comparison = Comparison {
        remaining: Some(expected),
    };
    // to_vec uses the same compact serializer. Do not use a pretty formatter,
    // short-circuit on differing bytes or stop at the expected buffer's end.
    serde_json::to_writer(&mut comparison, value)?;
    Ok(comparison.remaining.is_some_and(<[u8]>::is_empty))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::store::{canonical, State};
    use crate::{ensure, Error, Result};
    use rusqlite::{params, Connection};
    use serde::ser::SerializeSeq;
    use serde_json::{json, Value};
    use std::cell::Cell;

    fn identity(error: &Error) -> (String, crate::ErrorKind, bool) {
        (error.to_string(), error.kind(), error.requires_owner_stop())
    }

    fn same_comparison<T: Serialize>(value: &T, expected: &[u8]) {
        let original = canonical(value).map(|encoded| encoded == expected);
        let current = matches(value, expected);
        match (original, current) {
            (Ok(original), Ok(current)) => assert_eq!(original, current),
            (Err(original), Err(current)) => assert_eq!(identity(&original), identity(&current)),
            (original, current) => panic!("different comparisons: {original:?} / {current:?}"),
        }
    }

    #[test]
    fn canonical_values_keep_exact_bytes_and_every_mismatch_position() {
        let values = [
            Value::Null,
            json!(false),
            json!(true),
            json!(i64::MIN),
            json!(u64::MAX),
            json!(-0.0),
            json!(1.25e-30),
            json!(1.25e30),
            json!("\"\\\n\r\t\u{0}雪🧠"),
            json!([[], {}, null, [1, {"z": 2, "a": "\u{1f}"}]]),
        ];
        for value in values {
            let bytes = canonical(&value).unwrap();
            assert!(matches(&value, &bytes).unwrap());
            for length in 0..=bytes.len() {
                same_comparison(&value, &bytes[..length]);
            }
            for index in 0..bytes.len() {
                let mut changed = bytes.clone();
                changed[index] ^= 1;
                same_comparison(&value, &changed);
            }
            for suffix in [b" ".as_slice(), b"\n", b"\0", b"[]"] {
                let mut changed = bytes.clone();
                changed.extend_from_slice(suffix);
                same_comparison(&value, &changed);
            }
        }
        let state: State = [
            ("a".repeat(160), json!("x".repeat(4096))),
            (
                "b".into(),
                json!({"empty": [], "nested": {"雪": [0, true]}}),
            ),
        ]
        .into_iter()
        .collect();
        let bytes = canonical(&state).unwrap();
        assert!(matches(&state, &bytes).unwrap());
        for index in [0, 160, 4096, bytes.len() - 1] {
            let mut changed = bytes.clone();
            changed[index] ^= 1;
            same_comparison(&state, &changed);
        }
    }

    struct ObservedSequence<'a> {
        visits: &'a Cell<usize>,
        fail_at_end: bool,
    }

    impl Serialize for ObservedSequence<'_> {
        fn serialize<S: serde::Serializer>(
            &self,
            serializer: S,
        ) -> std::result::Result<S::Ok, S::Error> {
            let mut sequence = serializer.serialize_seq(Some(3))?;
            for value in ["first", "middle", "last"] {
                self.visits.set(self.visits.get() + 1);
                sequence.serialize_element(value)?;
            }
            if self.fail_at_end {
                return Err(serde::ser::Error::custom("SNAPSHOT_LATE_SERIALIZATION"));
            }
            sequence.end()
        }
    }

    #[test]
    fn mismatch_and_short_expected_bytes_preserve_complete_serialization_and_late_error() {
        for fail_at_end in [false, true] {
            for expected in [
                b"".as_slice(),
                b"{early-mismatch",
                b"[\"first\",\"middle\",\"last\"]",
                b"[\"first\",\"middle\",\"last\"] ",
            ] {
                let original_visits = Cell::new(0);
                let current_visits = Cell::new(0);
                let original = canonical(&ObservedSequence {
                    visits: &original_visits,
                    fail_at_end,
                })
                .map(|encoded| encoded == expected);
                let current = matches(
                    &ObservedSequence {
                        visits: &current_visits,
                        fail_at_end,
                    },
                    expected,
                );
                assert_eq!(original_visits.get(), 3);
                assert_eq!(current_visits.get(), 3);
                match (original, current) {
                    (Ok(original), Ok(current)) => assert_eq!(original, current),
                    (Err(original), Err(current)) => {
                        assert_eq!(identity(&original), identity(&current));
                        assert!(current.to_string().contains("SNAPSHOT_LATE_SERIALIZATION"));
                    }
                    (original, current) => panic!("different outcomes: {original:?} / {current:?}"),
                }
            }
        }
    }

    #[test]
    fn writer_keeps_full_write_contract_across_empty_fragmented_and_excess_writes() {
        for chunks in [
            vec![b"abc".as_slice()],
            vec![b"", b"a", b"", b"bc", b""],
            vec![b"ab", b"c"],
            vec![b"ab", b"d", b""],
            vec![b"abc", b"d"],
            vec![b"ab"],
            vec![b"", b""],
        ] {
            let mut writer = Comparison {
                remaining: Some(b"abc"),
            };
            let mut original = Vec::new();
            for bytes in chunks {
                original.extend_from_slice(bytes);
                assert_eq!(writer.write(bytes).unwrap(), bytes.len());
                writer.flush().unwrap();
            }
            assert_eq!(
                writer.remaining.is_some_and(<[u8]>::is_empty),
                original == b"abc"
            );
        }
        let mut empty = Comparison {
            remaining: Some(b""),
        };
        empty.write_all(b"").unwrap();
        assert!(empty.remaining.is_some_and(<[u8]>::is_empty));
        assert_eq!(empty.write(b"later").unwrap(), 5);
        assert!(empty.remaining.is_none());
    }

    fn read_snapshot(db: &Connection, streamed: bool) -> Result<State> {
        // Exercise the original SQLite conversion, JSON parse and local error
        // boundary before the one changed comparison. No block is accepted here.
        let bytes: Vec<u8> = db
            .prepare_cached("SELECT state FROM snapshots WHERE block=?")?
            .query_row([b"snapshot".as_slice()], |row| row.get(0))?;
        let state: State =
            serde_json::from_slice(&bytes).map_err(|error| Error::from(error).local_integrity())?;
        let equal = if streamed {
            matches(&state, &bytes)?
        } else {
            canonical(&state)? == bytes
        };
        ensure(equal, "STATE_BYTES").map_err(Error::local_integrity)?;
        Ok(state)
    }

    fn compare_reads(db: &Connection) -> bool {
        match (read_snapshot(db, false), read_snapshot(db, true)) {
            (Ok(original), Ok(current)) => {
                assert_eq!(original, current);
                true
            }
            (Err(original), Err(current)) => {
                assert_eq!(identity(&original), identity(&current));
                false
            }
            (original, current) => panic!("different SQLite outcomes: {original:?} / {current:?}"),
        }
    }

    #[test]
    fn real_sqlite_snapshot_reads_keep_types_canonical_errors_foreign_updates_and_rollback() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("snapshot.sqlite");
        let db = Connection::open(&path).unwrap();
        db.execute_batch(
            "PRAGMA journal_mode=WAL; CREATE TABLE snapshots(block BLOB PRIMARY KEY,state BLOB);",
        )
        .unwrap();
        let foreign = Connection::open(&path).unwrap();
        for capacity in [0, 1, 16] {
            db.set_prepared_statement_cache_capacity(capacity);
            let valid = r#"{"a":1,"b":"雪"}"#.as_bytes();
            db.execute(
                "INSERT OR REPLACE INTO snapshots VALUES(?,?)",
                params![b"snapshot".as_slice(), valid],
            )
            .unwrap();
            assert!(compare_reads(&db));
            for bad in [
                b"[".as_slice(),
                br#"{"a":1} "#,
                br#"{"b":2,"a":1}"#,
                br#"{"a":1,"a":1}"#,
            ] {
                foreign
                    .execute("UPDATE snapshots SET state=?", [bad])
                    .unwrap();
                assert!(!compare_reads(&db));
                foreign
                    .execute("UPDATE snapshots SET state=?", [valid])
                    .unwrap();
                assert!(compare_reads(&db));
            }
            for sql in [
                "UPDATE snapshots SET state=NULL",
                "UPDATE snapshots SET state='{}'",
                "UPDATE snapshots SET state=1",
                "DELETE FROM snapshots",
            ] {
                db.execute_batch("SAVEPOINT snapshot_test").unwrap();
                db.execute_batch(sql).unwrap();
                assert!(!compare_reads(&db));
                db.execute_batch("ROLLBACK TO snapshot_test; RELEASE snapshot_test")
                    .unwrap();
                assert!(compare_reads(&db));
            }
            foreign.execute_batch("BEGIN IMMEDIATE").unwrap();
            foreign
                .execute("UPDATE snapshots SET state=?", [b"[".as_slice()])
                .unwrap();
            assert!(compare_reads(&db));
            foreign.execute_batch("ROLLBACK").unwrap();
            assert!(compare_reads(&db));
        }
        drop(foreign);
        drop(db);
        assert!(compare_reads(&Connection::open(path).unwrap()));
    }

    #[test]
    #[ignore = "bounded canonical snapshot comparison ABBA; not History or Host acceptance"]
    fn canonical_snapshot_comparison_abba_cost() {
        const BLOCKS: usize = 4;
        const ITERATIONS: usize = 16;
        let state: State = (0..512)
            .map(|index| (format!("key:{index:04}"), json!("s".repeat(1024))))
            .collect();
        let expected = canonical(&state).unwrap();
        assert!(matches(&state, &expected).unwrap());
        let mut samples = Vec::new();
        for block in 0..BLOCKS {
            for (position, streamed) in [false, true, true, false].into_iter().enumerate() {
                let start = std::time::Instant::now();
                for _ in 0..ITERATIONS {
                    let state = std::hint::black_box(&state);
                    let expected = std::hint::black_box(expected.as_slice());
                    let equal = if streamed {
                        matches(state, expected).unwrap()
                    } else {
                        canonical(state).unwrap() == expected
                    };
                    assert!(std::hint::black_box(equal));
                }
                samples.push(json!({
                    "block": block,
                    "position": position,
                    "implementation": if streamed { "streamed" } else { "original_owned" },
                    "iterations": ITERATIONS,
                    "elapsed_ns": start.elapsed().as_nanos(),
                }));
            }
        }
        println!(
            "CANONICAL_SNAPSHOT_ABBA {}",
            json!({
                "schema": "trnm-canonical-snapshot-comparison-abba-v1",
                "state_keys": state.len(),
                "snapshot_bytes": expected.len(),
                "fixture_digest": crate::operator_task_policy::digest_bytes(&expected),
                "samples": samples,
                "scope": "complete canonical serialization and byte comparison only; no SQL, Host or History acceptance",
                "resource_qualification": false,
                "throughput_qualification": false,
            })
        );
    }

    #[test]
    #[ignore = "bounded small JSON State comparison ABBA; not a ledger or History acceptance"]
    fn canonical_snapshot_small_state_abba_cost() {
        const BLOCKS: usize = 4;
        const ITERATIONS: usize = 2048;
        // These are serialization-only shapes. Placeholder records are not
        // signed or accepted ledger inputs; the maximum-width amounts below
        // deliberately do not satisfy ledger conservation.
        let slot = json!({
            "schema": "qualified-demand-slot-record-v2",
            "lease": "0".repeat(344 * 2),
            "status": "active", "opened_height": 0, "source_sequence": 1,
            "statement": "0".repeat((4 + 32 + 584 + 64) * 2),
            "statement_id": "0".repeat(64), "registered_height": 0,
            "bound_model": "0".repeat(64), "bound_input": "0".repeat(64),
            "bound_task": "0".repeat(64), "bound_meter": "0".repeat(64),
            "output_count": 0, "output_product": null, "output_height": null,
        });
        let mut initial: State = [
            ("meta:issued".to_string(), json!(40_000_000)),
            ("model:current".to_string(), json!("0".repeat(64))),
            ("qualified-demand-generation-v2".to_string(), json!(1)),
            ("qualified-demand-slot-v2:00".to_string(), slot),
        ]
        .into_iter()
        .collect();
        for index in 0..4 {
            initial.insert(
                format!("account:{index:064x}"),
                json!({"balance": 10_000_000, "nonce": 0}),
            );
        }
        assert_eq!(initial.len(), 8);
        let mut maximum_width = initial.clone();
        let slot = maximum_width
            .get_mut("qualified-demand-slot-v2:00")
            .unwrap()
            .as_object_mut()
            .unwrap();
        slot.insert("registered_height".to_string(), json!(3600));
        slot.insert("renewed_height".to_string(), json!(3600));
        slot.insert("source_sequence".to_string(), json!(5));
        maximum_width.insert("meta:issued".to_string(), json!(44_105_000));
        for index in 0..4 {
            maximum_width.insert(
                format!("account:{index:064x}"),
                json!({"balance": 44_105_000, "nonce": 4}),
            );
        }
        for index in 0..20 {
            maximum_width.insert(
                format!("reward:{index:064x}"),
                json!({"owner": "0".repeat(64), "amount": 44_105_000, "maturity": 4125}),
            );
        }
        assert_eq!(maximum_width.len(), 28);
        let mut completed_comparisons = 0;
        let mut completed_arms = 0;
        for (case, state) in [
            ("eight_key_placeholder_shape", initial),
            ("twenty_eight_key_nonconserving_width_shape", maximum_width),
        ] {
            let expected = canonical(&state).unwrap();
            assert!(matches(&state, &expected).unwrap());
            let fixture_sha256 = crate::operator_task_policy::digest_bytes(&expected);
            println!(
                "CANONICAL_SNAPSHOT_SMALL_STATE_FIXTURE {}",
                json!({
                    "case": case,
                    "state_keys": state.len(),
                    "snapshot_bytes": expected.len(),
                    "fixture_sha256": fixture_sha256,
                    "original_database_snapshot": false,
                    "accepted_ledger_state": false,
                })
            );
            for block in 0..BLOCKS {
                for (position, streamed) in [false, true, true, false].into_iter().enumerate() {
                    let start = std::time::Instant::now();
                    let mut completed = 0;
                    for _ in 0..ITERATIONS {
                        let state = std::hint::black_box(&state);
                        let expected = std::hint::black_box(expected.as_slice());
                        let equal = if streamed {
                            matches(state, expected).unwrap()
                        } else {
                            canonical(state).unwrap() == expected
                        };
                        assert!(std::hint::black_box(equal));
                        completed += 1;
                    }
                    let elapsed_ns = start.elapsed().as_nanos();
                    completed_comparisons += completed;
                    completed_arms += 1;
                    // Emit each completed arm separately. A later failure must
                    // not erase earlier observations or imply a complete run.
                    println!(
                        "CANONICAL_SNAPSHOT_SMALL_STATE_ARM {}",
                        json!({
                            "case": case,
                            "fixture_sha256": fixture_sha256,
                            "block": block,
                            "position": position,
                            "implementation": if streamed { "streamed" } else { "original_owned" },
                            "iterations_requested": ITERATIONS,
                            "iterations_completed": completed,
                            "elapsed_ns": elapsed_ns,
                        })
                    );
                }
            }
        }
        assert_eq!(completed_arms, 32);
        assert_eq!(completed_comparisons, 65_536);
        println!(
            "CANONICAL_SNAPSHOT_SMALL_STATE_SUMMARY {}",
            json!({
                "schema": "trnm-canonical-small-state-comparison-abba-v1",
                "completed_arms": completed_arms,
                "completed_comparisons": completed_comparisons,
                "scope": "complete JSON serialization and comparison only; no SQL, Host or History",
                "resource_qualification": false,
                "throughput_qualification": false,
            })
        );
    }
}
