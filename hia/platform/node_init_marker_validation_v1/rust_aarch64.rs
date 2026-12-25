//! Native state owner for the existing initialization marker intake gate.
//!
//! Node supplies facts from its already opened File. HIA decides whether to
//! read, the excess-byte read bound, and exact canonical-context acceptance.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node marker validation requires native Linux AArch64");

use std::{fs::File, io};

const HEADER: usize = 40;
const GUARD: usize = 16;
const OUTPUT: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_node_init_marker_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MarkerVerdict {
    Accepted,
    Namespace,
    ContextMismatch,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Plan {
    Accepted,
    Namespace,
    ContextMismatch,
    Read(usize),
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn header(phase: u8, mode: u32, links: u64, expected: usize, retained: usize) -> [u8; HEADER] {
    let mut bytes = [0; HEADER];
    bytes[..4].copy_from_slice(b"NMV1");
    bytes[4] = phase;
    bytes[8..16].copy_from_slice(&u64::from(mode).to_le_bytes());
    bytes[16..24].copy_from_slice(&links.to_le_bytes());
    bytes[24..32].copy_from_slice(&(expected as u64).to_le_bytes());
    bytes[32..40].copy_from_slice(&(retained as u64).to_le_bytes());
    bytes
}

fn word(bytes: &[u8]) -> u64 {
    u64::from_le_bytes(bytes.try_into().expect("fixed native word extent"))
}

fn decode_plan(bytes: &[u8; OUTPUT], phase: u8, expected: usize) -> io::Result<Plan> {
    let action = word(&bytes[..8]);
    let limit = word(&bytes[8..]);
    match (phase, action, limit) {
        (0 | 1, 1, 0) => Ok(Plan::Namespace),
        (1, 0, 0) => Ok(Plan::Accepted),
        (1, 2, 0) => Ok(Plan::ContextMismatch),
        (0, 3, limit) => {
            let limit = usize::try_from(limit)
                .map_err(|_| invalid("marker read limit is not representable"))?;
            if expected.checked_add(1) != Some(limit) {
                return Err(invalid(
                    "marker native read limit differs from the complete frame",
                ));
            }
            Ok(Plan::Read(limit))
        }
        _ => Err(invalid("invalid marker native action or phase")),
    }
}

fn invoke(input: &[u8], phase: u8, expected: usize) -> io::Result<Plan> {
    let mut output = [SENTINEL; GUARD * 2 + OUTPUT + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: All spans are live, pairwise disjoint, and extend to the exact
    // passed lengths. Native has no ownership of any allocation or descriptor.
    let result = unsafe {
        trnm_node_init_marker_validate_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr().add(GUARD),
            OUTPUT + TAIL,
            scratch.as_mut_ptr().add(GUARD),
            TAIL,
        )
    };
    if scratch.iter().any(|&b| b != SCRATCH)
        || output[..GUARD].iter().any(|&b| b != SENTINEL)
        || output[GUARD + OUTPUT..].iter().any(|&b| b != SENTINEL)
    {
        return Err(invalid(
            "marker native changed an unused output or scratch span",
        ));
    }
    if result != 0 {
        if output.iter().any(|&b| b != SENTINEL) {
            return Err(invalid("marker native refusal changed output"));
        }
        return Err(invalid(
            "marker native frame or return envelope was rejected",
        ));
    }
    let prefix: &[u8; OUTPUT] = output[GUARD..GUARD + OUTPUT]
        .try_into()
        .expect("fixed native output extent");
    decode_plan(prefix, phase, expected)
}

fn initial(mode: u32, links: u64, expected: usize) -> io::Result<Plan> {
    let mut input = [SENTINEL; HEADER + GUARD * 2];
    input[GUARD..GUARD + HEADER].copy_from_slice(&header(0, mode, links, expected, 0));
    let original = input;
    let result = invoke(&input[GUARD..GUARD + HEADER], 0, expected);
    if input != original {
        return Err(invalid("marker native changed its metadata frame"));
    }
    result
}

fn frame_geometry(expected: usize, retained: usize) -> io::Result<(usize, usize)> {
    let length = HEADER
        .checked_add(expected)
        .and_then(|v| v.checked_add(retained));
    let total = length.and_then(|v| v.checked_add(GUARD * 2));
    match (length, total) {
        (Some(length), Some(total)) => Ok((length, total)),
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "marker context frame extent overflow",
        )),
    }
}

fn finish(mode: u32, links: u64, expected: &[u8], retained: &[u8]) -> io::Result<Plan> {
    let (length, total) = frame_geometry(expected.len(), retained.len())?;
    let mut input = Vec::new();
    input
        .try_reserve_exact(total)
        .map_err(|error| io::Error::new(io::ErrorKind::OutOfMemory, error))?;
    input.resize(total, SENTINEL);
    let original_header = header(1, mode, links, expected.len(), retained.len());
    input[GUARD..GUARD + HEADER].copy_from_slice(&original_header);
    let expected_at = GUARD + HEADER;
    let retained_at = expected_at + expected.len();
    input[expected_at..retained_at].copy_from_slice(expected);
    input[retained_at..GUARD + length].copy_from_slice(retained);
    let result = invoke(&input[GUARD..GUARD + length], 1, expected.len());
    if input[..GUARD].iter().any(|&b| b != SENTINEL)
        || input[GUARD + length..].iter().any(|&b| b != SENTINEL)
        || input[GUARD..expected_at] != original_header
        || input[expected_at..retained_at] != *expected
        || input[retained_at..GUARD + length] != *retained
    {
        return Err(invalid("marker native changed its context frame"));
    }
    result
}

/// Retained result of the metadata/read phase, without a borrow of the File.
///
/// Only `prepare` can create this state. Node owns the File and closes it
/// before consuming this state through `finish`.
#[derive(Debug)]
pub struct MarkerRead<'a> {
    state: ReadState<'a>,
}

#[derive(Debug)]
enum ReadState<'a> {
    Namespace,
    Context {
        mode: u32,
        links: u64,
        expected: &'a [u8],
        retained: Vec<u8>,
    },
}

impl MarkerRead<'_> {
    /// Complete the HIA context phase after the caller's File ownership boundary.
    ///
    /// A Namespace plan has no read or context phase. Read failures never
    /// create this state, so they precede every context verdict.
    pub fn finish(self) -> io::Result<MarkerVerdict> {
        let plan = match self.state {
            ReadState::Namespace => return Ok(MarkerVerdict::Namespace),
            ReadState::Context {
                mode,
                links,
                expected,
                retained,
            } => finish(mode, links, expected, &retained)?,
        };
        match plan {
            Plan::Accepted => Ok(MarkerVerdict::Accepted),
            Plan::Namespace => Ok(MarkerVerdict::Namespace),
            Plan::ContextMismatch => Ok(MarkerVerdict::ContextMismatch),
            Plan::Read(_) => Err(invalid("marker completed state requested another read")),
        }
    }
}

/// Execute only the metadata/read phase on the already opened marker.
///
/// The fd facts must come from the caller's metadata on this same File. HIA
/// either refuses Namespace without reading, or supplies the complete excess-
/// byte limit. This function borrows the shared file offset and never closes,
/// seeks or retains a borrow of the File. The caller may drop its File before
/// consuming the returned state with `MarkerRead::finish`.
pub fn prepare<'a>(
    file: &mut File,
    mode: u32,
    links: u64,
    expected: &'a [u8],
) -> io::Result<MarkerRead<'a>> {
    let limit = match initial(mode, links, expected.len())? {
        Plan::Namespace => {
            return Ok(MarkerRead {
                state: ReadState::Namespace,
            })
        }
        Plan::Read(limit) => limit,
        _ => return Err(invalid("marker initial state did not produce a read plan")),
    };
    let retained = crate::node_init_io::read_prefix(file, limit)?;
    Ok(MarkerRead {
        state: ReadState::Context {
            mode,
            links,
            expected,
            retained,
        },
    })
}

#[cfg(test)]
mod framing_tests {
    use super::*;

    #[test]
    fn metadata_frame_keeps_full_mode_links_and_lengths() {
        let h = header(0, u32::MAX, u64::MAX, usize::MAX - 1, 0);
        assert_eq!(&h[..4], b"NMV1");
        assert_eq!(&h[4..8], &[0; 4]);
        assert_eq!(word(&h[8..16]), u64::from(u32::MAX));
        assert_eq!(word(&h[16..24]), u64::MAX);
        assert_eq!(word(&h[24..32]), u64::MAX - 1);
        assert_eq!(word(&h[32..40]), 0);
    }

    #[test]
    fn decoder_rejects_cross_phase_actions_limits_and_unknown_values() {
        for phase in [0, 1, 2, u8::MAX] {
            for action in [0, 1, 2, 3, 4, u32::MAX as u64, u64::MAX] {
                for limit in [0, 1, 235, 236, u64::MAX] {
                    let mut raw = [0; OUTPUT];
                    raw[..8].copy_from_slice(&action.to_le_bytes());
                    raw[8..].copy_from_slice(&limit.to_le_bytes());
                    let valid = matches!(
                        (phase, action, limit),
                        (0 | 1, 1, 0) | (1, 0 | 2, 0) | (0, 3, 235)
                    );
                    assert_eq!(
                        decode_plan(&raw, phase, 234).is_ok(),
                        valid,
                        "{phase}/{action}/{limit}"
                    );
                }
            }
        }
    }

    #[test]
    fn frame_geometry_checks_extents_without_business_caps() {
        assert_eq!(frame_geometry(0, 0).unwrap(), (40, 72));
        assert_eq!(
            frame_geometry(17 * 1024 * 1024, 235).unwrap().0,
            17 * 1024 * 1024 + 275
        );
        for pair in [(usize::MAX, 0), (0, usize::MAX), (usize::MAX - 71, 0)] {
            assert!(frame_geometry(pair.0, pair.1).is_err());
        }
        assert_eq!(frame_geometry(usize::MAX - 72, 0).unwrap().1, usize::MAX);
    }
}
