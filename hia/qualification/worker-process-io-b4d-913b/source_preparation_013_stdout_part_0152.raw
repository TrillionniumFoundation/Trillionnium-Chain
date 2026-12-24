//! Fault injection is confined to this test module. The release call accepts
//! no image/descriptor/configuration override and only executes the exact versioned READY_IMAGE_SHA256.
use super::*;
use std::os::unix::fs::FileExt;

const HANG_IMAGE: &[u8] = include_bytes!("native/test_only_hang_ready_v1.elf");
const IO_IMAGE: &[u8] = include_bytes!("native/test_only_io_ready_v1.elf");

fn owners() -> (Settings, AuthenticatedServer, AuthenticatedClient, Vec<u8>) {
    let settings = Settings::development(Some(1)).unwrap();
    let server = DevelopmentIdentity::from_secret_hex(&hex::encode([71; 32])).unwrap();
    let peer = DevelopmentIdentity::from_secret_hex(&hex::encode([72; 32])).unwrap();
    let authentication =
        AuthenticatedServer::new(server.clone(), vec![peer.public_key().into()], 7).unwrap();
    let client = AuthenticatedClient::new(peer, server.public_key().into(), 7).unwrap();
    let wire = authenticated_request_bytes(&settings, &client, 1, Request::Head).unwrap();
    (settings, authentication, client, wire)
}

fn no_owned_descriptors() {
    use std::os::unix::fs::MetadataExt;
    let identities = LAST_OBJECTS.with(|value| value.borrow().clone());
    assert_eq!(identities.len(), 3);
    for entry in std::fs::read_dir("/proc/self/fd").unwrap() {
        if let Ok(metadata) = std::fs::metadata(entry.unwrap().path()) {
            assert!(
                !identities.contains(&(metadata.dev(), metadata.ino())),
                "owned per-call descriptor leaked"
            );
        }
    }
}

fn gone(pid: u32) {
    assert!(
        !std::path::Path::new(&format!("/proc/{pid}")).exists(),
        "worker was not reaped"
    );
}

#[test]
fn pinned_image_seals_and_public_owner_input() {
    let (settings, server, _, wire) = owners();
    let input = owner_input(&wire, &settings, &server).unwrap();
    assert!(!input
        .windows(32)
        .any(|bytes| bytes == [71; 32] || bytes == [72; 32]));
    let image = executable().unwrap();
    assert_eq!(image.metadata().unwrap().len(), READY_IMAGE_BYTES as u64);
    assert!(image.write_at(b"x", 0).is_err());
    let public = sealed(&input, false).unwrap();
    assert!(public.write_at(b"x", 0).is_err());
    assert!(fcntl_get_seals(&public).unwrap().contains(
        SealFlags::WRITE | SealFlags::SHRINK | SealFlags::GROW | SealFlags::SEAL | SealFlags::EXEC
    ));
    drop(public);
    let result = run_owned_worker(image, &input, &mut |_| Ok(())).unwrap();
    gone(LAST_CHILD.get());
    no_owned_descriptors();
    assert_eq!(word(&result, 0).unwrap(), 0);
    publish(
        &wire,
        serde_json::from_slice(&wire).unwrap(),
        &settings,
        &server,
        &result,
    )
    .unwrap();
}

#[test]
fn every_metadata_byte_and_canary_is_bound_before_publication() {
    let (settings, server, _, wire) = owners();
    let input = owner_input(&wire, &settings, &server).unwrap();
    let result = run_owned_worker(executable().unwrap(), &input, &mut |_| Ok(())).unwrap();
    for index in 0..CAPTURE_BYTES {
        let mut damaged = result.clone();
        damaged[index] ^= 1;
        assert!(
            publish(
                &wire,
                serde_json::from_slice(&wire).unwrap(),
                &settings,
                &server,
                &damaged
            )
            .is_err(),
            "accepted changed byte {index}"
        );
    }
    for length in [0, 1, 7, 8, 383, 384, 519, 521] {
        let mut damaged = result.clone();
        damaged.resize(length, 0);
        assert!(
            publish(
                &wire,
                serde_json::from_slice(&wire).unwrap(),
                &settings,
                &server,
                &damaged
            )
            .is_err(),
            "accepted length {length}"
        );
    }
}

#[test]
fn actual_short_long_exit_and_corrupt_worker_outputs_refuse() {
    // This complete fixed HIA-emitted fixture is confined to the test target.
    // Exercise actual process effects without a host multicall binary.
    let image = sealed(IO_IMAGE, true).unwrap();
    let control = |mode: u8, length: u32| {
        let mut input = [0; 8];
        input[0] = mode;
        input[4..].copy_from_slice(&length.to_le_bytes());
        input
    };
    for length in [0, 1, 519, 521, 4096] {
        let error = run_owned_worker(&image, &control(0, length), &mut |_| Ok(())).unwrap_err();
        assert_eq!(error.to_string(), "AUTH_NATIVE_OUTPUT_LENGTH");
        gone(LAST_CHILD.get());
        no_owned_descriptors();
    }
    let error = run_owned_worker(&image, &control(2, 0), &mut |_| Ok(())).unwrap_err();
    assert_eq!(error.to_string(), "AUTH_NATIVE_PROCESS_EXIT");
    gone(LAST_CHILD.get());
    no_owned_descriptors();
    // Write complete stdout before injecting stderr, so both polling orders
    // reach the same original stderr refusal.
    let error =
        run_owned_worker(&image, &control(1, CAPTURE_BYTES as u32), &mut |_| Ok(())).unwrap_err();
    assert_eq!(error.to_string(), "AUTH_NATIVE_STDERR");
    gone(LAST_CHILD.get());
    no_owned_descriptors();
    let (settings, server, _, wire) = owners();
    let corrupt =
        run_owned_worker(&image, &control(0, CAPTURE_BYTES as u32), &mut |_| Ok(())).unwrap();
    gone(LAST_CHILD.get());
    no_owned_descriptors();
    assert!(publish(
        &wire,
        serde_json::from_slice(&wire).unwrap(),
        &settings,
        &server,
        &corrupt
    )
    .is_err());
}

#[test]
fn real_native_refusal_never_falls_back_to_rust_success() {
    let (settings, server, _, wire) = owners();
    let mut envelope: AuthenticatedRequest = serde_json::from_slice(&wire).unwrap();
    envelope.signature = "00".repeat(64);
    let wire = serde_json::to_vec(&envelope).unwrap();
    let before = NATIVE_CALLS.load(Ordering::Relaxed);
    assert!(authenticate(&wire, &settings, &server, &mut |_| Ok(()))
        .unwrap_err()
        .to_string()
        .starts_with("AUTH_SIGNATURE:"));
    assert!(NATIVE_CALLS.load(Ordering::Relaxed) > before);
    let refused = [9u64.to_le_bytes().as_slice(), &[0xa5; 512]].concat();
    let valid: AuthenticatedRequest = serde_json::from_slice(
        &authenticated_request_bytes(&settings, &owners().2, 1, Request::Head).unwrap(),
    )
    .unwrap();
    // Even a completely valid original signature cannot override native code 9.
    let original = serde_json::to_vec(&valid).unwrap();
    verify_hex_strict(
        &valid.session.peer,
        &request_authority_digest(&valid.session, 1, &valid.request).unwrap(),
        &valid.signature,
    )
    .unwrap();
    assert!(publish(&original, valid, &settings, &server, &refused).is_err());
}

#[test]
fn owner_stop_and_absolute_deadline_reap_the_actual_native_child() {
    let image = sealed(HANG_IMAGE, true).unwrap();
    for code in [
        ErrorCode::LegacyRequestCancelled,
        ErrorCode::LegacyRequestDeadline,
    ] {
        LAST_CHILD.set(0);
        let mut count = 0;
        let error = run_owned_worker(&image, b"", &mut |_| {
            count += 1;
            if LAST_CHILD.get() != 0 {
                Err(Error::new(code))
            } else {
                Ok(())
            }
        })
        .unwrap_err();
        assert!(error.is(code));
        assert!(count >= 2);
        gone(LAST_CHILD.get());
        no_owned_descriptors();
    }
    LAST_CHILD.set(0);
    let deadline = Instant::now() + Duration::from_millis(25);
    let error = run_owned_worker(&image, b"", &mut |_| {
        if Instant::now() >= deadline {
            Err(Error::new(ErrorCode::LegacyRequestDeadline))
        } else {
            Ok(())
        }
    })
    .unwrap_err();
    assert!(error.is(ErrorCode::LegacyRequestDeadline));
    gone(LAST_CHILD.get());
    no_owned_descriptors();
    assert!(deadline.elapsed() < Duration::from_secs(3));
}

#[test]
fn unchanged_worker_ceiling_reaps_a_real_hia_infinite_loop() {
    let image = sealed(HANG_IMAGE, true).unwrap();
    let started = Instant::now();
    let error = run_owned_worker(&image, b"", &mut |_| Ok(())).unwrap_err();
    assert_eq!(error.to_string(), "AUTH_NATIVE_WORKER_DEADLINE");
    assert!(
        started.elapsed() >= WORKER_LIMIT
            && started.elapsed() < WORKER_LIMIT + Duration::from_secs(3)
    );
    gone(LAST_CHILD.get());
    no_owned_descriptors();
}

#[test]
fn native_value_refusals_preserve_original_zero_digest_display() {
    let (_, _, _, wire) = owners();
    let envelope: AuthenticatedRequest = serde_json::from_slice(&wire).unwrap();
    let original = IoDigest32V0::new([0; 32]).unwrap_err();
    assert_eq!(
        refused(10, &envelope).to_string(),
        format!("AUTH_SESSION:{original}")
    );
    assert_eq!(
        refused(11, &envelope).to_string(),
        format!("AUTH_FRAME:{original}")
    );
}
