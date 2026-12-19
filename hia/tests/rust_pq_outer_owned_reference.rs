// The original portable public verifier is the only authenticated oracle.
use std::fs::File;
use std::io::{self, Read, Write};
use trnm_crypto_primitives::pq_auth::{PqNativeError, PqNativeSigningKey, PqNativeVerifier};
use trnm_protocol::pq_frame::{
    PqFrameError, PqFrameExpectation, ml_dsa_65_key_id_from_spki, payload_commitment,
};
use zeroize::Zeroizing;

fn expected<'a>(pin_data: &[u8], payload: &'a [u8]) -> PqFrameExpectation<'a> {
    let word = |n| u64::from_le_bytes(pin_data[n..n + 8].try_into().unwrap());
    PqFrameExpectation {
        purpose: pin_data[0],
        network: pin_data[8..40].try_into().unwrap(),
        owner_context: pin_data[40..72].try_into().unwrap(),
        signer_key_id: pin_data[72..104].try_into().unwrap(),
        owner_generation: word(104),
        operation_sequence: word(112),
        expires_at: word(120),
        now: word(128),
        payload,
    }
}

fn errors(value: PqNativeError) -> [u8; 2] {
    match value {
        PqNativeError::Frame(frame) => [1, match frame {
            PqFrameError::FrameLength => 1,
            PqFrameError::HeaderVersionAlgorithm => 2,
            PqFrameError::PurposeOrReserved => 3,
            PqFrameError::ContextOrIdentity => 4,
            PqFrameError::LifetimeOrSequence => 5,
            PqFrameError::Expired => 6,
            PqFrameError::PayloadSize => 7,
            PqFrameError::PayloadDigest => 8,
            PqFrameError::SignatureLength => 9,
            PqFrameError::PublicKeyDer => 10,
        }],
        PqNativeError::KeyAlgorithm => [2, 0],
        PqNativeError::KeyPin => [3, 0],
        PqNativeError::SignatureRejected => [4, 0],
    }
}

fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut output = io::stdout().lock();
    let operation = std::env::args().nth(1).unwrap();
    if operation == "issue" {
        let mut seed = Zeroizing::new([0; 32]);
        File::open("/dev/urandom")?.read_exact(seed.as_mut())?;
        let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
        let key_id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
        let key = PqNativeSigningKey::from_owned_seed(seed, key_id).unwrap();
        // The fixture issuer exports only public configuration and public frames.
        let mut next = input.as_slice();
        output.write_all(&spki)?;
        output.write_all(&key_id)?;
        while !next.is_empty() {
            let count = u32::from_le_bytes(next[..4].try_into().unwrap()) as usize;
            let mut pins: [u8; 136] = next[4..140].try_into().unwrap();
            let payload = &next[140..140 + count];
            next = &next[140 + count..];
            pins[72..104].copy_from_slice(&key_id);
            let e = expected(&pins, payload);
            let mut statement = [0; 176];
            statement[..8].copy_from_slice(&[b'T', b'P', b'Q', b'1', 1, 0x65, e.purpose, 0]);
            statement[8..104].copy_from_slice(&pins[8..104]);
            statement[104..112].copy_from_slice(&e.owner_generation.to_be_bytes());
            statement[112..120].copy_from_slice(&e.operation_sequence.to_be_bytes());
            statement[120..128].copy_from_slice(&e.expires_at.to_be_bytes());
            statement[128..].copy_from_slice(&payload_commitment(payload).unwrap());
            output.write_all(&key.sign_statement(&statement, &e).unwrap())?;
        }
    } else {
        assert_eq!(operation, "verify");
        let spki = &input[..1974];
        let pin = input[1974..2006].try_into().unwrap();
        let verifier = match PqNativeVerifier::from_pinned_spki(spki, pin) {
            Ok(verifier) => verifier,
            Err(error) => return output.write_all(&errors(error)),
        };
        let mut next = &input[2006..];
        while !next.is_empty() {
            let count = u32::from_le_bytes(next[..4].try_into().unwrap()) as usize;
            let pins = &next[4..140];
            let frame = &next[140..3627];
            let payload = &next[3627..3627 + count];
            next = &next[3627 + count..];
            match verifier.verify(frame, &expected(pins, payload)) {
                Ok(observed) => {
                    output.write_all(&[0, 0])?;
                    output.write_all(observed.signer_key_id())?;
                    output.write_all(observed.authenticated_statement())?;
                }
                Err(error) => output.write_all(&errors(error))?,
            }
        }
    }
    Ok(())
}
