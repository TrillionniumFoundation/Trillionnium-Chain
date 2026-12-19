// Test-only value projection appended to the byte-identical original module.
// Original encode/checkpoint bodies remain unchanged. These inert private
// states do not represent verified histories or grant authorization.
fn projection_status(error: RootErrorV3) -> u32 {
    match error {
        RootErrorV3::Codec => 1,
        RootErrorV3::Policy => 2,
        RootErrorV3::Capacity => 3,
        RootErrorV3::Context => 9,
        RootErrorV3::Intent => 10,
        RootErrorV3::Crypto(s) => {
            for (index, value) in [
                RootCryptoErrorV3::RosterEncoding,
                RootCryptoErrorV3::Suite,
                RootCryptoErrorV3::PublicKeyEncoding,
                RootCryptoErrorV3::RosterFamilies,
                RootCryptoErrorV3::DuplicateKey,
            ].into_iter().enumerate() {
                if s == value.to_string() { return 4 + index as u32; }
            }
            panic!("unrecognized original value error {s}");
        }
        other => panic!("non-value original error {other:?}"),
    }
}

fn state_projection(bytes: &[u8], mode: u8) -> RootResultV3<RootStateV3> {
    // RootState has no public decoder. This test-only adapter uses the
    // original Reader and nested decoders to construct its private fields,
    // then calls the unchanged original BTree serialization/checkpoint.
    let mut r = Reader::new(bytes, STATE, 2_189_443)?;
    let scope = r.fixed()?;
    let generation = r.u64()?;
    let sequence = r.u64()?;
    let time_floor = r.u64()?;
    let policy = RootPolicyV3::decode(r.blob(16384)?)?;
    let nonce_count = r.u32()? as usize;
    if nonce_count > MAX_ROOT_OPERATIONS_V3 { return Err(RootErrorV3::Capacity); }
    let mut nonce_rows = Vec::new();
    for _ in 0..nonce_count { nonce_rows.push(r.fixed::<32>()?); }
    let revoked_count = r.u32()? as usize;
    if revoked_count > MAX_ROOT_REVOCATIONS_V3 { return Err(RootErrorV3::Capacity); }
    let mut revoked_rows = Vec::new();
    for _ in 0..revoked_count { revoked_rows.push(r.fixed::<64>()?); }
    let intent_count = r.u32()? as usize;
    if intent_count > MAX_ROOT_OPERATIONS_V3 { return Err(RootErrorV3::Capacity); }
    let mut intent_rows = Vec::new();
    for _ in 0..intent_count {
        let operation = r.fixed::<64>()?;
        let generation = r.u64()?;
        let policy = r.fixed()?;
        let valid_from = r.u64()?;
        let expires_at = r.u64()?;
        let intent = ReleaseIntentV3::decode(r.blob(MAX_STATEMENT_BYTES_V3)?)?;
        let mut approvers = Vec::new();
        for _ in 0..4 { approvers.push(r.fixed::<64>()?); }
        if approvers.iter().any(|key| !nonzero(key))
            || approvers.windows(2).any(|pair| pair[0] >= pair[1])
        {
            return Err(RootErrorV3::Codec);
        }
        intent_rows.push((operation, RetainedIntent {
            intent, generation, policy, valid_from, expires_at, approvers,
        }));
    }
    r.finish()?;
    let nonces: BTreeSet<_> = nonce_rows.into_iter().collect();
    let revoked: BTreeSet<_> = revoked_rows.into_iter().collect();
    let intents: BTreeMap<_, _> = intent_rows.into_iter().collect();
    if nonces.len() != nonce_count || revoked.len() != revoked_count || intents.len() != intent_count {
        return Err(RootErrorV3::Codec);
    }
    let state = RootStateV3 { scope, policy, generation, sequence, time_floor, nonces, revoked, intents };
    if mode == 0 && state.encode()? != bytes { return Err(RootErrorV3::Codec); }
    Ok(state)
}

fn state_id(number: u64) -> DigestV3 {
    let mut value = [0x41; 64];
    value[56..].copy_from_slice(&number.to_be_bytes());
    value
}

fn state_fixture(nonces: usize, revoked: usize, intents: usize, maximum: bool) -> RootStateV3 {
    let policy = RootPolicyV3 { roster: crate::common::roster(0), expires_at_unix: u64::MAX };
    let mut state = RootStateV3::bootstrap([5; 64], policy, 42).unwrap();
    state.sequence = nonces as u64;
    for number in 0..nonces {
        let mut nonce = [0x51; 32];
        nonce[24..].copy_from_slice(&(number as u64).to_be_bytes());
        state.nonces.insert(nonce);
    }
    for number in 0..revoked { state.revoked.insert(state_id(500 + number as u64)); }
    for number in 0..intents {
        let kind = match number % 3 {
            0 => ReleaseUseV3::Install, 1 => ReleaseUseV3::Launch, _ => ReleaseUseV3::FinalUse,
        };
        let extent = if maximum {8192} else {1 + number * 7};
        let bundle = vec![0x80 ^ number as u8; extent];
        let contract = vec![0x21 ^ number as u8; if maximum {8192} else {2 + number * 3}];
        let intent = ReleaseIntentV3::from_bytes(kind, &bundle, &contract, b"actual inert artifact",
                                               [1 + number as u8; 32]).unwrap();
        state.intents.insert(state_id(1000 + number as u64), RetainedIntent {
            intent, generation: 1, policy: state.policy.commitment().unwrap(),
            valid_from: 40, expires_at: 900,
            approvers: (0..4).map(|i| state_id(10000 + number as u64 * 4 + i)).collect(),
        });
    }
    state
}

#[derive(Clone)]
struct StateLayout {
    nonce_count: usize, nonce_start: usize, nonces: usize,
    revoked_count: usize, revoked_start: usize, revoked: usize,
    intent_count: usize, intent_start: usize, records: Vec<(usize, usize, usize)>,
}
fn state_layout(bytes: &[u8]) -> StateLayout {
    let mut r = Reader::new(bytes, STATE, 2_189_443).unwrap();
    r.take(64 + 24).unwrap();
    r.blob(16384).unwrap();
    let nonce_count = r.offset;
    let nonces = r.u32().unwrap() as usize;
    let nonce_start = r.offset;
    r.take(nonces * 32).unwrap();
    let revoked_count = r.offset;
    let revoked = r.u32().unwrap() as usize;
    let revoked_start = r.offset;
    r.take(revoked * 64).unwrap();
    let intent_count = r.offset;
    let count = r.u32().unwrap() as usize;
    let intent_start = r.offset;
    let mut records = Vec::new();
    for _ in 0..count {
        let start = r.offset;
        r.take(152).unwrap();
        r.blob(MAX_STATEMENT_BYTES_V3).unwrap();
        let approvers = r.offset;
        r.take(256).unwrap();
        records.push((start, r.offset, approvers));
    }
    r.finish().unwrap();
    StateLayout { nonce_count, nonce_start, nonces, revoked_count, revoked_start,
                  revoked, intent_count, intent_start, records }
}

fn state_reverse(bytes: &[u8], which: u8) -> Vec<u8> {
    let layout = state_layout(bytes);
    let mut value = bytes.to_vec();
    if which & 1 != 0 {
        for i in 0..layout.nonces {
            let source = layout.nonce_start + (layout.nonces - 1 - i) * 32;
            value[layout.nonce_start + i * 32..layout.nonce_start + (i + 1) * 32]
                .copy_from_slice(&bytes[source..source + 32]);
        }
    }
    if which & 2 != 0 {
        for i in 0..layout.revoked {
            let source = layout.revoked_start + (layout.revoked - 1 - i) * 64;
            value[layout.revoked_start + i * 64..layout.revoked_start + (i + 1) * 64]
                .copy_from_slice(&bytes[source..source + 64]);
        }
    }
    if which & 4 != 0 {
        let mut at = layout.intent_start;
        for &(start, end, _) in layout.records.iter().rev() {
            value[at..at + end - start].copy_from_slice(&bytes[start..end]);
            at += end - start;
        }
    }
    value
}

fn state_observation(w: &mut impl std::io::Write, name: &str, bytes: &[u8], mode: u8,
                     start: u64, count: u64) {
    let mut input = vec![mode];
    input.extend(start.to_be_bytes());
    input.extend(count.to_be_bytes());
    input.extend(bytes);
    let result = if mode > 1 || bytes.len() > 2_189_443 || count > 1_000_000
        || start > bytes.len() as u64 || count > bytes.len() as u64 - start {
        Err(100)
    } else {
        state_projection(bytes, mode).map_err(projection_status).map(|state| {
            let canonical = state.encode().unwrap();
            assert_eq!(canonical.len(), bytes.len());
            let checkpoint = state.checkpoint();
            let mut output = checkpoint.to_vec();
            output.extend((canonical.len() as u64).to_be_bytes());
            output.extend(&canonical[start as usize..(start + count) as usize]);
            output
        })
    };
    let (status, output) = match result { Ok(out) => (0u32, out), Err(status) => (status, vec![]) };
    w.write_all(&status.to_le_bytes()).unwrap();
    w.write_all(&(input.len() as u32).to_le_bytes()).unwrap();
    w.write_all(&(output.len() as u32).to_le_bytes()).unwrap();
    w.write_all(&(name.len() as u16).to_le_bytes()).unwrap();
    w.write_all(name.as_bytes()).unwrap();
    w.write_all(&input).unwrap();
    w.write_all(&output).unwrap();
}

pub fn root_state_codec_observations() {
    let mut out = std::io::stdout().lock();
    let bootstrap = state_fixture(0, 0, 0, false).encode().unwrap();
    state_observation(&mut out, "bootstrap-full", &bootstrap, 0, 0, bootstrap.len() as u64);
    let populated = state_fixture(4, 3, 3, false).encode().unwrap();
    state_observation(&mut out, "populated-full", &populated, 0, 0, populated.len() as u64);
    let layout = state_layout(&populated);
    for (label, which) in [("nonces",1),("revoked",2),("intents",4),("all",7)] {
        let reversed = state_reverse(&populated, which);
        state_observation(&mut out, &format!("{label}-unsorted-decode"), &reversed, 0, 0, reversed.len() as u64);
        state_observation(&mut out, &format!("{label}-sorted-encode"), &reversed, 1, 0, reversed.len() as u64);
    }
    for (name, at, width) in [("nonce",layout.nonce_start,32),
                             ("revoked",layout.revoked_start,64),
                             ("operation",layout.records[0].0,64)] {
        let mut changed = populated.clone();
        let next = if name == "operation" {layout.records[1].0} else {at + width};
        changed[next..next + width].copy_from_slice(&populated[at..at + width]);
        for mode in 0..=1 {
            state_observation(&mut out, &format!("duplicate-{name}-{mode}"), &changed, mode, 0, 0);
        }
    }
    for (name, at) in [("nonce",layout.nonce_count),("revoked",layout.revoked_count),
                       ("intent",layout.intent_count)] {
        for count in [129u32, u32::MAX] {
            let mut changed = populated.clone();
            changed[at..at + 4].copy_from_slice(&count.to_be_bytes());
            state_observation(&mut out, &format!("count-{name}-{count}"), &changed, 0, 0, 0);
        }
    }
    let cuts = [0,26,27,90,91,98,106,114,115,118,119,8310,
                layout.nonce_count + 3,layout.nonce_start + 31,
                layout.revoked_count + 3,layout.revoked_start + 63,
                layout.intent_count + 3,layout.records[0].0 + 155,
                layout.records[0].2 - 1,layout.records[0].2 + 255,populated.len() - 1];
    for (i, cut) in cuts.into_iter().enumerate() {
        state_observation(&mut out, &format!("truncate-{i:02}"), &populated[..cut], 0, 0, 0);
    }
    let mut changed = populated.clone(); changed.push(0);
    state_observation(&mut out, "trailing-state", &changed, 0, 0, 0);
    changed = populated.clone(); changed[0] ^= 1;
    state_observation(&mut out, "domain", &changed, 0, 0, 0);
    changed = populated.clone(); changed[115..119].copy_from_slice(&16385u32.to_be_bytes());
    state_observation(&mut out, "policy-capacity", &changed, 0, 0, 0);
    changed = populated.clone(); changed[119 + 28..119 + 36].fill(0);
    state_observation(&mut out, "policy-expiry", &changed, 0, 0, 0);
    changed = populated.clone(); changed[119 + 74] = 3;
    state_observation(&mut out, "policy-suite", &changed, 0, 0, 0);
    changed = populated.clone(); changed[layout.records[0].0 + 156] ^= 1;
    state_observation(&mut out, "intent-domain", &changed, 0, 0, 0);
    changed = populated.clone();
    changed[layout.records[0].0 + 152..layout.records[0].0 + 156].copy_from_slice(&32769u32.to_be_bytes());
    state_observation(&mut out, "intent-capacity", &changed, 0, 0, 0);
    changed = populated.clone(); changed[layout.records[0].0 + 156 + 36..layout.records[0].0 + 156 + 40].fill(0);
    state_observation(&mut out, "intent-empty-bundle", &changed, 0, 0, 0);
    let approvals = layout.records[0].2;
    changed = populated.clone(); changed[approvals..approvals + 64].fill(0);
    state_observation(&mut out, "approver-zero", &changed, 0, 0, 0);
    changed = populated.clone(); changed[approvals + 64..approvals + 128].copy_from_slice(&populated[approvals..approvals + 64]);
    state_observation(&mut out, "approver-duplicate", &changed, 0, 0, 0);
    changed = populated.clone();
    changed[approvals..approvals + 64].copy_from_slice(&populated[approvals + 64..approvals + 128]);
    changed[approvals + 64..approvals + 128].copy_from_slice(&populated[approvals..approvals + 64]);
    state_observation(&mut out, "approver-order", &changed, 1, 0, 0);

    let mut scalar = state_fixture(1, 0, 1, false);
    scalar.generation = u64::MAX; scalar.sequence = u64::MAX; scalar.time_floor = u64::MAX;
    let retained = scalar.intents.values_mut().next().unwrap();
    retained.generation = u64::MAX; retained.valid_from = u64::MAX - 1; retained.expires_at = u64::MAX;
    retained.intent.artifact_size = MAX_ROOT_ARTIFACT_BYTES_V3;
    let scalar_wire = scalar.encode().unwrap();
    state_observation(&mut out, "full-u64-values", &scalar_wire, 0, 0, scalar_wire.len() as u64);
    // Private value encoding preserves metadata. This is not a bootstrap,
    // transition, temporal, policy-generation or cryptographic reachability proof.
    scalar.scope = [0;64]; scalar.generation = 0; scalar.sequence = 0;
    let opaque = scalar.encode().unwrap();
    state_observation(&mut out, "opaque-untrusted-metadata", &opaque, 0, 0, opaque.len() as u64);

    for (index, (start, count)) in [(0u64,0u64),(0,1),(26,4),(90,24),(114,10),
           (118,9),(8310,12),(layout.nonce_start as u64 - 2,38),
           (layout.revoked_start as u64 - 2,70),(layout.intent_start as u64 - 2,170),
           (approvals as u64 - 3,70),(populated.len() as u64 - 7,7),
           (populated.len() as u64,0)].into_iter().enumerate() {
        state_observation(&mut out, &format!("window-{index:02}"), &populated, 0, start, count);
    }
    for (name,start,count) in [("after-end",populated.len() as u64 + 1,0),
        ("past-end",populated.len() as u64,1),("offset-u64",u64::MAX,0),
        ("count-u64",0,u64::MAX),("window-limit",0,1_000_001)] {
        state_observation(&mut out, name, &populated, 0, start, count);
    }
    state_observation(&mut out, "bad-mode", &populated, 2, 0, 0);

    let maximum = state_fixture(128,128,128,true).encode().unwrap();
    assert_eq!(maximum.len(),2_189_443);
    for (i,(start,count)) in [(0u64,1_000_000u64),(1_000_000,1_000_000),(2_000_000,189_443),
                             (999_980,80),(2_189_443,0)].into_iter().enumerate() {
        state_observation(&mut out, &format!("maximum-window-{i}"), &maximum, 0, start, count);
    }
    let reversed = state_reverse(&maximum,7);
    state_observation(&mut out, "maximum-sorted-window", &reversed, 1, 999_980,80);
    let max_layout = state_layout(&maximum);
    let mut outside = maximum.clone();
    outside[max_layout.records.last().unwrap().0 + 156 + 40] ^= 1;
    state_observation(&mut out, "maximum-outside-window", &outside, 0, 0,1_000_000);
}
