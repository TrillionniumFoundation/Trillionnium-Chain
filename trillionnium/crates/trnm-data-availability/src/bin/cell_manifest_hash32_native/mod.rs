//! Explicit, development-only native decoder for the read-only manifest command.
//! Authentication, signing, other digest callers and store verification are not selected.
use trnm_data_availability::cell::{CellDigestV1, CellErrorV1, CellResultV1};

const GUARD: usize = 16;
const WIDTH: usize = 32;
const CANARY: u8 = 0xa5;
const SCRATCH: [u8; 9] = [0x5a; 9];

unsafe extern "C" {
    fn trnm_manifest_hash32_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

pub(super) fn decode(text: &str) -> CellResultV1<CellDigestV1> {
    let mut guarded = [CANARY; GUARD + WIDTH + GUARD];
    let mut scratch = SCRATCH;
    let output = &mut guarded[GUARD..GUARD + WIDTH];
    // SAFETY: build.rs pins exact source, caller, archive, compiler and target.
    // This native entry is synchronous, has only read access to the supplied
    // input, and mutates at most the supplied disjoint output and scratch spans.
    // The trusted fixed archive contains no external symbol reference.
    let status = unsafe {
        trnm_manifest_hash32_hia_v1(
            text.as_ptr(),
            text.len(),
            output.as_mut_ptr(),
            output.len(),
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    let invalid_contract = CellErrorV1::Invalid("manifest hash32 native contract");
    if guarded[..GUARD] != [CANARY; GUARD]
        || guarded[GUARD + WIDTH..] != [CANARY; GUARD]
        || scratch != SCRATCH
    {
        return Err(invalid_contract);
    }
    match status {
        0 => guarded[GUARD..GUARD + WIDTH]
            .try_into()
            .map_err(|_| invalid_contract),
        1..=3 if guarded == [CANARY; GUARD + WIDTH + GUARD] => {
            Err(CellErrorV1::Invalid("canonical digest"))
        }
        _ => Err(invalid_contract),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use trnm_data_availability::cell::parse_digest;

    fn same(value: &str) {
        assert_eq!(
            decode(value).map_err(|e| e.to_string()),
            parse_digest(value).map_err(|e| e.to_string()),
            "{value:?}"
        );
    }

    #[test]
    fn exact_rust_manifest_decoder_parity() {
        for position in 0..64 {
            for byte in 0..=127u8 {
                let mut text = [b'0'; 64];
                text[position] = byte;
                same(std::str::from_utf8(&text).unwrap());
            }
        }
        for n in 0..=130 {
            for alphabet in ["0", "A", "g"] {
                same(&alphabet.repeat(n));
            }
        }
        for byte in 0..=255u8 {
            same(&format!("{byte:02x}").repeat(32));
        }
        for text in [
            "é".repeat(32),
            "𐀀".repeat(16),
            format!("A{}g", "0".repeat(62)),
            format!("g{}A", "0".repeat(62)),
        ] {
            same(&text);
        }
    }
}
