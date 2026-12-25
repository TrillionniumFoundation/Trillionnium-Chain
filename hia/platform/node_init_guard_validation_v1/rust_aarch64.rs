//! Pure HIA verdicts for four observed ordinary initialization guards.
//!
//! Names are represented by their full byte length and the first 26 bytes.
//! Both accepted names fit in that prefix; HIA checks the full length.
//! The bridge performs no filesystem operation, comparison or retry.
#[cfg(not(all(
    target_os = "linux",
    target_arch = "aarch64",
    target_pointer_width = "64"
)))]
compile_error!("Node initialization guard validation requires native Linux AArch64");

use std::io;

const HEADER: usize = 66;
const PREFIX: usize = 26;
const OUTPUT: usize = 8;
const GUARD: usize = 16;
const TAIL: usize = 32;
const SENTINEL: u8 = 0xa7;
const SCRATCH: u8 = 0x4d;

unsafe extern "C" {
    fn trnm_node_init_guards_validate_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum GuardObservation<'a> {
    Workers {
        count: usize,
    },
    Directory {
        directory: bool,
        symlink: bool,
    },
    Entry {
        name: &'a [u8],
        owner_marker_required: bool,
    },
    Inode {
        previous: (u64, u64),
        current: (u64, u64),
    },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum GuardVerdict {
    Accepted,
    Workers,
    Namespace,
    NamespaceNotEmpty,
    NamespaceChanged,
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn word(bytes: &mut [u8; HEADER], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}

fn frame(observation: GuardObservation<'_>) -> [u8; HEADER] {
    let mut bytes = [0; HEADER];
    bytes[..4].copy_from_slice(b"NGV1");
    match observation {
        GuardObservation::Workers { count } => word(&mut bytes, 8, count as u64),
        GuardObservation::Directory { directory, symlink } => {
            bytes[4] = 1;
            bytes[5] = u8::from(directory);
            bytes[6] = u8::from(symlink);
        }
        GuardObservation::Entry {
            name,
            owner_marker_required,
        } => {
            bytes[4] = 2;
            bytes[5] = u8::from(owner_marker_required);
            word(&mut bytes, 8, name.len() as u64);
            let copied = name.len().min(PREFIX);
            bytes[40..40 + copied].copy_from_slice(&name[..copied]);
        }
        GuardObservation::Inode { previous, current } => {
            bytes[4] = 3;
            word(&mut bytes, 8, previous.0);
            word(&mut bytes, 16, previous.1);
            word(&mut bytes, 24, current.0);
            word(&mut bytes, 32, current.1);
        }
    }
    bytes
}

fn decode(bytes: &[u8; OUTPUT], tag: u8) -> io::Result<GuardVerdict> {
    match (tag, u64::from_le_bytes(*bytes)) {
        (0..=3, 0) => Ok(GuardVerdict::Accepted),
        (0, 1) => Ok(GuardVerdict::Workers),
        (1, 2) => Ok(GuardVerdict::Namespace),
        (2, 3) => Ok(GuardVerdict::NamespaceNotEmpty),
        (3, 4) => Ok(GuardVerdict::NamespaceChanged),
        _ => Err(invalid(
            "initialization guard native returned an invalid observation/action pair",
        )),
    }
}

pub fn classify(observation: GuardObservation<'_>) -> io::Result<GuardVerdict> {
    let encoded = frame(observation);
    let mut input = [SENTINEL; GUARD * 2 + HEADER];
    input[GUARD..GUARD + HEADER].copy_from_slice(&encoded);
    let original_input = input;
    let mut output = [SENTINEL; GUARD * 2 + OUTPUT + TAIL];
    let mut scratch = [SCRATCH; GUARD * 2 + TAIL];
    // SAFETY: Passed spans are live, pairwise disjoint and valid for their
    // complete lengths. Native retains no pointer or external resource.
    let result = unsafe {
        trnm_node_init_guards_validate_hia_v1(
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
            "initialization guard native changed an unused or immutable span",
        ));
    }
    if result != 0 {
        if output.iter().any(|&byte| byte != SENTINEL) {
            return Err(invalid(
                "initialization guard native refusal changed output",
            ));
        }
        return Err(invalid(
            "initialization guard native rejected its exact frame or return envelope",
        ));
    }
    let prefix: &[u8; OUTPUT] = output[GUARD..GUARD + OUTPUT]
        .try_into()
        .expect("fixed initialization guard verdict extent");
    decode(prefix, encoded[4])
}
