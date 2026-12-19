// Locked Rust owner fixture. It outputs only public bytes; all signing keys
// originate in and are dropped in this one offline synthetic test process.
use std::{
    collections::BTreeMap,
    fs::File,
    io::{self, Read, Write},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_protocol::{
    content_commitment::{ContentContextV1, ContentKind, ContentReadBudget},
    crypto_profile::{CryptoProfile, ProfileBinding, ProfileScope},
    pq_frame::ml_dsa_65_key_id_from_spki,
};
use trnm_release_bundle::{
    ArtifactEntryV0, BuildInputV0, BuilderProvenanceV0, Digest32V0, ExactSourceV0, ReleaseBundleV0,
    SbomPackageV0,
    content_v1::observe_release_file_v1,
    pq_release::{
        PqReleaseAuthorityV1, PqReleaseErrorV1, PqReleaseMetadataV1, PqReleaseRoleKeysV1,
        PqReleaseRoleV1, PqReleaseRootV1, PqReleaseSignatureV1, pq_release_signature_digest_v1,
    },
};
use zeroize::Zeroizing;

const NODE: PqReleaseRoleV1 = PqReleaseRoleV1::NodeSoftware;
const ROOT_NETWORK: [u8; 32] = [0xa1; 32];
const ROOT_EXPIRY: u64 = 100;
const NOW: u64 = 9;

fn ephemeral(random: &mut File) -> PqNativeSigningKey {
    let mut seed = Zeroizing::new([0; 32]);
    random.read_exact(seed.as_mut()).unwrap();
    let public = PqNativeSigningKey::public_spki_from_seed(&seed);
    PqNativeSigningKey::from_owned_seed(seed, ml_dsa_65_key_id_from_spki(&public).unwrap()).unwrap()
}
fn pins(keys: &[PqNativeSigningKey]) -> PqReleaseRoleKeysV1 {
    PqReleaseRoleKeysV1 {
        threshold: keys.len() as u16,
        keys: keys
            .iter()
            .map(|k| (k.public_key_id(), k.public_spki().to_vec()))
            .collect(),
    }
}

fn public_metadata(m: &PqReleaseMetadataV1) -> Vec<u8> {
    let mut v = vec![m.role as u8];
    v.extend(m.network_id);
    for n in [m.root_generation, m.role_version, m.expires_at] {
        v.extend(n.to_le_bytes());
    }
    v.extend(m.expected_checkpoint);
    v.push(u8::from(m.previous_content.is_some()));
    v.extend(m.previous_content.unwrap_or([0; 32]));
    v.extend(m.content);
    v.push(u8::from(m.approved_content_rollback));
    v
}

fn issue(input: &[u8], file: &mut File, out: &mut impl Write) -> io::Result<()> {
    let (template, required, tail) = decode(input);
    let mut random = File::open("/dev/urandom")?;
    let mut node = [ephemeral(&mut random), ephemeral(&mut random)];
    node.sort_by_key(PqNativeSigningKey::public_key_id);
    let other = [
        ephemeral(&mut random),
        ephemeral(&mut random),
        ephemeral(&mut random),
        ephemeral(&mut random),
    ];
    let root = PqReleaseRootV1 {
        network_id: ROOT_NETWORK,
        generation: 1,
        expires_at: ROOT_EXPIRY,
        previous_root_digest: [0; 32],
        offline_root: pins(&other[..1]),
        roles: BTreeMap::from([
            (NODE, pins(&node)),
            (PqReleaseRoleV1::ProtocolConfiguration, pins(&other[1..2])),
            (PqReleaseRoleV1::CellManifest, pins(&other[2..3])),
            (PqReleaseRoleV1::CellActivation, pins(&other[3..4])),
        ]),
    };
    let pin = root.digest().unwrap();
    let initial = PqReleaseAuthorityV1::bootstrap_pinned(root.clone(), pin, NOW).unwrap();
    let checkpoint = initial.checkpoint();
    out.write_all(&ROOT_NETWORK)?;
    out.write_all(&checkpoint)?;
    for n in [ROOT_EXPIRY, NOW] {
        out.write_all(&n.to_le_bytes())?;
    }
    for k in &node {
        out.write_all(&k.public_key_id())?;
        out.write_all(k.public_spki())?;
    }
    assert_eq!(template.artifacts.len(), 1);
    let profile = CryptoProfile::CandidateMlDsa65V1
        .bind(ProfileBinding {
            network: [1; 32],
            parameters: [2; 32],
            genesis: [3; 32],
            protocol_version: 1,
            scope: ProfileScope::WholeSystemCandidate,
            activation_height: 0,
            retirement_height: None,
        })
        .unwrap();
    let context =
        ContentContextV1::new(&profile, ContentKind::ReleaseArtifact, [7; 64], 1).unwrap();
    let mut budget = ContentReadBudget::new(1, 1 << 20).unwrap();
    let held = observe_release_file_v1(&context, &mut budget, &template.artifacts[0], file)
        .expect("fresh original retained artifact");
    let claim = held.claim().encode();
    assert_eq!(claim.len(), 213);
    out.write_all(&claim)?;
    out.write_all(&budget.reads_reserved().to_le_bytes())?;
    out.write_all(&budget.bytes_reserved().to_le_bytes())?;
    for index in 0..14 {
        let mut authority = PqReleaseAuthorityV1::bootstrap_pinned(root.clone(), pin, NOW).unwrap();
        let mut bundle = template.clone();
        bundle.signer_identity_digest = Digest32V0(authority.bundle_signer_identity(NODE));
        if index == 11 {
            bundle.signer_identity_digest.0[0] ^= 1;
        }
        bundle.bundle_digest = bundle.canonical_digest();
        let mut metadata = PqReleaseMetadataV1 {
            network_id: ROOT_NETWORK,
            role: NODE,
            root_generation: 1,
            role_version: 1,
            expires_at: 90,
            expected_checkpoint: checkpoint,
            previous_content: None,
            content: bundle.bundle_digest.0,
            approved_content_rollback: false,
        };
        match index {
            1 | 3 | 10 => metadata.root_generation = 2,
            2 => metadata.network_id[0] ^= 1,
            4 | 8 | 9 | 12 => metadata.expected_checkpoint[0] ^= 1,
            6 => metadata.role = PqReleaseRoleV1::ProtocolConfiguration,
            7 => metadata.content[0] ^= 1,
            _ => {}
        }
        if index == 10 {
            metadata.expires_at = NOW;
        }
        let selected = [&node[0], if index == 13 { &other[1] } else { &node[1] }];
        let mut signatures: Vec<_> = selected
            .into_iter()
            .map(|k| PqReleaseSignatureV1 {
                key_id: k.public_key_id(),
                signature: k
                    .sign_exact_message(&metadata.signing_message())
                    .unwrap()
                    .to_vec(),
            })
            .collect();
        if matches!(index, 3 | 5 | 9) {
            signatures[0].signature[0] ^= 1;
        }
        bundle.signature_digest = Digest32V0(pq_release_signature_digest_v1(&signatures).unwrap());
        if index == 4 {
            bundle.signature_digest.0[0] ^= 1;
        }
        if index == 12 {
            signatures[1] = signatures[0].clone();
        }
        if matches!(index, 5..=7) {
            bundle.exact_source.dirty = true;
        }
        let outcome = authority.accept_bundle(&bundle, &required, &metadata, &signatures, NOW);
        let (code, observed) = match outcome {
            Ok((_, verified)) => {
                assert_eq!(verified.checkpoint(), authority.checkpoint());
                assert_ne!(verified.checkpoint(), checkpoint);
                (0, verified.checkpoint())
            }
            Err(PqReleaseErrorV1::BundleBinding) => (1, [0; 32]),
            Err(PqReleaseErrorV1::InvalidBundle) => (2, [0; 32]),
            Err(PqReleaseErrorV1::Expired) => (203, [0; 32]),
            Err(PqReleaseErrorV1::WrongAuthority) => (204, [0; 32]),
            Err(PqReleaseErrorV1::CheckpointConflict) => (205, [0; 32]),
            result => panic!("unexpected locked original bundle result: {result:?}"),
        };
        if code != 0 {
            assert_eq!(
                authority.checkpoint(),
                checkpoint,
                "refusal mutated original state"
            );
            assert_eq!(authority.role_version(NODE), 0);
            assert_eq!(authority.current_content(NODE), None);
        }
        let mut frame = input.to_vec();
        frame[42..74].copy_from_slice(&bundle.signer_identity_digest.0);
        frame[74..106].copy_from_slice(&bundle.signature_digest.0);
        frame[298] = u8::from(bundle.exact_source.dirty);
        frame[tail..tail + 32].copy_from_slice(&bundle.bundle_digest.0);
        out.write_all(&[code])?;
        out.write_all(&observed)?;
        out.write_all(&public_metadata(&metadata))?;
        for sig in &signatures {
            out.write_all(&sig.key_id)?;
            out.write_all(&sig.signature)?;
        }
        out.write_all(&frame)?;
    }
    // New private fixture namespace: public configuration from this exact
    // original owner. No key seed, signature domain or production schema changes.
    let config = public_root(&root);
    out.write_all(b"RHCFR001")?;
    out.write_all(&(config.len() as u64).to_le_bytes())?;
    out.write_all(&pin)?;
    out.write_all(&NOW.to_le_bytes())?;
    out.write_all(&claim[..141])?;
    out.write_all(&config)?;
    Ok(())
}


fn public_root(root: &PqReleaseRootV1) -> Vec<u8> {
    fn group(out: &mut Vec<u8>, keys: &PqReleaseRoleKeysV1) {
        out.extend(u64::from(keys.threshold).to_le_bytes());
        out.extend((keys.keys.len() as u64).to_le_bytes());
        for (id, public) in &keys.keys {
            out.extend(id);
            out.extend((public.len() as u64).to_le_bytes());
            out.extend(public);
        }
    }
    let mut out = root.network_id.to_vec();
    out.extend(root.generation.to_le_bytes());
    out.extend(root.expires_at.to_le_bytes());
    out.extend(root.previous_root_digest);
    out.extend((root.roles.len() as u64).to_le_bytes());
    group(&mut out, &root.offline_root);
    for (role, keys) in &root.roles {
        out.extend((*role as u64).to_le_bytes());
        group(&mut out, keys);
    }
    out
}

fn main() -> io::Result<()> {
    let mut input = vec![];
    io::stdin().read_to_end(&mut input)?;
    let path = std::env::args_os().nth(1).expect("synthetic fixture path");
    let mut file = File::open(path)?;
    issue(&input, &mut file, &mut io::stdout().lock())
}
