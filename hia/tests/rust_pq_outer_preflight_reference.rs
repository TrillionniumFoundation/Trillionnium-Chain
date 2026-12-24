// Only the actual locked trnm-protocol public entry provides the result.
use std::io::{self, Read, Write};
use trnm_protocol::pq_frame::{
    PqFrameError, PqFrameExpectation, preflight_unverified,
};
fn word(data: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(data[at..at + 8].try_into().unwrap())
}
fn main() -> io::Result<()> {
    let mut rows = Vec::new();
    io::stdin().read_to_end(&mut rows)?;
    let mut next = rows.as_slice();
    let mut out = io::stdout().lock();
    while !next.is_empty() {
        let frame_size = word(next, 0) as usize;
        let payload_size = word(next, 8) as usize;
        let descriptor = &next[16..152];
        let frame = &next[152..152 + frame_size];
        let payload = &next[152 + frame_size..152 + frame_size + payload_size];
        next = &next[152 + frame_size + payload_size..];
        let expected = PqFrameExpectation {
            purpose: descriptor[0],
            network: descriptor[8..40].try_into().unwrap(),
            owner_context: descriptor[40..72].try_into().unwrap(),
            signer_key_id: descriptor[72..104].try_into().unwrap(),
            owner_generation: word(descriptor, 104),
            operation_sequence: word(descriptor, 112),
            expires_at: word(descriptor, 120),
            now: word(descriptor, 128),
            payload,
        };
        let code = match preflight_unverified(frame, &expected) {
            Ok(observed) => {
                let s = observed.unsigned_statement();
                let z = observed.unverified_signature();
                let start = frame.as_ptr() as usize;
                let first = s.as_ptr() as usize - start;
                let second = z.as_ptr() as usize - start;
                out.write_all(&[0])?;
                for n in [first, s.len(), second, z.len()] {
                    out.write_all(&(n as u32).to_le_bytes())?;
                }
                out.write_all(s)?;
                out.write_all(z)?;
                continue;
            }
            Err(PqFrameError::FrameLength) => 1,
            Err(PqFrameError::HeaderVersionAlgorithm) => 2,
            Err(PqFrameError::PurposeOrReserved) => 3,
            Err(PqFrameError::ContextOrIdentity) => 4,
            Err(PqFrameError::LifetimeOrSequence) => 5,
            Err(PqFrameError::Expired) => 6,
            Err(PqFrameError::PayloadSize) => 7,
            Err(PqFrameError::PayloadDigest) => 8,
            Err(PqFrameError::SignatureLength) => 9,
            Err(PqFrameError::PublicKeyDer) => 10,
        };
        out.write_all(&[code])?;
    }
    Ok(())
}
