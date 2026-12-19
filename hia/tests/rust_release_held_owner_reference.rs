// Newly authored oracle. All business observations use the complete locked
// original crates. The interposed read/lseek functions invoke real Linux syscalls
// and only record actual calls on the private duplicate.
use std::{
    collections::BTreeMap,
    fs::File,
    io::{self, Read, Write},
    os::fd::{FromRawFd, IntoRawFd},
    sync::atomic::{AtomicI32, AtomicU64, Ordering},
};
use sha2::{Digest, Sha256};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_protocol::{
    content_commitment::{ContentClaimV1, ContentCommitmentError, ContentContextV1, ContentKind, ContentReadBudget},
    crypto_profile::{CryptoProfile, ProfileBinding, ProfileScope},
    pq_frame::ml_dsa_65_key_id_from_spki,
};
use trnm_release_bundle::{
    ArtifactEntryV0, BuildInputV0, BuilderProvenanceV0, Digest32V0, ExactSourceV0,
    ReleaseBundleV0, SbomPackageV0,
    content_v1::{observe_release_file_v1, ReleaseContentError},
    pq_release::{PqReleaseAuthorityV1, PqReleaseErrorV1, PqReleaseMetadataV1,
        PqReleaseRoleKeysV1, PqReleaseRoleV1, PqReleaseRootV1, PqReleaseSignatureV1,
        pq_release_signature_digest_v1},
};
use zeroize::Zeroizing;

const NODE: PqReleaseRoleV1 = PqReleaseRoleV1::NodeSoftware;
const NOW: u64 = 9;
const ROOT_NETWORK: [u8; 32] = [0xa1; 32];
static TRACK: AtomicI32 = AtomicI32::new(-1);
static READ_CALLS: AtomicU64 = AtomicU64::new(0);
static READ_BYTES: AtomicU64 = AtomicU64::new(0);
static LAST_ASK: AtomicU64 = AtomicU64::new(0);
static FIRST_OFFSET: AtomicU64 = AtomicU64::new(u64::MAX);
unsafe extern "C" { fn syscall(number: i64, ...) -> i64; }

#[unsafe(no_mangle)]
unsafe extern "C" fn read(fd: i32, buffer: *mut u8, count: usize) -> isize {
    let tracked = fd == TRACK.load(Ordering::Relaxed);
    if tracked {
        READ_CALLS.fetch_add(1, Ordering::Relaxed);
        LAST_ASK.store(count as u64, Ordering::Relaxed);
    }
    let result = unsafe { syscall(0, fd, buffer, count) };
    if tracked && result > 0 { READ_BYTES.fetch_add(result as u64, Ordering::Relaxed); }
    result as isize
}

#[unsafe(no_mangle)]
unsafe extern "C" fn lseek64(fd: i32, offset: i64, whence: i32) -> i64 {
    let result = unsafe { syscall(8, fd, offset, whence) };
    if fd == TRACK.load(Ordering::Relaxed) && result >= 0 {
        let _ = FIRST_OFFSET.compare_exchange(u64::MAX, result as u64, Ordering::Relaxed, Ordering::Relaxed);
    }
    result
}

fn le64(raw: &[u8], p: usize) -> u64 { u64::from_le_bytes(raw[p..p+8].try_into().unwrap()) }
fn put(out: &mut [u8], p: usize, n: u64) { out[p..p+8].copy_from_slice(&n.to_le_bytes()); }
fn role(value: u8) -> Option<PqReleaseRoleV1> {
    Some(match value {
        1 => NODE, 2 => PqReleaseRoleV1::ProtocolConfiguration,
        3 => PqReleaseRoleV1::CellManifest, 4 => PqReleaseRoleV1::CellActivation,
        _ => return None,
    })
}
fn metadata(raw: &[u8]) -> Option<PqReleaseMetadataV1> {
    if raw.len() != 155 || raw[89] > 1 || raw[154] > 1 || (raw[89] == 0 && raw[90..122] != [0; 32]) { return None; }
    Some(PqReleaseMetadataV1 {
        role: role(raw[0])?, network_id: raw[1..33].try_into().ok()?,
        root_generation: le64(raw, 33), role_version: le64(raw, 41), expires_at: le64(raw, 49),
        expected_checkpoint: raw[57..89].try_into().ok()?,
        previous_content: (raw[89] == 1).then(|| raw[90..122].try_into().unwrap()),
        content: raw[122..154].try_into().ok()?, approved_content_rollback: raw[154] == 1,
    })
}
fn public_metadata(m: &PqReleaseMetadataV1) -> Vec<u8> {
    let mut out = vec![m.role as u8]; out.extend(m.network_id);
    for value in [m.root_generation, m.role_version, m.expires_at] { out.extend(value.to_le_bytes()); }
    out.extend(m.expected_checkpoint); out.push(u8::from(m.previous_content.is_some()));
    out.extend(m.previous_content.unwrap_or([0; 32])); out.extend(m.content);
    out.push(u8::from(m.approved_content_rollback)); out
}
fn keys(raw: &[u8], p: &mut usize) -> Option<PqReleaseRoleKeysV1> {
    if raw.len().checked_sub(*p)? < 16 { return None; }
    let threshold = u16::try_from(le64(raw, *p)).ok()?;
    let n = usize::try_from(le64(raw, *p+8)).ok()?; *p += 16;
    if n > 17 { return None; }
    let mut keys = BTreeMap::new(); let mut previous = None;
    for _ in 0..n {
        if raw.len().checked_sub(*p)? < 40 { return None; }
        let id: [u8; 32] = raw[*p..*p+32].try_into().ok()?;
        if previous.is_some_and(|old| old >= id) { return None; }
        let width = usize::try_from(le64(raw, *p+32)).ok()?; *p += 40;
        if width > 4096 || raw.len().checked_sub(*p)? < width { return None; }
        keys.insert(id, raw[*p..*p+width].to_vec()); *p += width; previous = Some(id);
    }
    Some(PqReleaseRoleKeysV1 { threshold, keys })
}
fn root(raw: &[u8]) -> Option<PqReleaseRootV1> {
    if !(104..=352000).contains(&raw.len()) { return None; }
    let count = le64(raw, 80); if count > 4 { return None; }
    let mut p = 88; let offline_root = keys(raw, &mut p)?;
    let mut roles = BTreeMap::new(); let mut previous = 0;
    for _ in 0..count {
        if raw.len().checked_sub(p)? < 8 { return None; }
        let tag = le64(raw, p); p += 8;
        if tag <= previous || tag > 4 { return None; }
        roles.insert(role(tag as u8)?, keys(raw, &mut p)?); previous = tag;
    }
    if p != raw.len() { return None; }
    Some(PqReleaseRootV1 { network_id: raw[..32].try_into().ok()?, generation: le64(raw, 32),
        expires_at: le64(raw, 40), previous_root_digest: raw[48..80].try_into().ok()?, offline_root, roles })
}
fn encode_root(root: &PqReleaseRootV1) -> Vec<u8> {
    fn group(out: &mut Vec<u8>, keys: &PqReleaseRoleKeysV1) {
        out.extend(u64::from(keys.threshold).to_le_bytes()); out.extend((keys.keys.len() as u64).to_le_bytes());
        for (id, public) in &keys.keys { out.extend(id); out.extend((public.len() as u64).to_le_bytes()); out.extend(public); }
    }
    let mut out = root.network_id.to_vec(); out.extend(root.generation.to_le_bytes()); out.extend(root.expires_at.to_le_bytes());
    out.extend(root.previous_root_digest); out.extend((root.roles.len() as u64).to_le_bytes()); group(&mut out, &root.offline_root);
    for (role, keys) in &root.roles { out.extend((*role as u64).to_le_bytes()); group(&mut out, keys); } out
}
fn bundle_shape(raw: &[u8]) -> bool {
    if !(2266..=195000).contains(&raw.len()) || le16(raw, 4) != 1 { return false; }
    let packages = le16(raw, 6); let required = le16(raw, 8);
    if packages > 64 || required > 64 { return false; }
    let end = 1944 + 1351 * packages + 772 * required;
    if end + 322 > raw.len() { return false; }
    let count = le16(raw, end);
    if count > 64 || end + 322 + count * 578 != raw.len() { return false; }
    if le16(raw, 0) > 512 || le16(raw, 2) > 256 || raw[298] > 1 || le16(raw, 1067) > 512 || le16(raw, 1069) > 256 || raw[1079] > 1 { return false; }
    for r in raw[1944..1944+1351*packages].chunks_exact(1351) {
        if le16(r, 0) > 512 || le16(r, 2) > 256 || le16(r, 4) > 512 || r[6] > 1 { return false; }
    }
    for r in raw[1944+1351*packages..end].chunks_exact(772) {
        if le16(r, 0) > 512 || le16(r, 2) > 256 { return false; }
    }
    for r in raw[end+322..].chunks_exact(578) { if le16(r, 0) > 512 { return false; } }
    true
}
struct Frame<'a> {
    root: PqReleaseRootV1, pin: [u8; 32], initialize: u64, now: u64,
    max_reads: u64, max_bytes: u64, context: ContentContextV1, expected: ContentClaimV1,
    bundle: ReleaseBundleV0, required: Vec<(Vec<u8>, Vec<u8>)>, metadata: PqReleaseMetadataV1,
    metadata_raw: &'a [u8], signatures: Vec<PqReleaseSignatureV1>,
}
fn parse(raw: &[u8]) -> Option<Frame<'_>> {
    if !(450..=1048576).contains(&raw.len()) || &raw[..8] != b"RHOFD001" { return None; }
    let rn = usize::try_from(le64(raw, 8)).ok()?; let bn = usize::try_from(le64(raw, 16)).ok()?;
    let sn = usize::try_from(le64(raw, 24)).ok()?;
    if !(104..=352000).contains(&rn) || !(2266..=195000).contains(&bn) || sn > 32 || raw.len() != 450+rn+bn+157+4130*sn { return None; }
    let mut context_raw = [0; 213]; context_raw[..141].copy_from_slice(&raw[96..237]);
    let context = *ContentClaimV1::decode(&context_raw).ok()?.context();
    let expected = ContentClaimV1::decode(&raw[237..450]).ok()?;
    let root = root(&raw[450..450+rn])?; let p = 450+rn;
    if !bundle_shape(&raw[p..p+bn]) { return None; }
    let (bundle, required, _) = decode(&raw[p..p+bn]);
    let metadata_raw = &raw[p+bn..p+bn+155]; let metadata = metadata(metadata_raw)?;
    let sigs = &raw[p+bn+155..]; if le16(sigs, 0) != sn { return None; }
    let mut signatures = Vec::new();
    for s in sigs[2..].chunks_exact(4130) {
        let n = le16(s, 32); if n > 4096 { return None; }
        signatures.push(PqReleaseSignatureV1 { key_id: s[..32].try_into().ok()?, signature: s[34..34+n].to_vec() });
    }
    Some(Frame { root, pin: raw[64..96].try_into().ok()?, initialize: le64(raw, 32), now: le64(raw, 40),
        max_reads: le64(raw, 48), max_bytes: le64(raw, 56), context, expected, bundle, required, metadata, metadata_raw, signatures })
}
fn root_code(error: PqReleaseErrorV1) -> u64 {
    match error { PqReleaseErrorV1::InvalidRoot => 1, PqReleaseErrorV1::InvalidThreshold => 2,
        PqReleaseErrorV1::InvalidKey => 3, PqReleaseErrorV1::MissingRole => 4,
        PqReleaseErrorV1::CrossRoleKey => 5, PqReleaseErrorV1::RootPin => 6,
        other => panic!("unexpected initial-root error: {other:?}") }
}
fn bundle_code(error: PqReleaseErrorV1) -> u64 {
    match error { PqReleaseErrorV1::BundleBinding => 1, PqReleaseErrorV1::InvalidBundle => 2,
        PqReleaseErrorV1::HistoryFull => 201, PqReleaseErrorV1::ClockRollback => 202,
        PqReleaseErrorV1::Expired => 203, PqReleaseErrorV1::WrongAuthority => 204,
        PqReleaseErrorV1::CheckpointConflict => 205, PqReleaseErrorV1::VersionRollback => 206,
        PqReleaseErrorV1::InvalidContent => 207, PqReleaseErrorV1::RollbackApproval => 208,
        other => panic!("unexpected original bundle error: {other:?}") }
}
fn fail(out: &mut [u8], category: u64, detail: u64) { put(out, 8, category); put(out, 16, detail); }
fn file_error(out: &mut [u8], error: ReleaseContentError) {
    let detail = match error {
        ReleaseContentError::InvalidArtifact => 1, ReleaseContentError::LegacyLocatorMismatch => 6,
        ReleaseContentError::FileIdentity => 101,
        ReleaseContentError::Io(e) | ReleaseContentError::Content(ContentCommitmentError::Io(e)) => {
            put(out, 64, e.raw_os_error().unwrap_or(0) as u64); 4
        }
        ReleaseContentError::Content(ContentCommitmentError::Budget) => 2,
        ReleaseContentError::Content(ContentCommitmentError::Truncated) => 3,
        ReleaseContentError::Content(ContentCommitmentError::TrailingBytes) => 5,
        other => panic!("unexpected original File observation error: {other:?}"),
    }; fail(out, 2, detail);
}
fn observe(frame: Frame<'_>) -> [u8; 512] {
    let mut out = [0; 512]; out[..8].copy_from_slice(b"RHORES01");
    let mut authority = match PqReleaseAuthorityV1::bootstrap_pinned(frame.root.clone(), frame.pin, frame.initialize) {
        Ok(owner) => owner, Err(error) => { fail(&mut out, 1, root_code(error)); return out; }
    };
    let initial = authority.checkpoint();
    out[96..128].copy_from_slice(&initial); out[128..160].copy_from_slice(&initial);
    out[160..192].copy_from_slice(&authority.root_digest());
    let mut budget = match ContentReadBudget::new(frame.max_reads, frame.max_bytes) {
        Ok(budget) => budget, Err(ContentCommitmentError::Budget) => { fail(&mut out, 2, 2); return out; }
        other => panic!("unexpected budget construction: {other:?}"),
    };
    let duplicated = unsafe { syscall(72, 3_i32, 1030_i32, 4_i32) };
    if duplicated < 0 { put(&mut out, 64, io::Error::last_os_error().raw_os_error().unwrap_or(0) as u64); fail(&mut out, 2, 4); return out; }
    put(&mut out, 72, 1);
    let fd = i32::try_from(duplicated).unwrap(); let mut file = unsafe { File::from_raw_fd(fd) };
    // Local read-only contract, additional to the original File API. Metadata
    // is attempted first, as in the native carrier, before the access-mode check.
    let early = match file.metadata() {
        Err(error) => Some(ReleaseContentError::Io(error)),
        Ok(_) => {
            let flags = unsafe { syscall(72, fd, 3_i32) };
            if flags < 0 { Some(ReleaseContentError::Io(io::Error::last_os_error())) }
            else if flags & 3 != 0 { Some(ReleaseContentError::FileIdentity) } else { None }
        }
    };
    TRACK.store(fd, Ordering::Relaxed);
    let observed = if let Some(error) = early { Err(error) }
        else { observe_release_file_v1(&frame.context, &mut budget, &frame.bundle.artifacts[0], &mut file) };
    TRACK.store(-1, Ordering::Relaxed);
    put(&mut out, 24, READ_CALLS.load(Ordering::Relaxed)); put(&mut out, 32, READ_BYTES.load(Ordering::Relaxed));
    put(&mut out, 40, budget.reads_reserved()); put(&mut out, 48, budget.bytes_reserved()); put(&mut out, 56, u64::from(budget.exhausted()));
    let offset = FIRST_OFFSET.load(Ordering::Relaxed); put(&mut out, 88, if offset == u64::MAX { 0 } else { offset });
    put(&mut out, 488, LAST_ASK.load(Ordering::Relaxed));
    let observed = match observed { Ok(value) => Some(value), Err(error) => { file_error(&mut out, error); None } };
    put(&mut out, 80, 1);
    let closed = unsafe { syscall(3, file.into_raw_fd()) };
    if le64(&out, 8) != 0 { return out; }
    if closed != 0 { put(&mut out, 64, io::Error::last_os_error().raw_os_error().unwrap_or(0) as u64); fail(&mut out, 2, 102); return out; }
    let observed = observed.unwrap();
    if frame.expected.verify(&observed).is_err() { fail(&mut out, 3, 112); return out; }
    let mut snapshot = vec![0; 334]; snapshot[..155].copy_from_slice(frame.metadata_raw);
    snapshot[155..187].copy_from_slice(&initial); snapshot[187..219].copy_from_slice(&frame.root.network_id);
    put(&mut snapshot, 219, frame.root.generation); put(&mut snapshot, 227, frame.root.expires_at);
    snapshot[235..267].copy_from_slice(&initial); put(&mut snapshot, 308, frame.initialize); put(&mut snapshot, 316, frame.now);
    match authority.accept_bundle(&frame.bundle, &frame.required, &frame.metadata, &frame.signatures, frame.now) {
        Err(error) => {
            assert_eq!(authority.checkpoint(), initial); assert_eq!(authority.role_version(NODE), 0);
            assert_eq!(authority.current_content(NODE), None); fail(&mut out, 4, bundle_code(error));
        }
        Ok((_, accepted)) => {
            assert_eq!(accepted.checkpoint(), authority.checkpoint()); assert_eq!(accepted.version(), authority.role_version(NODE));
            out[128..160].copy_from_slice(&authority.checkpoint()); put(&mut out, 192, authority.role_version(NODE));
            put(&mut out, 200, 1); out[208..240].copy_from_slice(&authority.current_content(NODE).unwrap());
            out[240..453].copy_from_slice(&observed.claim().encode());
            let mut hash = Sha256::new(); hash.update(b"TRNM/HIA/PQ/BundleShadowSnapshot/v1\0"); hash.update(snapshot);
            out[456..488].copy_from_slice(&hash.finalize());
        }
    }
    out
}

fn ephemeral(random: &mut File) -> PqNativeSigningKey {
    let mut seed = Zeroizing::new([0; 32]); random.read_exact(seed.as_mut()).unwrap();
    let public = PqNativeSigningKey::public_spki_from_seed(&seed);
    PqNativeSigningKey::from_owned_seed(seed, ml_dsa_65_key_id_from_spki(&public).unwrap()).unwrap()
}
fn pins(keys: &[PqNativeSigningKey]) -> PqReleaseRoleKeysV1 {
    PqReleaseRoleKeysV1 { threshold: keys.len() as u16,
        keys: keys.iter().map(|k| (k.public_key_id(), k.public_spki().to_vec())).collect() }
}
fn issue(input: &[u8], path: &std::path::Path, variant: u64, count: usize) -> Vec<u8> {
    assert!((1..=16).contains(&count)); assert!(bundle_shape(input));
    let (mut bundle, _, tail) = decode(input); let mut random = File::open("/dev/urandom").unwrap();
    let mut node: Vec<_> = (0..count).map(|_| ephemeral(&mut random)).collect(); node.sort_by_key(PqNativeSigningKey::public_key_id);
    let others: Vec<_> = (0..4).map(|_| ephemeral(&mut random)).collect();
    let root = PqReleaseRootV1 { network_id: ROOT_NETWORK, generation: 1, expires_at: 100, previous_root_digest: [0; 32],
        offline_root: pins(&others[..1]), roles: BTreeMap::from([(NODE, pins(&node)),
        (PqReleaseRoleV1::ProtocolConfiguration, pins(&others[1..2])), (PqReleaseRoleV1::CellManifest, pins(&others[2..3])),
        (PqReleaseRoleV1::CellActivation, pins(&others[3..4]))]) };
    let pin = root.digest().unwrap(); let authority = PqReleaseAuthorityV1::bootstrap_pinned(root.clone(), pin, NOW).unwrap();
    let profile = CryptoProfile::CandidateMlDsa65V1.bind(ProfileBinding { network: [1; 32], parameters: [2; 32], genesis: [3; 32],
        protocol_version: 1, scope: ProfileScope::WholeSystemCandidate, activation_height: 0, retirement_height: None }).unwrap();
    let context = ContentContextV1::new(&profile, ContentKind::ReleaseArtifact, [7; 64], 1).unwrap();
    let mut budget = ContentReadBudget::new(1, u64::MAX).unwrap();
    let observed = observe_release_file_v1(&context, &mut budget, &bundle.artifacts[0], &mut File::open(path).unwrap()).unwrap();
    let claim = observed.claim().encode();
    bundle.signer_identity_digest = Digest32V0(authority.bundle_signer_identity(NODE));
    if variant == 11 { bundle.signer_identity_digest.0[0] ^= 1; }
    bundle.bundle_digest = bundle.canonical_digest();
    let mut metadata = PqReleaseMetadataV1 { network_id: ROOT_NETWORK, role: NODE, root_generation: 1, role_version: 1,
        expires_at: 90, expected_checkpoint: authority.checkpoint(), previous_content: None,
        content: bundle.bundle_digest.0, approved_content_rollback: false };
    match variant {
        1 | 3 | 10 => metadata.root_generation = 2, 2 => metadata.network_id[0] ^= 1,
        4 | 8 | 9 | 12 => metadata.expected_checkpoint[0] ^= 1,
        6 => metadata.role = PqReleaseRoleV1::ProtocolConfiguration, 7 => metadata.content[0] ^= 1,
        14 => metadata.previous_content = Some([0; 32]), 15 => metadata.role_version = 2,
        16 => metadata.expires_at = 101, 17 => metadata.approved_content_rollback = true, _ => {}
    }
    if variant == 10 { metadata.expires_at = NOW; }
    let mut signatures: Vec<_> = node.iter().enumerate().map(|(j, key)| {
        let selected = if variant == 13 && j == count - 1 { &others[1] } else { key };
        PqReleaseSignatureV1 { key_id: selected.public_key_id(), signature: selected.sign_exact_message(&metadata.signing_message()).unwrap().to_vec() }
    }).collect();
    if matches!(variant, 3 | 5 | 9) { signatures[0].signature[0] ^= 1; }
    bundle.signature_digest = Digest32V0(pq_release_signature_digest_v1(&signatures).unwrap());
    if variant == 4 { bundle.signature_digest.0[0] ^= 1; }
    if variant == 12 { assert!(count > 1); signatures[1] = signatures[0].clone(); }
    if matches!(variant, 5..=7) { bundle.exact_source.dirty = true; }
    let mut unsigned = input.to_vec(); unsigned[42..74].copy_from_slice(&bundle.signer_identity_digest.0);
    unsigned[74..106].copy_from_slice(&bundle.signature_digest.0); unsigned[298] = u8::from(bundle.exact_source.dirty);
    unsigned[tail..tail+32].copy_from_slice(&bundle.bundle_digest.0);
    let root = encode_root(&root); let mut out = b"RHOFD001".to_vec();
    for n in [root.len() as u64, unsigned.len() as u64, signatures.len() as u64, NOW, NOW, 1, u64::MAX] { out.extend(n.to_le_bytes()); }
    out.extend(pin); out.extend(&claim[..141]); out.extend(claim); out.extend(root); out.extend(unsigned); out.extend(public_metadata(&metadata));
    out.extend((signatures.len() as u16).to_le_bytes());
    for signature in signatures { out.extend(signature.key_id); out.extend((signature.signature.len() as u16).to_le_bytes());
        out.extend(&signature.signature); out.resize(out.len() + 4096 - signature.signature.len(), 0); }
    out
}
fn main() -> io::Result<()> {
    let mut raw = Vec::new(); io::stdin().take(1048577).read_to_end(&mut raw)?;
    let args: Vec<_> = std::env::args_os().collect();
    if args.get(1).is_some_and(|arg| arg == "--issue") {
        if args.len() != 5 { std::process::exit(64); }
        let variant = args[3].to_str().unwrap().parse().unwrap(); let count = args[4].to_str().unwrap().parse().unwrap();
        io::stdout().write_all(&issue(&raw, std::path::Path::new(&args[2]), variant, count))?;
    } else {
        if args.len() != 1 { std::process::exit(64); }
        let Some(frame) = parse(&raw) else { std::process::exit(64) };
        io::stdout().write_all(&observe(frame))?;
    }
    Ok(())
}
