//! Pure HIA verdict for one observed initialization pathname metadata result.
//!
//! The caller performs symlink_metadata once and retains the original error.
//! This boundary owns no path, descriptor, metadata object or filesystem call.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node pathname validation requires native Linux AArch64");

use std::io;

const HEADER: usize = 16;
const OUTPUT: usize = 8;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_node_init_path_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

/// Facts from exactly one completed symlink_metadata call.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PathObservation {
    Metadata {
        regular: bool,
        symlink: bool,
        links: u64,
    },
    IoError {
        not_found: bool,
    },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PathVerdict {
    Accepted,
    Namespace,
    PropagateIo,
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn frame(observation: PathObservation) -> [u8; HEADER] {
    let mut bytes = [0; HEADER];
    bytes[..4].copy_from_slice(b"NPV1");
    match observation {
        PathObservation::Metadata {
            regular,
            symlink,
            links,
        } => {
            bytes[5] = u8::from(regular);
            bytes[6] = u8::from(symlink);
            bytes[8..16].copy_from_slice(&links.to_le_bytes());
        }
        PathObservation::IoError { not_found } => {
            bytes[4] = 1;
            bytes[7] = u8::from(not_found);
        }
    }
    bytes
}

fn decode(bytes: &[u8; OUTPUT], observation_tag: u8) -> io::Result<PathVerdict> {
    let action = u64::from_le_bytes(*bytes);
    match (observation_tag, action) {
        (0 | 1, 0) => Ok(PathVerdict::Accepted),
        (0, 1) => Ok(PathVerdict::Namespace),
        (1, 2) => Ok(PathVerdict::PropagateIo),
        _ => Err(invalid(
            "pathname native returned an invalid observation/action pair",
        )),
    }
}

/// Ask HIA for the verdict without re-evaluating the namespace predicate.
///
/// ErrorKind::NotFound and the metadata accessors are encoded as observations.
/// Only HIA combines those observations into a policy decision. The original
/// io::Error remains with the caller and is moved unchanged on PropagateIo.
pub fn classify(observation: PathObservation) -> io::Result<PathVerdict> {
    let encoded = frame(observation);
    let mut input = [SENTINEL; GUARD * 2 + HEADER];
    input[GUARD..GUARD + HEADER].copy_from_slice(&encoded);
    let original_input = input;
    let mut output = [SENTINEL; GUARD * 2 + OUTPUT + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: All passed spans are live, pairwise disjoint and valid for their
    // complete lengths. Native owns no allocation or external resource.
    let result = unsafe {
        trnm_node_init_path_validate_hia_v1(
            input.as_ptr().add(GUARD),
            HEADER,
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
        return Err(invalid(
            "pathname native changed an unused or immutable span",
        ));
    }
    if result != 0 {
        if output.iter().any(|&byte| byte != SENTINEL) {
            return Err(invalid("pathname native refusal changed output"));
        }
        return Err(invalid(
            "pathname native rejected its exact frame or return envelope",
        ));
    }
    let prefix: &[u8; OUTPUT] = output[GUARD..GUARD + OUTPUT]
        .try_into()
        .expect("fixed pathname verdict extent");
    decode(prefix, encoded[4])
}
