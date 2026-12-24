#![deny(unsafe_op_in_unsafe_fn)]
use std::collections::BTreeMap;

#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs"]
pub mod schema_native;
mod trnm_sqlite_io_boundary {
    pub use crate::schema_native as node_init_schema_validation;
}
use schema_native::{classify, SchemaVerdict};

type Error = Box<dyn std::error::Error + Send + Sync>;
type Result<T> = std::result::Result<T, Error>;
fn ensure(ok: bool, message: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(message.into())
    }
}
include!("node_init_schema_source.rs");

const INPUT: usize = 384;
const OUTPUT: usize = 72;
const BAD: u64 = 0xffff_ffff;
const SHORT: u64 = 0xffff_fffe;
const GUARD: usize = 16;
const TAIL: usize = 32;

unsafe extern "C" {
    fn trnm_node_init_schema_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}
fn put(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn get(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().unwrap())
}
struct Raw {
    status: u64,
    payload: Option<[u8; OUTPUT]>,
}
fn raw_call(frame: &[u8], capacity: usize) -> Raw {
    let mut input = vec![0x39; GUARD + frame.len() + GUARD];
    input[GUARD..GUARD + frame.len()].copy_from_slice(frame);
    let original_input = input.clone();
    let mut output = vec![0xa7; GUARD + capacity + GUARD + TAIL];
    let mut scratch = [0x4d; GUARD * 2 + TAIL];
    // SAFETY: Separate live allocations provide pairwise disjoint valid spans
    // for their exact lengths. Guard bytes are outside each passed span.
    let status = unsafe {
        trnm_node_init_schema_validate_hia_v1(
            input.as_ptr().add(GUARD),
            frame.len(),
            output.as_mut_ptr().add(GUARD),
            capacity,
            scratch.as_mut_ptr().add(GUARD),
            TAIL,
        )
    };
    assert_eq!(input, original_input, "input or its guards changed");
    assert!(scratch.iter().all(|&b| b == 0x4d));
    assert!(output[..GUARD].iter().all(|&b| b == 0xa7));
    assert!(output[GUARD + capacity..].iter().all(|&b| b == 0xa7));
    let payload = if status == 0 {
        assert!(capacity >= OUTPUT);
        assert!(output[GUARD + OUTPUT..].iter().all(|&b| b == 0xa7));
        Some(output[GUARD..GUARD + OUTPUT].try_into().unwrap())
    } else {
        assert!(output.iter().all(|&b| b == 0xa7), "refusal mutated output");
        None
    };
    Raw { status, payload }
}
fn successful(frame: &[u8]) -> [u8; OUTPUT] {
    let result = raw_call(frame, OUTPUT + TAIL);
    assert_eq!(result.status, 0);
    result.payload.unwrap()
}
fn action(output: &[u8; OUTPUT]) -> u64 {
    get(output, 0)
}
fn state(output: &[u8; OUTPUT]) -> [u8; 64] {
    output[8..].try_into().unwrap()
}
fn begin(current: u64, expected: u64, intent: bool) -> [u8; INPUT] {
    let mut frame = [0; INPUT];
    frame[..4].copy_from_slice(b"NSV1");
    frame[5] = u8::from(intent);
    put(&mut frame, 8, current);
    put(&mut frame, 16, expected);
    frame
}
fn observe(tag: u8, retained: &[u8; 64], fields: [&[u8]; 4]) -> [u8; INPUT] {
    let mut frame = [0; INPUT];
    frame[..4].copy_from_slice(b"NSV1");
    frame[4] = tag;
    put(&mut frame, 8, get(retained, 8));
    put(&mut frame, 16, get(retained, 16));
    put(&mut frame, 24, get(retained, 24));
    for (index, field) in fields.iter().enumerate() {
        put(&mut frame, 32 + index * 8, field.len() as u64);
        let offset = get(retained, if index < 2 { 16 } else { 24 }) as usize;
        let count = (field.len() - offset).min(64);
        let at = 64 + index * 64;
        frame[at..at + count].copy_from_slice(&field[offset..offset + count]);
    }
    frame[320..].copy_from_slice(retained);
    frame
}
fn frozen_ordinary_oracle(
    current: &BTreeMap<String, String>,
    expected: &BTreeMap<String, String>,
    intent: bool,
) -> SchemaVerdict {
    if current.is_empty() {
        if intent {
            SchemaVerdict::NeedsInitialization
        } else {
            SchemaVerdict::IntentRequired
        }
    } else if current == expected {
        SchemaVerdict::Existing
    } else {
        SchemaVerdict::SchemaMismatch
    }
}
fn fixture_maps() -> Vec<BTreeMap<String, String>> {
    let keys = ["table:a", "table:z", "view:Ω"];
    (0..27)
        .map(|mut code| {
            let mut value = BTreeMap::new();
            for key in keys {
                let choice = code % 3;
                code /= 3;
                if choice != 0 {
                    value.insert(
                        key.to_owned(),
                        if choice == 1 {
                            String::new()
                        } else {
                            "CREATE TABLE t (k TEXT)".to_owned()
                        },
                    );
                }
            }
            value
        })
        .collect()
}

#[test]
fn schema_decision_matches_frozen_map_oracle() {
    let maps = fixture_maps();
    let original = maps.clone();
    for current in &maps {
        for expected in &maps {
            for intent in [false, true] {
                assert_eq!(
                    classify(current, expected, intent).unwrap(),
                    frozen_ordinary_oracle(current, expected, intent)
                );
            }
        }
    }
    assert_eq!(maps, original);
}

fn compare_to_oracle(current: &BTreeMap<String, String>, expected: &BTreeMap<String, String>) {
    for intent in [false, true] {
        assert_eq!(
            classify(current, expected, intent).unwrap(),
            frozen_ordinary_oracle(current, expected, intent)
        );
    }
}

#[test]
fn complete_bytes_and_chunk_boundaries_are_not_prefix_matches() {
    let lengths = [0, 1, 63, 64, 65, 127, 128, 129];
    for key_len in lengths {
        for value_len in lengths {
            let key = "a".repeat(key_len);
            let value = "x".repeat(value_len);
            let current = BTreeMap::from([(key.clone(), value.clone())]);
            let before = current.clone();
            compare_to_oracle(&current, &current);
            for field in 0..2 {
                let original = if field == 0 {
                    key.as_bytes()
                } else {
                    value.as_bytes()
                };
                if original.is_empty() {
                    continue;
                }
                let mut positions = vec![0, 63, 64, 127, original.len() - 1];
                positions.retain(|&at| at < original.len());
                positions.sort_unstable();
                positions.dedup();
                for at in positions {
                    let mut changed = original.to_vec();
                    changed[at] = if field == 0 { b'b' } else { b'y' };
                    let changed = String::from_utf8(changed).unwrap();
                    let expected = if field == 0 {
                        BTreeMap::from([(changed, value.clone())])
                    } else {
                        BTreeMap::from([(key.clone(), changed)])
                    };
                    compare_to_oracle(&current, &expected);
                }
            }
            assert_eq!(current, before);
        }
    }
    let current = BTreeMap::from([
        (String::new(), String::new()),
        ("table:\0Ω".to_owned(), "CREATE\0TABLE β".to_owned()),
        (
            "view:終".to_owned(),
            "prefix\0Ψ".to_owned() + &"x".repeat(16_385),
        ),
    ]);
    let before = current.clone();
    compare_to_oracle(&current, &current);
    let mut expected = current.clone();
    expected.get_mut("view:終").unwrap().pop();
    expected.get_mut("view:終").unwrap().push('y');
    compare_to_oracle(&current, &expected);
    assert_eq!(current, before);
}

fn exact_output(tag: u64, words: [u64; 8]) -> [u8; OUTPUT] {
    let mut output = [0; OUTPUT];
    put(&mut output, 0, tag);
    for (index, value) in words.into_iter().enumerate() {
        put(&mut output, 8 + index * 8, value);
    }
    output
}

#[test]
fn begin_counts_and_empty_intent_keep_all_u64_bits() {
    let counts = [0, 1, 2, (1u64 << 32) - 1, 1u64 << 32, 1u64 << 63, u64::MAX];
    for current in counts {
        for expected in counts {
            for intent in [false, true] {
                let actual = successful(&begin(current, expected, intent));
                let wanted = if current == 0 {
                    exact_output(if intent { 0 } else { 2 }, [3, 0, 0, 0, 0, 0, 0, 0])
                } else if current == expected {
                    exact_output(4, [1, current, 0, 0, 0, 0, 0, 0])
                } else {
                    exact_output(3, [3, 0, 0, 0, 0, 0, 0, 0])
                };
                assert_eq!(actual, wanted);
            }
        }
    }
}

fn malformed_at_all_capacities(frame: &[u8]) {
    for capacity in [0, 71, 72, 104] {
        assert_eq!(raw_call(frame, capacity).status, BAD);
    }
}

#[test]
fn continuations_refuse_stale_reordered_or_rebound_requests() {
    let first = successful(&begin(2, 2, false));
    let key = vec![b'k'; 130];
    let value = vec![b'v'; 129];
    let fields = [
        key.as_slice(),
        key.as_slice(),
        value.as_slice(),
        value.as_slice(),
    ];
    let entry = observe(1, &state(&first), fields);
    let after_entry = successful(&entry);
    assert_eq!(action(&after_entry), 5);
    assert_eq!(get(&state(&after_entry), 8), 2);
    assert_eq!(get(&state(&after_entry), 16), 64);
    assert_eq!(get(&state(&after_entry), 24), 64);
    // An identical complete state/input is the same pure evaluation.
    assert_eq!(successful(&entry), after_entry);

    let wrong_stage = observe(2, &state(&first), fields);
    malformed_at_all_capacities(&wrong_stage);
    let mut stale_entry = entry;
    stale_entry[320..].copy_from_slice(&state(&after_entry));
    malformed_at_all_capacities(&stale_entry);

    let chunk = observe(2, &state(&after_entry), fields);
    let after_chunk = successful(&chunk);
    assert_eq!(action(&after_chunk), 5);
    assert_eq!(get(&state(&after_chunk), 16), 128);
    assert_eq!(get(&state(&after_chunk), 24), 128);
    let mut stale_chunk = chunk;
    stale_chunk[320..].copy_from_slice(&state(&after_chunk));
    malformed_at_all_capacities(&stale_chunk);

    let last_chunk = observe(2, &state(&after_chunk), fields);
    let mut changed_length = last_chunk;
    put(&mut changed_length, 32, 131);
    malformed_at_all_capacities(&changed_length);
    let mut changed_remaining = last_chunk;
    put(&mut changed_remaining, 8, 1);
    malformed_at_all_capacities(&changed_remaining);

    let next_entry = successful(&last_chunk);
    assert_eq!(next_entry, exact_output(4, [1, 1, 0, 0, 0, 0, 0, 0]));
    let final_entry = observe(1, &state(&next_entry), [b"", b"", b"final", b"final"]);
    let done = successful(&final_entry);
    assert_eq!(done, exact_output(1, [3, 0, 0, 0, 0, 0, 0, 0]));
    let mut repeated_final = final_entry;
    repeated_final[320..].copy_from_slice(&state(&done));
    malformed_at_all_capacities(&repeated_final);
    let mut repeated_begin = begin(2, 2, false);
    repeated_begin[320..].copy_from_slice(&state(&done));
    malformed_at_all_capacities(&repeated_begin);
}

fn wide_observation(offset: u64, length: u64, remaining: u64) -> [u8; INPUT] {
    let mut frame = [0; INPUT];
    frame[..4].copy_from_slice(b"NSV1");
    frame[4] = if offset == 0 { 1 } else { 2 };
    put(&mut frame, 8, remaining);
    put(&mut frame, 16, offset);
    put(&mut frame, 24, offset);
    for at in [32, 40, 48, 56] {
        put(&mut frame, at, length);
    }
    let copied = (length - offset).min(64) as usize;
    for base in [64, 128, 192, 256] {
        frame[base..base + copied].fill(b'x');
    }
    put(&mut frame, 320, if offset == 0 { 1 } else { 2 });
    put(&mut frame, 328, remaining);
    if offset != 0 {
        put(&mut frame, 336, offset);
        put(&mut frame, 344, offset);
        for at in [352, 360, 368, 376] {
            put(&mut frame, at, length);
        }
    }
    frame
}

#[test]
fn raw_chunk_offsets_and_lengths_retain_full_u64_values() {
    let cases = [
        (0, 0, 1, 1, 0, 0),
        (0, 64, 1, 1, 0, 0),
        (0, 65, 1, 5, 1, 64),
        (64, 65, 2, 4, 1, 0),
        (1u64 << 32, (1u64 << 32) + 64, 1, 1, 0, 0),
        (
            1u64 << 63,
            (1u64 << 63) + 65,
            u64::MAX,
            5,
            u64::MAX,
            (1u64 << 63) + 64,
        ),
        (u64::MAX - 63, u64::MAX, 2, 4, 1, 0),
        (u64::MAX - 63, u64::MAX, u64::MAX, 4, u64::MAX - 1, 0),
    ];
    for (offset, length, remaining, tag, next_remaining, next_offset) in cases {
        let actual = successful(&wide_observation(offset, length, remaining));
        let words = match tag {
            1 => [3, 0, 0, 0, 0, 0, 0, 0],
            4 => [1, next_remaining, 0, 0, 0, 0, 0, 0],
            5 => [
                2,
                next_remaining,
                next_offset,
                next_offset,
                length,
                length,
                length,
                length,
            ],
            _ => unreachable!(),
        };
        assert_eq!(actual, exact_output(tag, words));
    }
}

#[test]
fn malformed_precedes_capacity_and_all_unused_spans_remain_unchanged() {
    let first = successful(&begin(1, 1, true));
    let entry = observe(1, &state(&first), [b"k", b"k", b"v", b"v"]);
    let chunk = wide_observation(64, 256, 1);
    let valid_begin = begin(0, u64::MAX, true);
    let mut bad: Vec<Vec<u8>> = Vec::new();
    for length in [0, 1, 3, 7, 63, 319, 383] {
        bad.push(valid_begin[..length].to_vec());
    }
    let mut long = valid_begin.to_vec();
    long.push(0);
    bad.push(long);
    for at in [
        0, 1, 2, 3, 6, 7, 24, 32, 40, 48, 56, 64, 127, 128, 191, 192, 255, 256, 319, 320, 383,
    ] {
        let mut changed = valid_begin;
        changed[at] ^= 1;
        bad.push(changed.to_vec());
    }
    for tag in [3, 255] {
        let mut changed = valid_begin;
        changed[4] = tag;
        bad.push(changed.to_vec());
    }
    for flag in [2, 255] {
        let mut changed = valid_begin;
        changed[5] = flag;
        bad.push(changed.to_vec());
    }
    for phase in [0, 2, 3, u64::MAX] {
        let mut changed = entry;
        put(&mut changed, 320, phase);
        bad.push(changed.to_vec());
    }
    for at in [65, 129, 193, 257] {
        let mut changed = entry;
        changed[at] = 1;
        bad.push(changed.to_vec());
    }
    let mut zero_remaining = entry;
    put(&mut zero_remaining, 8, 0);
    put(&mut zero_remaining, 328, 0);
    bad.push(zero_remaining.to_vec());
    let mut changed_count = entry;
    put(&mut changed_count, 8, 2);
    bad.push(changed_count.to_vec());
    let mut nonzero_entry_state = entry;
    put(&mut nonzero_entry_state, 352, 1);
    bad.push(nonzero_entry_state.to_vec());
    for at in [5, 16, 24] {
        let mut changed = entry;
        changed[at] = 1;
        bad.push(changed.to_vec());
    }
    for tag in [0, 1, 3] {
        let mut changed = chunk;
        changed[4] = tag;
        bad.push(changed.to_vec());
    }
    let mut flagged_chunk = chunk;
    flagged_chunk[5] = 1;
    bad.push(flagged_chunk.to_vec());
    let mut done_state = chunk;
    put(&mut done_state, 320, 3);
    bad.push(done_state.to_vec());
    for offset in [65, 257, u64::MAX] {
        let mut changed = chunk;
        for at in [16, 24, 336, 344] {
            put(&mut changed, at, offset);
        }
        bad.push(changed.to_vec());
    }
    let mut rebound = chunk;
    put(&mut rebound, 32, 255);
    bad.push(rebound.to_vec());
    // Self-consistent raw Chunk states with unequal paired lengths cannot
    // have been emitted by a successful preceding Entry/Chunk.
    for (observed, retained) in [(40, 360), (56, 376)] {
        let mut unreachable = chunk;
        put(&mut unreachable, observed, 255);
        put(&mut unreachable, retained, 255);
        bad.push(unreachable.to_vec());
    }
    bad.push(wide_observation(256, 256, 1).to_vec());

    // Entry length mismatch is a semantic SCHEMA verdict. Bad tail padding
    // must still be checked before that verdict or short-output refusal.
    let unequal_entry = observe(1, &state(&first), [b"aa", b"a", b"value", b"value"]);
    assert_eq!(
        successful(&unequal_entry),
        exact_output(3, [3, 0, 0, 0, 0, 0, 0, 0])
    );
    let mut unequal_with_bad_tail = unequal_entry;
    unequal_with_bad_tail[129] = 1;
    bad.push(unequal_with_bad_tail.to_vec());
    for frame in bad {
        malformed_at_all_capacities(&frame);
    }

    for valid in [&valid_begin, &entry, &chunk, &unequal_entry] {
        for capacity in [0, 1, 7, 8, 63, 64, 71] {
            assert_eq!(raw_call(valid, capacity).status, SHORT);
        }
        for capacity in [72, 73, 104] {
            assert_eq!(raw_call(valid, capacity).status, 0);
        }
    }
}

fn frozen_constructor_oracle(
    current: &BTreeMap<String, String>,
    expected: &BTreeMap<String, String>,
    intent: bool,
    existing_owner_only: bool,
) -> std::result::Result<bool, &'static str> {
    if current.is_empty() {
        if existing_owner_only {
            return Err("PQ_EXISTING_OWNER_INITIALIZED");
        }
        if !intent {
            return Err("INITIALIZATION_INTENT_REQUIRED");
        }
        Ok(false)
    } else {
        if current != expected {
            return Err("SCHEMA");
        }
        Ok(true)
    }
}

#[test]
fn actual_node_adapter_preserves_default_and_ordinary_errors() {
    let maps = fixture_maps();
    for current in &maps {
        for expected in &maps {
            for intent in [false, true] {
                for ordinary in [false, true] {
                    for existing_owner_only in [false, true] {
                        if ordinary && existing_owner_only {
                            continue;
                        }
                        let actual = initialization_schema_is_existing(
                            current,
                            expected,
                            intent,
                            existing_owner_only,
                            ordinary,
                        )
                        .map_err(|error| error.to_string());
                        let wanted = frozen_constructor_oracle(
                            current,
                            expected,
                            intent,
                            existing_owner_only,
                        )
                        .map_err(str::to_owned);
                        assert_eq!(actual, wanted);
                    }
                }
            }
        }
    }
}
