//! Pure HIA classification of ordinary initialization schema maps.
//!
//! Node owns both normalized maps. This bridge only serializes observations,
//! retains the private HIA continuation, and verifies transport coverage.
//! It does not compare schema contents.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node schema initialization requires native Linux AArch64");

use std::collections::BTreeMap;
use std::io;

const INPUT: usize = 384;
const OUTPUT: usize = 72;
const STATE: usize = 64;
const STATE_AT: usize = 320;
const CHUNK: usize = 64;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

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

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SchemaVerdict {
    NeedsInitialization,
    Existing,
    IntentRequired,
    SchemaMismatch,
}

enum Action {
    Terminal(SchemaVerdict),
    NextEntry,
    NextChunk,
}

// Private, with no Clone/Copy or public resume constructor. Only the HIA
// result supplies a continuation inside one complete classify call.
struct Continuation {
    action: Action,
    state: [u8; STATE],
}

struct Entry<'a> {
    remaining: u64,
    fields: [&'a [u8]; 4],
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn word(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}

fn read_word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .expect("fixed schema transport word"),
    )
}

fn state_word(state: &[u8; STATE], index: usize) -> u64 {
    read_word(state, index * 8)
}

fn decode(bytes: &[u8; OUTPUT], request: u8) -> io::Result<Continuation> {
    let action = match (request, read_word(bytes, 0)) {
        (0, 0) => Action::Terminal(SchemaVerdict::NeedsInitialization),
        (1 | 2, 1) => Action::Terminal(SchemaVerdict::Existing),
        (0, 2) => Action::Terminal(SchemaVerdict::IntentRequired),
        (0..=2, 3) => Action::Terminal(SchemaVerdict::SchemaMismatch),
        (0..=2, 4) => Action::NextEntry,
        (1 | 2, 5) => Action::NextChunk,
        _ => {
            return Err(invalid(
                "schema native returned an invalid request/action pair",
            ))
        }
    };
    let state: [u8; STATE] = bytes[8..]
        .try_into()
        .expect("fixed schema continuation extent");
    let valid = match &action {
        Action::Terminal(_) => {
            state_word(&state, 0) == 3 && state[8..].iter().all(|&byte| byte == 0)
        }
        Action::NextEntry => {
            state_word(&state, 0) == 1
                && state_word(&state, 1) != 0
                && state[16..].iter().all(|&byte| byte == 0)
        }
        Action::NextChunk => {
            state_word(&state, 0) == 2
                && state_word(&state, 1) != 0
                && (state_word(&state, 2) != 0 || state_word(&state, 3) != 0)
        }
    };
    if !valid {
        return Err(invalid(
            "schema native returned a noncanonical continuation",
        ));
    }
    Ok(Continuation { action, state })
}

fn invoke(encoded: &[u8; INPUT]) -> io::Result<Continuation> {
    let mut input = [SENTINEL; GUARD * 2 + INPUT];
    input[GUARD..GUARD + INPUT].copy_from_slice(encoded);
    let original_input = input;
    let mut output = [SENTINEL; GUARD * 2 + OUTPUT + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: Passed spans are live, pairwise disjoint and valid for all
    // advertised lengths. Native retains no pointer or external resource.
    let result = unsafe {
        trnm_node_init_schema_validate_hia_v1(
            input.as_ptr().add(GUARD),
            INPUT,
            output.as_mut_ptr().add(GUARD),
            OUTPUT + TAIL,
            scratch.as_mut_ptr().add(GUARD),
            TAIL,
        )
    };
    if input != original_input
        || scratch.iter().any(|&byte| byte != SCRATCH)
        || output[..GUARD].iter().any(|&byte| byte != SENTINEL)
        || output[GUARD + OUTPUT..]
            .iter()
            .any(|&byte| byte != SENTINEL)
    {
        return Err(invalid("schema native changed an unused or immutable span"));
    }
    if result != 0 {
        if output.iter().any(|&byte| byte != SENTINEL) {
            return Err(invalid("schema native refusal changed output"));
        }
        return Err(invalid(
            "schema native rejected its exact frame or return envelope",
        ));
    }
    let prefix: &[u8; OUTPUT] = output[GUARD..GUARD + OUTPUT]
        .try_into()
        .expect("fixed schema native result extent");
    decode(prefix, encoded[4])
}

fn begin_frame(current_count: usize, expected_count: usize, intent: bool) -> [u8; INPUT] {
    let mut frame = [0; INPUT];
    frame[..4].copy_from_slice(b"NSV1");
    frame[5] = u8::from(intent);
    word(&mut frame, 8, current_count as u64);
    word(&mut frame, 16, expected_count as u64);
    frame
}

// End offsets record exactly which borrowed bytes were supplied. Coverage
// checks do not compare the current and expected schema content.
fn entry_frame(
    request: u8,
    state: &[u8; STATE],
    entry: &Entry<'_>,
) -> io::Result<([u8; INPUT], [u64; 4])> {
    let mut frame = [0; INPUT];
    frame[..4].copy_from_slice(b"NSV1");
    frame[4] = request;
    word(&mut frame, 8, entry.remaining);
    word(&mut frame, 16, state_word(state, 2));
    word(&mut frame, 24, state_word(state, 3));
    let mut ends = [0; 4];
    for (index, bytes) in entry.fields.iter().enumerate() {
        word(&mut frame, 32 + index * 8, bytes.len() as u64);
        let offset = state_word(state, if index < 2 { 2 } else { 3 });
        let start = usize::try_from(offset)
            .map_err(|_| invalid("schema native offset does not fit the host"))?;
        let suffix = bytes
            .get(start..)
            .ok_or_else(|| invalid("schema native offset exceeds the borrowed field"))?;
        let copied = suffix.len().min(CHUNK);
        let at = 64 + index * CHUNK;
        frame[at..at + copied].copy_from_slice(&suffix[..copied]);
        ends[index] = offset + copied as u64;
    }
    frame[STATE_AT..].copy_from_slice(state);
    Ok((frame, ends))
}

fn fields_complete(entry: &Entry<'_>, ends: &[u64; 4]) -> bool {
    entry
        .fields
        .iter()
        .zip(ends)
        .all(|(bytes, end)| bytes.len() as u64 == *end)
}

/// Classify one pair of already-observed normalized schema maps.
///
/// Empty/current intent and complete nonempty equality are decided by HIA.
/// The private continuation is not returned to the caller.
pub fn classify(
    current: &BTreeMap<String, String>,
    expected: &BTreeMap<String, String>,
    intent: bool,
) -> io::Result<SchemaVerdict> {
    let mut continuation = invoke(&begin_frame(current.len(), expected.len(), intent))?;
    let mut current_pairs = current.iter();
    let mut expected_pairs = expected.iter();
    let mut retained: Option<Entry<'_>> = None;
    let mut supplied_ends = [0; 4];
    loop {
        match &continuation.action {
            Action::Terminal(SchemaVerdict::Existing) => {
                let entry = retained
                    .as_ref()
                    .ok_or_else(|| invalid("schema native completed before an entry"))?;
                if entry.remaining != 1
                    || current_pairs.len() != 0
                    || expected_pairs.len() != 0
                    || !fields_complete(entry, &supplied_ends)
                {
                    return Err(invalid("schema native completed with unconsumed input"));
                }
                return Ok(SchemaVerdict::Existing);
            }
            Action::Terminal(verdict) => return Ok(*verdict),
            Action::NextEntry => {
                if let Some(entry) = retained.as_ref() {
                    if !fields_complete(entry, &supplied_ends) {
                        return Err(invalid("schema native skipped an unfinished entry"));
                    }
                }
                let remaining = state_word(&continuation.state, 1);
                if remaining != current_pairs.len() as u64
                    || remaining != expected_pairs.len() as u64
                {
                    return Err(invalid(
                        "schema native entry count is not the iterator position",
                    ));
                }
                let (current_key, current_value) = current_pairs
                    .next()
                    .ok_or_else(|| invalid("schema native requested an absent current entry"))?;
                let (expected_key, expected_value) = expected_pairs
                    .next()
                    .ok_or_else(|| invalid("schema native requested an absent expected entry"))?;
                let entry = Entry {
                    remaining,
                    fields: [
                        current_key.as_bytes(),
                        expected_key.as_bytes(),
                        current_value.as_bytes(),
                        expected_value.as_bytes(),
                    ],
                };
                let (frame, ends) = entry_frame(1, &continuation.state, &entry)?;
                retained = Some(entry);
                supplied_ends = ends;
                continuation = invoke(&frame)?;
            }
            Action::NextChunk => {
                let entry = retained
                    .as_ref()
                    .ok_or_else(|| invalid("schema native requested a chunk before an entry"))?;
                let key = state_word(&continuation.state, 2);
                let value = state_word(&continuation.state, 3);
                if state_word(&continuation.state, 1) != entry.remaining
                    || key != supplied_ends[0]
                    || key != supplied_ends[1]
                    || value != supplied_ends[2]
                    || value != supplied_ends[3]
                    || fields_complete(entry, &supplied_ends)
                    || entry.fields.iter().enumerate().any(|(index, bytes)| {
                        state_word(&continuation.state, index + 4) != bytes.len() as u64
                    })
                {
                    return Err(invalid(
                        "schema native repeated, skipped or rebound a chunk",
                    ));
                }
                let (frame, ends) = entry_frame(2, &continuation.state, entry)?;
                supplied_ends = ends;
                continuation = invoke(&frame)?;
            }
        }
    }
}
