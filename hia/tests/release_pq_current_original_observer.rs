// Appended as a cfg(test) child of the complete, unchanged original PQ tests.
// Every state below is produced by actual original bootstrap/accept/rotation/
// recovery calls. This observer does not implement the current-use policy.
use super::*;
use std::{fs::OpenOptions, io::Write};

fn frame(
    authority: &PqReleaseAuthorityV1,
    role: PqReleaseRoleV1,
    content: ReleaseDigestV1,
    checkpoint: ReleaseDigestV1,
    now: u64,
) -> Vec<u8> {
    let mut bytes = b"RLCUR001".to_vec();
    for value in [
        role as u64,
        now,
        authority.time_floor,
        authority.root.generation,
        authority.root.expires_at,
    ] {
        bytes.extend(value.to_le_bytes());
    }
    bytes.extend(authority.checkpoint);
    bytes.extend(checkpoint);
    bytes.extend(content);
    for role in ROLES {
        if let Some(current) = authority.current.get(&role) {
            bytes.extend(1u64.to_le_bytes());
            bytes.extend(current.content);
            bytes.extend(current.root_generation.to_le_bytes());
            bytes.extend(current.expires_at.to_le_bytes());
        } else {
            bytes.extend([0; 56]);
        }
    }
    assert_eq!(bytes.len(), 368);
    bytes
}

fn state(authority: &PqReleaseAuthorityV1) -> Vec<u8> {
    let mut bytes = authority.root.signing_message().unwrap();
    bytes.extend(authority.root_digest);
    bytes.extend(authority.checkpoint);
    bytes.extend(authority.time_floor.to_le_bytes());
    bytes.extend((authority.event_count as u64).to_le_bytes());
    for role in ROLES {
        bytes.push(role as u8);
        bytes.extend(authority.role_version(role).to_le_bytes());
        if let Some(current) = authority.current.get(&role) {
            bytes.push(1);
            bytes.extend(current.content);
            bytes.extend(current.root_generation.to_le_bytes());
            bytes.extend(current.expires_at.to_le_bytes());
        } else {
            bytes.push(0);
        }
    }
    bytes.extend((authority.history.len() as u64).to_le_bytes());
    for (role, content) in &authority.history {
        bytes.push(*role as u8);
        bytes.extend(content);
    }
    bytes.extend((authority.retired.len() as u64).to_le_bytes());
    for key in &authority.retired {
        bytes.extend(key);
    }
    bytes
}

fn emit(
    rows: &mut Vec<(String, Vec<u8>, u8)>,
    label: String,
    authority: &PqReleaseAuthorityV1,
    role: PqReleaseRoleV1,
    content: ReleaseDigestV1,
    checkpoint: ReleaseDigestV1,
    now: u64,
) {
    let before = state(authority);
    let request = frame(authority, role, content, checkpoint, now);
    let observed = authority.check_current(role, content, checkpoint, now);
    assert_eq!(
        state(authority),
        before,
        "a read changed original owner state"
    );
    let status = match observed {
        Ok(()) => 0,
        Err(PqReleaseErrorV1::ClockRollback) => 202,
        Err(PqReleaseErrorV1::Expired) => 203,
        Err(PqReleaseErrorV1::WrongAuthority) => 204,
        Err(PqReleaseErrorV1::CheckpointConflict) => 205,
        Err(PqReleaseErrorV1::NotCurrent) => 209,
        Err(PqReleaseErrorV1::UnpublishedActivation) => 210,
        unexpected => panic!("unexpected actual owner result: {unexpected:?}"),
    };
    rows.push((label, request, status));
}

fn observe_stage(
    rows: &mut Vec<(String, Vec<u8>, u8)>,
    stage: &str,
    authority: &PqReleaseAuthorityV1,
) {
    for role in ROLES {
        let content = authority.current_content(role).unwrap_or([0xab; 32]);
        for (index, now) in [
            authority.time_floor.saturating_sub(1),
            authority.time_floor,
            authority.time_floor.saturating_add(1),
            29,
            30,
            31,
            32,
            33,
            34,
            35,
            899,
            900,
            999,
            1000,
            u64::MAX,
        ]
        .into_iter()
        .enumerate()
        {
            emit(
                rows,
                format!("{stage}-role-{}-time-{index}", role as u8),
                authority,
                role,
                content,
                authority.checkpoint(),
                now,
            );
        }
        let mut changed = content;
        changed[31] ^= 1;
        emit(
            rows,
            format!("{stage}-role-{}-changed-content", role as u8),
            authority,
            role,
            changed,
            authority.checkpoint(),
            authority.time_floor,
        );
        let mut stale = authority.checkpoint();
        stale[0] ^= 1;
        emit(
            rows,
            format!("{stage}-role-{}-stale-checkpoint", role as u8),
            authority,
            role,
            content,
            stale,
            0,
        );
    }
}

fn admit(
    fixture: &Fixture,
    authority: &mut PqReleaseAuthorityV1,
    events: &mut Vec<PqReleaseEventV1>,
    metadata: PqReleaseMetadataV1,
    now: u64,
) {
    let signed = sign_metadata(fixture, &metadata);
    authority.accept(&metadata, &signed, now).unwrap();
    events.push(PqReleaseEventV1::Release {
        metadata,
        signatures: signed,
        observed_at: now,
    });
}

#[test]
fn native_current_release_original_history() {
    let f = fixture(0);
    let mut a = authority(&f);
    let mut rows = Vec::new();
    let mut events = Vec::new();
    observe_stage(&mut rows, "bootstrap", &a);

    let role = PqReleaseRoleV1::NodeSoftware;
    let mut b = bundle(a.bundle_signer_identity(role));
    let mut m = metadata(&a, role, 20);
    m.content = b.bundle_digest.0;
    let signed = sign_metadata(&f, &m);
    b.signature_digest = Digest32V0(pq_release_signature_digest_v1(&signed).unwrap());
    let (verified, accepted) = a.accept_bundle(&b, &[], &m, &signed, 20).unwrap();
    assert_eq!(verified.bundle_digest.0, accepted.content());
    events.push(PqReleaseEventV1::Release {
        metadata: m,
        signatures: signed,
        observed_at: 20,
    });
    observe_stage(&mut rows, "actual-bundle", &a);

    let mut protocol = metadata(&a, PqReleaseRoleV1::ProtocolConfiguration, 21);
    protocol.expires_at = 30;
    admit(&f, &mut a, &mut events, protocol, 20);
    observe_stage(&mut rows, "protocol", &a);

    let mut manifest = metadata(&a, PqReleaseRoleV1::CellManifest, 40);
    manifest.expires_at = 30;
    admit(&f, &mut a, &mut events, manifest, 20);
    observe_stage(&mut rows, "manifest", &a);

    let activation = metadata(&a, PqReleaseRoleV1::CellActivation, 40);
    admit(&f, &mut a, &mut events, activation, 21);
    observe_stage(&mut rows, "activation", &a);
    assert_eq!(
        a.check_current(
            PqReleaseRoleV1::CellActivation,
            [40; 32],
            a.checkpoint(),
            29
        ),
        Ok(())
    );
    assert_eq!(
        a.check_current(
            PqReleaseRoleV1::CellActivation,
            [40; 32],
            a.checkpoint(),
            30
        ),
        Err(PqReleaseErrorV1::UnpublishedActivation)
    );

    let replacement = metadata(&a, PqReleaseRoleV1::CellManifest, 41);
    admit(&f, &mut a, &mut events, replacement, 30);
    observe_stage(&mut rows, "replaced-manifest", &a);
    let mut restoration = metadata(&a, PqReleaseRoleV1::CellManifest, 40);
    restoration.approved_content_rollback = true;
    admit(&f, &mut a, &mut events, restoration, 31);
    observe_stage(&mut rows, "restored-manifest", &a);
    let old_frontier = a.checkpoint();
    let old_events = events.clone();

    let next_fixture = fixture(20);
    let mut next = next_fixture.root.clone();
    next.generation = 2;
    next.previous_root_digest = a.root_digest();
    let message = next.signing_message().unwrap();
    let old_signatures = signatures(&f, &f.root.offline_root, &message);
    let new_signatures = signatures(&next_fixture, &next.offline_root, &message);
    a.rotate_root(next.clone(), &old_signatures, &new_signatures, 32)
        .unwrap();
    events.push(PqReleaseEventV1::RootRotation {
        root: next,
        old_signatures,
        new_signatures,
        observed_at: 32,
    });
    observe_stage(&mut rows, "rotated-root", &a);

    let mut recovered = PqReleaseAuthorityV1::recover_pinned(
        f.root.clone(),
        f.root.digest().unwrap(),
        10,
        &events,
        a.checkpoint(),
    )
    .unwrap();
    assert_eq!(state(&recovered), state(&a));
    observe_stage(&mut rows, "recovered", &recovered);

    let renewal = metadata(&recovered, PqReleaseRoleV1::NodeSoftware, 20);
    let before = state(&recovered);
    assert_eq!(
        recovered.accept(&renewal, &sign_metadata(&f, &renewal), 33),
        Err(PqReleaseErrorV1::UnknownSigner)
    );
    assert_eq!(state(&recovered), before);
    admit(&next_fixture, &mut recovered, &mut events, renewal, 33);
    observe_stage(&mut rows, "renewed-node", &recovered);

    let renewal = metadata(&recovered, PqReleaseRoleV1::CellManifest, 40);
    admit(&next_fixture, &mut recovered, &mut events, renewal, 34);
    observe_stage(&mut rows, "renewed-manifest", &recovered);
    let renewal = metadata(&recovered, PqReleaseRoleV1::CellActivation, 40);
    admit(&next_fixture, &mut recovered, &mut events, renewal, 35);
    observe_stage(&mut rows, "renewed-activation", &recovered);

    let old = PqReleaseAuthorityV1::recover_pinned(
        f.root.clone(),
        f.root.digest().unwrap(),
        10,
        &old_events,
        old_frontier,
    )
    .unwrap();
    observe_stage(&mut rows, "older-recovered-owner", &old);
    emit(
        &mut rows,
        "rollback-against-independent-future-checkpoint".into(),
        &old,
        PqReleaseRoleV1::NodeSoftware,
        verified.bundle_digest.0,
        recovered.checkpoint(),
        35,
    );
    assert_eq!(
        old.check_current(
            PqReleaseRoleV1::NodeSoftware,
            verified.bundle_digest.0,
            recovered.checkpoint(),
            35
        ),
        Err(PqReleaseErrorV1::CheckpointConflict)
    );
    assert_eq!(events.len(), 10);
    assert_eq!(rows.len(), 885);
    assert_eq!(
        rows.iter()
            .map(|(_, _, code)| *code)
            .collect::<BTreeSet<_>>(),
        BTreeSet::from([0, 202, 203, 204, 205, 209, 210])
    );
    let output = std::env::var_os("TRNM_HIA_RELEASE_CURRENT_ORIGINAL_OUTPUT").unwrap();
    let mut output = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(output)
        .unwrap();
    output.write_all(b"RLCRO001").unwrap();
    output
        .write_all(&(rows.len() as u64).to_le_bytes())
        .unwrap();
    for (label, request, result) in rows {
        let length = u16::try_from(label.len()).unwrap();
        output.write_all(&length.to_le_bytes()).unwrap();
        output.write_all(label.as_bytes()).unwrap();
        output.write_all(&request).unwrap();
        output.write_all(&[result]).unwrap();
    }
    output.sync_all().unwrap();
}
