// Appended to the complete byte-identical pq_root_v3.rs. This fixture keeps
// actual original roster and budget objects and calls original public methods.
// Private framing/handle errors are transport preconditions, not Root errors.
pub fn root_v3_original_owner() {
    use std::collections::BTreeMap;
    use std::io::{Read, Write};
    assert_eq!(openssl::version::number(), 0x3050_0090);
    assert_eq!(openssl::version::version(), "OpenSSL 3.5.9 29 Sep 2026");
    native_version().unwrap();
    let args: Vec<_> = std::env::args().collect();
    if args.len() == 3 && args[1] == "--sign" {
        let private = PKey::private_key_from_der(&std::fs::read(&args[2]).unwrap()).unwrap();
        let mut message = Vec::new();
        std::io::stdin().read_to_end(&mut message).unwrap();
        let mut signer = openssl::sign::Signer::new_without_digest(&private).unwrap();
        let signature = signer.sign_oneshot_to_vec(&message).unwrap();
        std::io::stdout().write_all(&signature).unwrap();
        return;
    }
    assert_eq!(args.len(), 1);
    enum Object {
        Roster(DualFamilyRosterV3),
        Budget(VerificationBudgetV3),
        State(crate::root_recovery_v3::RootStateV3),
    }
    fn state_error(value: crate::root_recovery_v3::RootErrorV3) -> u64 {
        use crate::root_recovery_v3::RootErrorV3;
        match value {
            RootErrorV3::Codec => 101, RootErrorV3::Policy => 102,
            RootErrorV3::Context => 103, RootErrorV3::Expired => 104,
            RootErrorV3::Nonce => 105, RootErrorV3::Revoked => 106,
            RootErrorV3::Capacity => 107, RootErrorV3::Intent => 108,
            RootErrorV3::Crypto(message) => {
                for error0 in [RootCryptoErrorV3::Suite, RootCryptoErrorV3::PublicKeyEncoding,
                    RootCryptoErrorV3::RosterSize, RootCryptoErrorV3::RosterFamilies,
                    RootCryptoErrorV3::DuplicateKey, RootCryptoErrorV3::RosterEncoding,
                    RootCryptoErrorV3::MessageLength, RootCryptoErrorV3::SignerSet,
                    RootCryptoErrorV3::SignatureLength, RootCryptoErrorV3::SignatureRejected,
                    RootCryptoErrorV3::Budget, RootCryptoErrorV3::OpenSslVersion,
                    RootCryptoErrorV3::NativeBackend] {
                    if message == error0.to_string() { return 200 + error(error0); }
                }
                panic!("Unexpected original RootState crypto error: {message}")
            }
        }
    }
    fn error(error: RootCryptoErrorV3) -> u64 {
        match error {
            RootCryptoErrorV3::Suite => 1,
            RootCryptoErrorV3::PublicKeyEncoding => 2,
            RootCryptoErrorV3::RosterSize => 3,
            RootCryptoErrorV3::RosterFamilies => 4,
            RootCryptoErrorV3::DuplicateKey => 5,
            RootCryptoErrorV3::RosterEncoding => 6,
            RootCryptoErrorV3::MessageLength => 7,
            RootCryptoErrorV3::SignerSet => 8,
            RootCryptoErrorV3::SignatureLength => 9,
            RootCryptoErrorV3::SignatureRejected => 10,
            RootCryptoErrorV3::Budget => 11,
            RootCryptoErrorV3::OpenSslVersion => 12,
            RootCryptoErrorV3::NativeBackend => 13,
        }
    }
    fn number(raw: &[u8], at: usize) -> u64 {
        u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
    }
    fn words(values: &[u64]) -> Vec<u8> {
        values.iter().flat_map(|value| value.to_le_bytes()).collect()
    }
    #[repr(C)]
    struct Timespec {
        seconds: i64,
        nanoseconds: i64,
    }
    unsafe extern "C" {
        fn clock_gettime(clock: i32, output: *mut Timespec) -> i32;
    }
    fn absolute_deadline(target: u64) -> Instant {
        // Test-only bridge from the shared Linux monotonic clock to Instant.
        // It does not alter original reserve/checkpoint/verification methods.
        let sampled = Instant::now();
        let mut raw = Timespec { seconds: 0, nanoseconds: 0 };
        assert_eq!(unsafe { clock_gettime(1, &mut raw) }, 0);
        assert!(raw.seconds >= 0 && (0..1_000_000_000).contains(&raw.nanoseconds));
        let now = u64::try_from(raw.seconds).unwrap().checked_mul(1_000_000_000)
            .unwrap().checked_add(raw.nanoseconds as u64).unwrap();
        if target <= now {
            sampled
        } else {
            sampled.checked_add(Duration::from_nanos(target - now)).unwrap()
        }
    }
    fn keys(raw: &[u8], count: u64) -> Result<Vec<RootPublicKeyV3>, u64> {
        // Original from_keys checks cardinality before any key identity. A
        // bounded representative preserves that refusal for oversized input.
        if count != 6 {
            let n = if count < 6 { count as usize } else { 7 };
            return Ok(vec![RootPublicKeyV3 { suite: RootSuiteV3::MlDsa87, spki: Vec::new() }; n]);
        }
        let mut reader = RosterReader { bytes: raw, offset: 0 };
        let mut out = Vec::with_capacity(6);
        for _ in 0..6 {
            let suite = RootSuiteV3::from_wire_tag(reader.take(1).map_err(error)?[0]).map_err(error)?;
            let size = u32::from_be_bytes(reader.take(4).map_err(error)?.try_into().unwrap()) as usize;
            if size != suite.spki_bytes() {
                return Err(error(RootCryptoErrorV3::PublicKeyEncoding));
            }
            out.push(RootPublicKeyV3 { suite, spki: reader.take(size).map_err(error)?.to_vec() });
        }
        if reader.offset != raw.len() { return Err(error(RootCryptoErrorV3::RosterEncoding)); }
        Ok(out)
    }
    fn signatures(raw: &[u8], count: u64) -> Result<Vec<RootSignatureV3>, u64> {
        // The original verifier deliberately never iterates an oversized
        // collection: every count > 6 reserves u64::MAX bytes and cancels.
        // This transport represents that closed shape by a bounded seven-row
        // original Vec. No input is reclassified as a successful signature.
        if count > 6 {
            return Ok(vec![RootSignatureV3 { signer: [0; 64], signature: Vec::new() }; 7]);
        }
        let mut at = 0usize;
        let mut out = Vec::with_capacity(count as usize);
        for _ in 0..count {
            if raw.len() - at < 72 { return Err(64); }
            let signer = raw[at..at + 64].try_into().unwrap();
            let size = number(raw, at + 64);
            at += 72;
            if size > (raw.len() - at) as u64 { return Err(64); }
            let size = size as usize;
            out.push(RootSignatureV3 { signer, signature: raw[at..at + size].to_vec() });
            at += size;
        }
        if at != raw.len() { return Err(64); }
        Ok(out)
    }
    let mut objects: BTreeMap<u64, Object> = BTreeMap::new();
    let mut next = 1u64;
    let mut sequence = 0u64;
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    loop {
        let mut prefix = [0; 8];
        input.read_exact(&mut prefix).unwrap();
        let size = u64::from_le_bytes(prefix) as usize;
        assert!((64..=1_048_576).contains(&size));
        let mut request = vec![0; size];
        input.read_exact(&mut request).unwrap();
        let op = number(&request, 8);
        let (a, b, arg, kn, dn) = (number(&request, 16), number(&request, 24),
            number(&request, 32), number(&request, 40), number(&request, 48));
        let result = (|| -> Result<(u64, Vec<u8>), u64> {
            if request[..8] != *b"SVP00001" || number(&request, 56) != 0
                || kn > (size - 64) as u64 || dn != (size - 64) as u64 - kn { return Err(64); }
            let key = &request[64..64 + kn as usize];
            let data = &request[64 + kn as usize..];
            let empty = b == 0 && arg == 0 && key.is_empty() && data.is_empty();
            match op {
                0 | 26 => {
                    if a != 0 || !empty { return Err(64); }
                    if op == 26 { objects.clear(); }
                    Ok((0, Vec::new()))
                }
                1 | 2 => {
                    if a != 0 || b != 0 || !key.is_empty() || (op == 1 && arg != 0) { return Err(64); }
                    let roster = if op == 1 { DualFamilyRosterV3::decode(data) }
                        else { DualFamilyRosterV3::from_keys(keys(data, arg)?) }.map_err(error)?;
                    let id = next; next = next.checked_add(1).unwrap();
                    objects.insert(id, Object::Roster(roster)); Ok((id, Vec::new()))
                }
                3 => {
                    if !empty { return Err(64); }
                    let roster = match objects.get(&a).ok_or(65u64)? {
                        Object::Roster(roster) => roster.clone(), _ => return Err(68),
                    };
                    let id = next; next = next.checked_add(1).unwrap();
                    objects.insert(id, Object::Roster(roster)); Ok((id, Vec::new()))
                }
                4 => {
                    if !empty { return Err(64); }
                    let roster = match objects.get(&a).ok_or(65u64)? {
                        Object::Roster(roster) => roster, _ => return Err(68),
                    };
                    let mut data = roster.commitment().to_vec();
                    for id in roster.key_ids() { data.extend_from_slice(&id); }
                    data.extend_from_slice(&roster.encode()); Ok((0, data))
                }
                5 | 11 => {
                    if !empty { return Err(64); }
                    let object = objects.get(&a).ok_or(65u64)?;
                    if !matches!((op, object), (5, Object::Roster(_)) | (11, Object::Budget(_))) { return Err(68); }
                    objects.remove(&a); Ok((0, Vec::new()))
                }
                6 | 7 => {
                    if a != 0 || b != 0 || !key.is_empty() || data.len() != if op == 6 { 0 } else { 8 } { return Err(64); }
                    let maximum = u16::try_from(arg).unwrap_or(u16::MAX);
                    let budget = if op == 6 { VerificationBudgetV3::new(maximum) }
                        else { VerificationBudgetV3::with_deadline(maximum, absolute_deadline(number(data, 0))) }.map_err(error)?;
                    let id = next; next = next.checked_add(1).unwrap();
                    objects.insert(id, Object::Budget(budget)); Ok((id, Vec::new()))
                }
                8..=10 => {
                    if !empty { return Err(64); }
                    let budget = match objects.get_mut(&a).ok_or(65u64)? {
                        Object::Budget(budget) => budget, _ => return Err(68),
                    };
                    if op == 9 { budget.cancel(); }
                    if op == 10 { budget.checkpoint().map_err(error)?; }
                    Ok((0, if op == 8 { words(&[u64::from(budget.attempts()), budget.charged_bytes()]) } else { Vec::new() }))
                }
                12 | 13 => {
                    if !objects.contains_key(&a) || !objects.contains_key(&b) { return Err(65); }
                    let roster = match objects.get(&a).unwrap() {
                        Object::Roster(roster) => roster.clone(), _ => return Err(68),
                    };
                    let budget = match objects.get_mut(&b).unwrap() {
                        Object::Budget(budget) => budget, _ => return Err(68),
                    };
                    let signatures = signatures(data, arg)?;
                    let ids = if op == 12 { roster.verify_quorum(key, &signatures, budget) }
                        else { roster.verify_possessions(key, &signatures, budget) }.map_err(error)?;
                    Ok((0, ids.into_iter().flatten().collect()))
                }
                14 | 15 => {
                    if a != 0 || b != 0 || arg != 0 || !key.is_empty() { return Err(64); }
                    let value = if op == 14 { approval_message_v3(data) }
                        else { operation_commitment_v3(data).map(|id| id.to_vec()) }.map_err(error)?;
                    Ok((0, value))
                }
                16 => {
                    if b != 0 || arg != 0 || data.len() != 64 { return Err(64); }
                    let roster = match objects.get(&a).ok_or(65u64)? {
                        Object::Roster(roster) => roster, _ => return Err(68),
                    };
                    let value = possession_message_v3(key, roster, data.try_into().unwrap()).map_err(error)?;
                    Ok((0, value))
                }
                17 => {
                    if b != 0 || key.len() != 64 || data.len() != 8 { return Err(64); }
                    let roster = match objects.get(&a).ok_or(65u64)? {
                        Object::Roster(roster) => roster.clone(), _ => return Err(68),
                    };
                    let policy = crate::root_recovery_v3::RootPolicyV3 {
                        roster, expires_at_unix: number(data, 0),
                    };
                    let state = crate::root_recovery_v3::RootStateV3::bootstrap(
                        key.try_into().unwrap(), policy, arg).map_err(state_error)?;
                    let id = next; next = next.checked_add(1).unwrap();
                    objects.insert(id, Object::State(state)); Ok((id, Vec::new()))
                }
                18 => {
                    if !key.is_empty() || !data.is_empty() { return Err(64); }
                    let state = match objects.get(&a).ok_or(65u64)? {
                        Object::State(state) => state, _ => return Err(68),
                    };
                    let bytes = state.encode().map_err(state_error)?;
                    if arg > bytes.len() as u64 || b > 65_536 || b > bytes.len() as u64 - arg {
                        return Err(64);
                    }
                    let mut output = state.checkpoint().to_vec();
                    output.extend_from_slice(&bytes[arg as usize..(arg + b) as usize]);
                    Ok((bytes.len() as u64, output))
                }
                19 | 20 => {
                    if !empty { return Err(64); }
                    let state = match objects.get(&a).ok_or(65u64)? {
                        Object::State(state) => state.clone(), _ => return Err(68),
                    };
                    if op == 20 { objects.remove(&a); return Ok((0, Vec::new())); }
                    let id = next; next = next.checked_add(1).unwrap();
                    objects.insert(id, Object::State(state)); Ok((id, Vec::new()))
                }
                21 => {
                    if b != 0 || key.len() != 64 || !data.is_empty() { return Err(64); }
                    let state = match objects.get(&a).ok_or(65u64)? {
                        Object::State(state) => state, _ => return Err(68),
                    };
                    let intent = state.check_current(key.try_into().unwrap(), arg).map_err(state_error)?;
                    Ok((0, intent.encode().map_err(state_error)?))
                }
                22 | 23 | 24 => {
                    use crate::root_recovery_v3::{RootEnvelopeV3, RootStatementV3};
                    if !objects.contains_key(&a) || !objects.contains_key(&b) { return Err(65); }
                    let mut state = match objects.get(&a).unwrap() {
                        Object::State(state) => state.clone(), _ => return Err(68),
                    };
                    let budget = match objects.get_mut(&b).unwrap() {
                        Object::Budget(budget) => budget, _ => return Err(68),
                    };
                    // Select the wire lane only; original decoding, apply,
                    // verification and final budget checkpoint are unchanged.
                    if key.len() < 32 || !key.starts_with(b"TRNM/RootV3/Approval/v3\0")
                        || u64::from_be_bytes(key[24..32].try_into().unwrap())
                            != (key.len() - 32) as u64 { return Err(64); }
                    if (268..=32800).contains(&key.len())
                        && key[32..].starts_with(b"TRNM/RootRecovery/Statement/UnixSeconds/v3\0")
                        && (1..=5).contains(&key[267])
                        && !(match op {
                            22 => key[267] == 1,
                            23 => key[267] == 3,
                            _ => matches!(key[267], 2 | 4 | 5),
                        }) { return Err(69); }
                    let statement = RootStatementV3::decode(&key[32..]).map_err(state_error)?;
                    let (approvals, successor_possessions) = if op == 24 {
                        // Split only the two raw transport groups. Each group
                        // is decoded independently; all validation remains in
                        // the original RootEnvelopeV3 and RootStateV3 methods.
                        let mut at = 0usize;
                        for _ in 0..4 {
                            if data.len() - at < 72 { return Err(64); }
                            let width = number(data, at + 64);
                            at += 72;
                            if width > (data.len() - at) as u64 { return Err(64); }
                            at += width as usize;
                        }
                        (signatures(&data[..at], 4)?, signatures(&data[at..], 6)?)
                    } else { (signatures(data, 4)?, Vec::new()) };
                    let envelope = RootEnvelopeV3 { statement, approvals, successor_possessions };
                    let operation = state.apply(&envelope, arg, budget).map_err(state_error)?;
                    objects.insert(a, Object::State(state));
                    Ok((0, operation.to_vec()))
                }
                _ => Err(64),
            }
        })();
        let (status, result, data) = match result { Ok((id, data)) => (0, id, data), Err(code) => (code, 0, Vec::new()) };
        sequence = sequence.checked_add(1).unwrap();
        let mut response = b"SVPR0001".to_vec();
        response.extend(words(&[op, sequence, status, result, data.len() as u64, objects.len() as u64, 0]));
        response.extend(data);
        output.write_all(&(response.len() as u64).to_le_bytes()).unwrap();
        output.write_all(&response).unwrap(); output.flush().unwrap();
        if op == 26 && status == 0 { return; }
    }
}
