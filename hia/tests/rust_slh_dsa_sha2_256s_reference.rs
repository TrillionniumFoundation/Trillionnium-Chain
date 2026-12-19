// Appended after a byte-identical original pq_root_v3.rs in an isolated module.
// Only the fixture below is new. All roster, DER and EVP verification bodies
// above it remain the original implementation; no success flag is supplied.
pub fn slh_dsa_original_observations() {
    use std::io::{Read, Write};
    assert_eq!(openssl::version::number(), 0x3050_0090);
    assert_eq!(openssl::version::version(), "OpenSSL 3.5.9 29 Sep 2026");
    native_version().expect("original OpenSSL version check");
    let args: Vec<String> = std::env::args().collect();
    if args.len() == 3 && args[1] == "--sign-empty" {
        // The 3.5.5 pkeyutl CLI rejects a zero-sized input buffer before EVP.
        // Exercise the real EVP signer directly for this one boundary case.
        let encoded = std::fs::read(&args[2]).expect("ephemeral fixture key");
        let private = PKey::private_key_from_der(&encoded).expect("real private key");
        let mut signer = openssl::sign::Signer::new_without_digest(&private)
            .expect("real empty-message EVP signer");
        let signature = signer.sign_oneshot_to_vec(&[]).expect("real empty-message signature");
        assert_eq!(signature.len(), RootSuiteV3::SlhDsaSha2_256s.signature_bytes());
        std::io::stdout().write_all(&signature).unwrap();
        return;
    }
    assert_eq!(args.len(), 1);
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    let mut at = 0usize;
    fn take<'a>(input: &'a [u8], at: &mut usize, n: usize) -> &'a [u8] {
        let end = at.checked_add(n).unwrap();
        let out = input.get(*at..end).unwrap();
        *at = end;
        out
    }
    fn number(input: &[u8], at: &mut usize) -> usize {
        u32::from_le_bytes(take(input, at, 4).try_into().unwrap()) as usize
    }
    let count = number(&input, &mut at);
    assert!(count <= 512);
    let mut output = Vec::with_capacity(count);
    for _ in 0..count {
        let public_length = number(&input, &mut at);
        let signature_length = number(&input, &mut at);
        let message_length = number(&input, &mut at);
        assert_eq!(public_length, 64);
        assert!(signature_length <= 29_793);
        assert!(message_length <= MAX_MESSAGE_BYTES_V3);
        let public = take(&input, &mut at, public_length);
        let signature = take(&input, &mut at, signature_length);
        let message = take(&input, &mut at, message_length);
        let mut keys = Vec::new();
        for i in 1..=3u8 {
            let mut spki = ML_DSA_87_SPKI_PREFIX.to_vec();
            spki.extend(std::iter::repeat_n(i, RootSuiteV3::MlDsa87.public_key_bytes()));
            keys.push(RootPublicKeyV3 { suite: RootSuiteV3::MlDsa87, spki });
        }
        let mut supplied = SLH_DSA_SHA2_256S_SPKI_PREFIX.to_vec();
        supplied.extend_from_slice(public);
        for mask in 0..3u8 {
            let mut spki = supplied.clone();
            spki[SLH_DSA_SHA2_256S_SPKI_PREFIX.len()] ^= mask;
            keys.push(RootPublicKeyV3 { suite: RootSuiteV3::SlhDsaSha2_256s, spki });
        }
        let roster = DualFamilyRosterV3::from_keys(keys).expect("original six-key roster");
        let index = roster.keys.iter().position(|key| key.spki == supplied).unwrap();
        assert_eq!(roster.keys[index].suite, RootSuiteV3::SlhDsaSha2_256s);
        // Call the actual original private method, including its DER round trip
        // and Verifier::new_without_digest(...).verify_oneshot(...).
        output.push(match roster.verify_signature(index, message, signature) {
            Ok(()) => 0,
            Err(RootCryptoErrorV3::SignatureRejected) => 1,
            Err(RootCryptoErrorV3::NativeBackend) => 2,
            Err(other) => panic!("unexpected original SLH result: {other:?}"),
        });
    }
    assert_eq!(at, input.len());
    std::io::stdout().write_all(&output).unwrap();
}
