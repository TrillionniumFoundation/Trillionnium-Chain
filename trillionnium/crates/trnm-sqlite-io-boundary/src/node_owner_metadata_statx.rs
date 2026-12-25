//! Native device and inode observation of a borrowed owner File.
//!
//! HIA owns statx, availability probing, fstat fallback and field extraction.
//! This module owns a separate process-wide availability cache. It does not
//! share the Rust standard library's private statx cache or its call history.
//! Rust keeps the descriptor alive and validates the public ABI.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node owner metadata HIA requires native Linux x86_64");

use std::{
    fs::File,
    io,
    os::fd::AsRawFd,
    sync::atomic::{AtomicU8, Ordering},
};

static AVAILABILITY: AtomicU8 = AtomicU8::new(0);

const GUARD: u64 = 0x932b_a170_5ec4_d68f;
const UNWRITTEN: u64 = u64::MAX;
const CONTRACT_FAILURE: u64 = 0x1_0000_0001;

unsafe extern "C" {
    fn trnm_node_owner_metadata_statx_hia_v1(
        fd: i32,
        availability: *mut u8,
        metadata: *mut u64,
    ) -> u64;
}

/// The two complete identity fields consumed by the ordinary namespace owner guard.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct OwnerMetadata {
    device: u64,
    inode: u64,
}

impl OwnerMetadata {
    pub fn dev(self) -> u64 {
        self.device
    }

    pub fn ino(self) -> u64 {
        self.inode
    }
}

fn invalid_abi(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

/// Observe the same live descriptor without opening, closing or seeking it.
pub fn observe(file: &File) -> io::Result<OwnerMetadata> {
    let mut words = [GUARD, UNWRITTEN, UNWRITTEN, GUARD];
    // SAFETY: File is borrowed for the full call. The two-u64 output span is
    // live, aligned and disjoint from the native stack. Its adjacent guards
    // are not part of the writable span. Native never owns the descriptor.
    // AVAILABILITY remains live and is accessed by native x86-64 atomic byte
    // loads/stores with relaxed ordering; no non-atomic Rust access exists.
    let status = unsafe {
        trnm_node_owner_metadata_statx_hia_v1(
            file.as_raw_fd(),
            AVAILABILITY.as_ptr(),
            words.as_mut_ptr().add(1),
        )
    };
    if AVAILABILITY.load(Ordering::Relaxed) > 2 {
        return Err(invalid_abi(
            "native owner metadata invalid availability state",
        ));
    }
    if words[0] != GUARD || words[3] != GUARD {
        return Err(invalid_abi("native owner metadata crossed its output span"));
    }
    if status != 0 {
        if words[1] != UNWRITTEN || words[2] != UNWRITTEN {
            return Err(invalid_abi("failed native owner metadata published fields"));
        }
        return match status {
            1..=4095 => Err(io::Error::from_raw_os_error(status as i32)),
            CONTRACT_FAILURE => Err(invalid_abi("native owner metadata contract failure")),
            _ => Err(invalid_abi("invalid native owner metadata status")),
        };
    }
    Ok(OwnerMetadata {
        device: words[1],
        inode: words[2],
    })
}
