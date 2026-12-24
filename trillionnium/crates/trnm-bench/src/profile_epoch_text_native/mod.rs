//! Existing HIA BTXT0001 operation zero for one public u64 decimal.
//! No paths, clock, descriptors, filesystem or report owner enter this ABI.

const G: usize = 16;
const INPUT: usize = 40;
const OUTPUT: usize = 48;
const WORK: usize = 16;
const CANARY: u8 = 0xa5;

unsafe extern "C" {
    fn trnm_bench_profile_epoch_text_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn contract_error() -> std::io::Error {
    std::io::Error::new(
        std::io::ErrorKind::InvalidData,
        "profile epoch text native contract",
    )
}

fn decode(epoch: u64, status: u32, reply: &[u8]) -> std::io::Result<String> {
    if status != 0 || reply.len() != OUTPUT {
        return Err(contract_error());
    }
    let n = u64::from_le_bytes(reply[..8].try_into().map_err(|_| contract_error())?);
    if !(1..=20).contains(&n) {
        return Err(contract_error());
    }
    let n = n as usize;
    let text = &reply[8..8 + n];
    if !text.iter().all(u8::is_ascii_digit)
        || (n > 1 && text[0] == b'0')
        || reply[8 + n..].iter().any(|&b| b != CANARY)
    {
        return Err(contract_error());
    }
    let text = std::str::from_utf8(text).map_err(|_| contract_error())?;
    if text.parse::<u64>().ok() != Some(epoch) {
        return Err(contract_error());
    }
    Ok(text.into())
}

pub(super) fn format_epoch(epoch: u64) -> std::io::Result<String> {
    let mut input = [CANARY; G + INPUT + G];
    let descriptor = &mut input[G..G + INPUT];
    descriptor.fill(0);
    descriptor[..8].copy_from_slice(b"BTXT0001");
    descriptor[16..24].copy_from_slice(&epoch.to_le_bytes());
    let before = input;
    let mut output = [CANARY; G + OUTPUT + G];
    let mut work = [CANARY; G + WORK + G];
    // SAFETY: build.rs pins the exact x64 borrowed text object. The original
    // owner supplies only a scalar epoch, and the three live buffers are
    // disjoint, bounded and synchronous. The output and all canaries are
    // checked, and the text entry must preserve the entire scratch buffer.
    let status = unsafe {
        trnm_bench_profile_epoch_text_hia_v1(
            input[G..G + INPUT].as_ptr(),
            INPUT,
            output[G..G + OUTPUT].as_mut_ptr(),
            OUTPUT,
            work[G..G + WORK].as_mut_ptr(),
            WORK,
        )
    };
    if input != before
        || output[..G]
            .iter()
            .chain(&output[G + OUTPUT..])
            .any(|&b| b != CANARY)
        || work.iter().any(|&b| b != CANARY)
    {
        return Err(contract_error());
    }
    decode(epoch, status, &output[G..G + OUTPUT])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn reply(text: &[u8]) -> [u8; OUTPUT] {
        let mut response = [CANARY; OUTPUT];
        response[..8].copy_from_slice(&(text.len() as u64).to_le_bytes());
        response[8..8 + text.len()].copy_from_slice(text);
        response
    }

    #[test]
    fn selected_actual_epoch_text_matches_original_decimal_boundaries() {
        let mut values = vec![0, 1, 9, 10, 99, 100, u64::MAX];
        for power in 1..=19 {
            let pivot = 10u64.pow(power);
            values.extend([pivot - 1, pivot, pivot + 1]);
        }
        for value in values {
            assert_eq!(format_epoch(value).unwrap(), value.to_string());
        }
    }

    #[test]
    fn positive_reply_canonical_width_identity_and_tail_required() {
        assert_eq!(decode(0, 0, &reply(b"0")).unwrap(), "0");
        assert_eq!(
            decode(u64::MAX, 0, &reply(b"18446744073709551615")).unwrap(),
            u64::MAX.to_string()
        );
        assert!(decode(1, 0, &[CANARY; OUTPUT]).is_err());
        assert!(decode(1, 1, &reply(b"1")).is_err());
        for bad in [
            b"".as_slice(),
            b"01",
            b"+1",
            b"1x",
            b"2",
            b"18446744073709551616",
        ] {
            assert!(decode(1, 0, &reply(bad)).is_err());
        }
        let mut bad = reply(b"1");
        bad[9] = b'x';
        assert!(decode(1, 0, &bad).is_err());
    }
}
