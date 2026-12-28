//! Typed borrowed transport and standard-error reconstruction for the HIA parser.

use std::error::Error;
use std::fmt;

pub type IdentityResult<T> = Result<T, Box<dyn Error + Send + Sync>>;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Identity {
    pub pid: u32,
    pub parent: u32,
    pub group: u32,
    pub starttime: u64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct InvalidNativeIdentity;

impl fmt::Display for InvalidNativeIdentity {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("native proc identity ABI integrity failure")
    }
}

impl Error for InvalidNativeIdentity {}

unsafe extern "C" {
    fn trnm_worker_proc_identity_hia_v1(
        input: *const u8,
        input_length: usize,
        output: *mut u8,
        output_length: usize,
        scratch: *mut u8,
        scratch_length: usize,
    ) -> u32;
}

/// Parse the original bounded proc bytes with one genuine HIA call.
pub fn parse_identity(bytes: &[u8]) -> IdentityResult<Identity> {
    let mut output = [0xa5_u8; 37];
    let mut scratch = [0x6c_u8; 19];
    // SAFETY: the source-bound object implements this six-word borrowed ABI.
    // The three spans are live, disjoint and valid for their stated lengths.
    // The synchronous entry retains no pointers and uses no external owner.
    let status = unsafe {
        trnm_worker_proc_identity_hia_v1(
            bytes.as_ptr(),
            bytes.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    if output[20..] != [0xa5; 17]
        || scratch != [0x6c; 19]
        || (status != 0 && output[..20] != [0xa5; 20])
    {
        return Err(InvalidNativeIdentity.into());
    }
    match status {
        0 => Ok(Identity {
            pid: u32::from_le_bytes(output[0..4].try_into().unwrap()),
            parent: u32::from_le_bytes(output[4..8].try_into().unwrap()),
            group: u32::from_le_bytes(output[8..12].try_into().unwrap()),
            starttime: u64::from_le_bytes(output[12..20].try_into().unwrap()),
        }),
        // Recover standard error metadata only after the native refusal.
        1 => match std::str::from_utf8(bytes) {
            Err(error) => Err(error.into()),
            Ok(_) => Err(InvalidNativeIdentity.into()),
        },
        2 => Err("worker proc stat shape".into()),
        3 => Err("worker proc pid".into()),
        4 => Err("".parse::<u64>().unwrap_err().into()),
        5 => Err("x".parse::<u64>().unwrap_err().into()),
        6 => Err("18446744073709551616".parse::<u64>().unwrap_err().into()),
        7 => Err("worker proc stat fields".into()),
        100 => Err("worker proc input limit".into()),
        _ => Err(InvalidNativeIdentity.into()),
    }
}
