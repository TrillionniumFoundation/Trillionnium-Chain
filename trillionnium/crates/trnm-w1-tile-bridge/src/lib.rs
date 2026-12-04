#![deny(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]

//! Fixed borrowed-array bridge for the pinned experimental Selfhost object.
pub const FRAME_BYTES: usize = 768;
pub const FRAGMENT_BYTES: usize = 256;
#[cfg(trnm_w1_selfhost_linked)]
const SCRATCH_BYTES: usize = 19;
#[cfg(trnm_w1_selfhost_linked)]
const Q: u32 = 4_294_967_291;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TileFailure {
    Unavailable,
    NativeStatus(u64),
    ScratchIntegrity,
    FragmentIntegrity,
}

#[cfg(trnm_w1_selfhost_linked)]
#[allow(unsafe_code)]
mod ffi {
    use super::{FRAGMENT_BYTES, FRAME_BYTES, SCRATCH_BYTES};

    unsafe extern "C" {
        fn trnm_w1_tile_selfhost_v1(
            input: *const u8,
            input_len: u64,
            output: *mut u8,
            output_len: u64,
            scratch: *mut u8,
            scratch_len: u64,
        ) -> u64;
    }

    pub(super) fn call(
        frame: &[u8; FRAME_BYTES],
        fragment: &mut [u8; FRAGMENT_BYTES],
        scratch: &mut [u8; SCRATCH_BYTES],
    ) -> u64 {
        // SAFETY: build.rs pins the only linked archive and the audited
        // synchronous entry borrows these three disjoint fixed spans.
        unsafe {
            trnm_w1_tile_selfhost_v1(
                frame.as_ptr(),
                FRAME_BYTES as u64,
                fragment.as_mut_ptr(),
                FRAGMENT_BYTES as u64,
                scratch.as_mut_ptr(),
                SCRATCH_BYTES as u64,
            )
        }
    }
}

#[cfg(trnm_w1_selfhost_linked)]
pub fn tile(frame: &[u8; FRAME_BYTES]) -> Result<[u8; FRAGMENT_BYTES], TileFailure> {
    let mut fragment = [0xa5; FRAGMENT_BYTES];
    let mut scratch = [0x5a; SCRATCH_BYTES];
    let status = ffi::call(frame, &mut fragment, &mut scratch);
    if scratch != [0x5a; SCRATCH_BYTES] {
        return Err(TileFailure::ScratchIntegrity);
    }
    if status != 0 {
        return Err(TileFailure::NativeStatus(status));
    }
    if fragment
        .chunks_exact(4)
        .any(|w| u32::from_le_bytes([w[0], w[1], w[2], w[3]]) >= Q)
    {
        return Err(TileFailure::FragmentIntegrity);
    }
    Ok(fragment)
}

#[cfg(not(trnm_w1_selfhost_linked))]
pub fn tile(_frame: &[u8; FRAME_BYTES]) -> Result<[u8; FRAGMENT_BYTES], TileFailure> {
    Err(TileFailure::Unavailable)
}
