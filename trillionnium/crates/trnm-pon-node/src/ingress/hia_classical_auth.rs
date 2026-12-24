//! Explicit development bridge from the real Node owner to the pinned HIA verifier.
//!
//! No request supplies a key, configuration, executable, clock, or verification
//! result to this boundary. The executable is compiled into this crate, sealed
//! before exec, and receives only this owner's public configuration and wire.
//! Socket ownership, the durable replay transaction, dispatch, and response
//! signing remain with the original Node. This is not production activation.

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
compile_error!("hia-classical-auth-native requires the qualified Linux x86-64 target");

use super::*;
use rustix::fs::{
    fchmod, fcntl_add_seals, fcntl_get_seals, memfd_create, MemfdFlags, Mode, SealFlags,
};
use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::{Seek, SeekFrom, Write};
use std::os::fd::AsRawFd;
use std::os::unix::process::CommandExt;
use std::process::{Child, Command, Stdio};
use std::sync::OnceLock;

const IMAGE: &[u8] = include_bytes!("native/authenticated_request.elf");
const IMAGE_BYTES: usize = 450_102;
const IMAGE_SHA256: &str = "e6fe02777eb822389bbba499c90fc8bef3fe2a6978e119ba1499b758a9457dd7";
const READY_IMAGE: &[u8] = include_bytes!("native/authenticated_request_ready_v1.elf");
const READY_IMAGE_BYTES: usize = 450181;
const READY_IMAGE_SHA256: &str = "9c46d663559506b15438ca406dcc148315c2c01253f91aaeb75d39641aea765d";
const CAPTURE_BYTES: usize = 520;
const METADATA_BYTES: usize = 384;
const WORKER_LIMIT: Duration = Duration::from_secs(30);
static EXECUTABLE: OnceLock<std::result::Result<File, String>> = OnceLock::new();

#[cfg(test)]
pub(super) static NATIVE_CALLS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
#[cfg(test)]
thread_local! {
    static LAST_CHILD: std::cell::Cell<u32> = const { std::cell::Cell::new(0) };
    static LAST_OBJECTS: std::cell::RefCell<Vec<(u64,u64)>> = const { std::cell::RefCell::new(Vec::new()) };
}

fn sealed(bytes: &[u8], executable: bool) -> Result<File> {
    let kind = if executable {
        MemfdFlags::EXEC
    } else {
        MemfdFlags::NOEXEC_SEAL
    };
    let mut file = File::from(
        memfd_create(
            if executable {
                "trnm-hia-auth-image"
            } else {
                "trnm-hia-auth-input"
            },
            MemfdFlags::CLOEXEC | MemfdFlags::ALLOW_SEALING | kind,
        )
        .map_err(std::io::Error::from)?,
    );
    file.write_all(bytes)?;
    fchmod(
        &file,
        if executable {
            Mode::RUSR | Mode::XUSR
        } else {
            Mode::RUSR
        },
    )
    .map_err(std::io::Error::from)?;
    let seals =
        SealFlags::WRITE | SealFlags::SHRINK | SealFlags::GROW | SealFlags::SEAL | SealFlags::EXEC;
    fcntl_add_seals(&file, seals).map_err(std::io::Error::from)?;
    ensure(
        fcntl_get_seals(&file)
            .map_err(std::io::Error::from)?
            .contains(seals),
        "AUTH_NATIVE_SEALS",
    )?;
    file.seek(SeekFrom::Start(0))?;
    Ok(file)
}

fn executable() -> Result<&'static File> {
    match EXECUTABLE.get_or_init(|| {
        if IMAGE.len() != IMAGE_BYTES || hex::encode(Sha256::digest(IMAGE)) != IMAGE_SHA256 {
            return Err("AUTH_NATIVE_IMAGE_IDENTITY".into());
        }
        if READY_IMAGE.len() != READY_IMAGE_BYTES
            || hex::encode(Sha256::digest(READY_IMAGE)) != READY_IMAGE_SHA256
        {
            return Err("AUTH_NATIVE_READY_IMAGE_IDENTITY".into());
        }
        sealed(READY_IMAGE, true).map_err(|error| format!("AUTH_NATIVE_IMAGE:{error}"))
    }) {
        Ok(file) => Ok(file),
        Err(error) => Err(Error::from(error.clone())),
    }
}

fn capture(name: &str) -> Result<File> {
    Ok(File::from(
        memfd_create(name, MemfdFlags::CLOEXEC | MemfdFlags::NOEXEC_SEAL)
            .map_err(std::io::Error::from)?,
    ))
}

struct Running(Option<Child>);

impl Running {
    fn terminate(&mut self) -> Result<()> {
        if let Some(mut child) = self.0.take() {
            // Even if it exited between the observation and kill, wait reaps it.
            // A failed reap is explicit and retains ownership for Drop's retry.
            let _ = child.kill();
            if let Err(error) = child.wait() {
                self.0 = Some(child);
                return Err(Error::from(format!("AUTH_NATIVE_CLEANUP:{error}")));
            }
        }
        Ok(())
    }
}

impl Drop for Running {
    fn drop(&mut self) {
        // A panic also retains a best-effort cleanup path. Ordinary returned
        // errors always use terminate explicitly and report cleanup failure.
        let _ = self.terminate();
    }
}

fn run_owned_worker(
    image: &File,
    input: &[u8],
    progress: &mut impl FnMut(u64) -> Result<()>,
) -> Result<Vec<u8>> {
    progress(0)?;
    let input = sealed(input, false)?;
    let mut output = capture("trnm-hia-auth-output")?;
    let error = capture("trnm-hia-auth-error")?;
    #[cfg(test)]
    {
        use std::os::unix::fs::MetadataExt;
        LAST_OBJECTS.set(
            [&input, &output, &error]
                .into_iter()
                .map(|file| {
                    let metadata = file.metadata().expect("owned anonymous descriptor");
                    (metadata.dev(), metadata.ino())
                })
                .collect(),
        );
    }
    let mut command = Command::new(format!("/proc/self/fd/{}", image.as_raw_fd()));
    // This proc link resolves this held, completely sealed descriptor in the
    // forked child before CLOEXEC closes it. No mutable pathname or PATH search
    // selects code, and no executable override is read from the environment.
    command
        .arg0("trnm-hia-classical-auth")
        .env_clear()
        .current_dir("/")
        .stdin(Stdio::from(input))
        .stdout(Stdio::from(output.try_clone()?))
        .stderr(Stdio::from(error.try_clone()?));
    let fence = crate::native_process_owner_fence::acquire_with_progress(&mut || progress(0))?;
    let mut running = Running(Some(command.spawn()?));
    #[cfg(test)]
    {
        NATIVE_CALLS.fetch_add(1, Ordering::Relaxed);
        LAST_CHILD.set(running.0.as_ref().expect("just spawned").id());
        eprintln!(
            "HIA_NATIVE_WORKER:{}:{}",
            LAST_CHILD.get(),
            image.metadata().expect("held image").len()
        );
    }
    let started = Instant::now();
    if let Err(error) = crate::native_process_owner_fence::await_entry(
        &mut running.0,
        &error,
        started,
        WORKER_LIMIT,
        crate::native_process_owner_fence::EntryErrors {
            deadline: "AUTH_NATIVE_WORKER_DEADLINE",
            stderr: "AUTH_NATIVE_STDERR",
            process_exit: "AUTH_NATIVE_PROCESS_EXIT",
        },
        &mut || progress(0),
    ) {
        if let Err(cleanup) = running.terminate() {
            crate::native_process_owner_fence::cleanup_uncertain();
            return Err(cleanup);
        }
        return Err(error);
    }
    drop(fence);
    let result = (|| -> Result<Vec<u8>> {
        loop {
            progress(0)?;
            ensure(
                started.elapsed() < WORKER_LIMIT,
                "AUTH_NATIVE_WORKER_DEADLINE",
            )?;
            ensure(
                output.metadata()?.len() <= CAPTURE_BYTES as u64,
                "AUTH_NATIVE_OUTPUT_LENGTH",
            )?;
            ensure(
                crate::native_process_owner_fence::marker(&error, "AUTH_NATIVE_STDERR")?,
                "AUTH_NATIVE_STDERR",
            )?;
            let child = running.0.as_mut().ok_or("AUTH_NATIVE_CHILD_OWNER")?;
            if let Some(status) = child.try_wait()? {
                // try_wait has reaped this child. Drop must not signal a reused PID.
                running.0.take();
                ensure(status.success(), "AUTH_NATIVE_PROCESS_EXIT")?;
                break;
            }
            thread::sleep(Duration::from_millis(1));
        }
        progress(0)?;
        ensure(
            output.metadata()?.len() == CAPTURE_BYTES as u64,
            "AUTH_NATIVE_OUTPUT_LENGTH",
        )?;
        ensure(
            crate::native_process_owner_fence::marker(&error, "AUTH_NATIVE_STDERR")?,
            "AUTH_NATIVE_STDERR",
        )?;
        let mut result = vec![0; CAPTURE_BYTES];
        output.seek(SeekFrom::Start(0))?;
        output.read_exact(&mut result)?;
        Ok(result)
    })();
    running.terminate()?;
    result
}

fn word(bytes: &[u8], at: usize) -> Result<u64> {
    Ok(u64::from_le_bytes(
        bytes
            .get(at..at + 8)
            .ok_or("AUTH_NATIVE_OUTPUT_LENGTH")?
            .try_into()
            .map_err(|_| "AUTH_NATIVE_OUTPUT_LENGTH")?,
    ))
}

fn hash_at(bytes: &[u8], at: usize) -> Result<Hash> {
    bytes
        .get(at..at + 32)
        .ok_or_else(|| Error::from("AUTH_NATIVE_OUTPUT_LENGTH"))?
        .try_into()
        .map_err(|_| Error::from("AUTH_NATIVE_OUTPUT_LENGTH"))
}

fn session_digest(bytes: &[u8], at: usize) -> Result<IoDigest32V0> {
    IoDigest32V0::new(hash_at(bytes, at)?)
        .map_err(|error| Error::from(format!("AUTH_SESSION:{error}")))
}

fn refused(code: u64, envelope: &AuthenticatedRequest) -> Error {
    match code {
        2 => Error::from("FRAME_LIMIT"),
        4 => Error::from("AUTH_NONCANONICAL"),
        5 => Error::from("AUTH_SCHEMA"),
        6 => Error::from("AUTH_PEER_NOT_ALLOWED"),
        7 => Error::from("AUTH_SESSION_CONTEXT"),
        8 => Error::from("AUTH_REPLAY_NONCE"),
        9 => {
            // Error formatting alone reuses the original bounded public codec.
            // A decodable signature stays a refusal; no Rust signature verifier
            // is called here and no native error can become successful admission.
            match trnm_crypto_primitives::decode_signature("signature_hex", &envelope.signature) {
                Err(error) => Error::from(format!("AUTH_SIGNATURE:{error}")),
                Ok(_) => Error::from("AUTH_SIGNATURE:strict Ed25519 signature verification failed"),
            }
        }
        10 => Error::from(format!(
            "AUTH_SESSION:{}",
            trnm_transport::PeerAdmissionErrorV0::ZeroDigest
        )),
        11 => Error::from(format!(
            "AUTH_FRAME:{}",
            trnm_transport::PeerAdmissionErrorV0::ZeroDigest
        )),
        _ => Error::from(format!("AUTH_NATIVE_REJECTED:{code}")),
    }
}

fn publish(
    wire: &[u8],
    envelope: AuthenticatedRequest,
    settings: &Settings,
    server: &AuthenticatedServer,
    result: &[u8],
) -> Result<VerifiedAuthenticatedRequest> {
    ensure(result.len() == CAPTURE_BYTES, "AUTH_NATIVE_OUTPUT_LENGTH")?;
    let code = word(result, 0)?;
    if code != 0 {
        ensure(
            result[8..].iter().all(|byte| *byte == 0xa5),
            "AUTH_NATIVE_REFUSAL_OUTPUT",
        )?;
        return Err(refused(code, &envelope));
    }
    ensure(
        result[8 + METADATA_BYTES..]
            .iter()
            .all(|byte| *byte == 0xa5),
        "AUTH_NATIVE_OUTPUT_CANARY",
    )?;
    let metadata = &result[8..8 + METADATA_BYTES];
    ensure(
        word(metadata, 0)? == wire.len() as u64 + 4 && word(metadata, 376)? == 0,
        "AUTH_NATIVE_METADATA",
    )?;
    let payload_at = usize::try_from(word(metadata, 8)?)
        .map_err(|_| "AUTH_NATIVE_METADATA")?
        .checked_sub(4)
        .ok_or("AUTH_NATIVE_METADATA")?;
    let payload_len = usize::try_from(word(metadata, 16)?).map_err(|_| "AUTH_NATIVE_METADATA")?;
    let payload_end = payload_at
        .checked_add(payload_len)
        .ok_or("AUTH_NATIVE_METADATA")?;
    let payload = wire
        .get(payload_at..payload_end)
        .ok_or("AUTH_NATIVE_METADATA")?;
    ensure(
        payload == serde_json::to_vec(&envelope.request)?,
        "AUTH_NATIVE_PAYLOAD_BINDING",
    )?;
    // These original domain hashes bind the returned metadata to the retained
    // typed object. They cannot turn a native refusal into success and do not
    // call Rust signature verification. Every metadata byte is checked before
    // creating the private request capability.
    let (operation, count) = match &envelope.request {
        Request::Head => (1, 0),
        Request::Submit { .. } => (2, 0),
        Request::History { .. } => (3, 0),
        Request::Confirm { .. } => (4, 0),
        Request::ConfirmMany { queries } => (5, queries.len() as u64),
    };
    ensure(
        word(metadata, 24)? == envelope.replay_nonce
            && word(metadata, 32)? == server.generation
            && word(metadata, 32)? == envelope.session.generation
            && word(metadata, 40)? == operation
            && word(metadata, 368)? == count
            && hash_at(metadata, 48)?
                == request_authority_digest(
                    &envelope.session,
                    envelope.replay_nonce,
                    &envelope.request,
                )?
            && hash_at(metadata, 80)? == authenticated_payload_digest(payload)
            && hash_at(metadata, 112)? == peer_identity(&envelope.session.peer)?
            && hash_at(metadata, 208)? == settings.genesis()
            && hash_at(metadata, 240)? == settings.parameters()
            && hash_at(metadata, 272)? == settings.network()
            && hex::encode(hash_at(metadata, 304)?) == envelope.session.peer
            && hex::encode(hash_at(metadata, 336)?) == server.identity.public_key()
            && hex::encode(hash_at(metadata, 336)?) == envelope.session.server
            && hex::encode(hash_at(metadata, 144)?) == envelope.session.session
            && hex::encode(hash_at(metadata, 176)?) == envelope.session.profile
            && hex::encode(hash_at(metadata, 208)?) == envelope.session.genesis
            && hex::encode(hash_at(metadata, 240)?) == envelope.session.parameters
            && hex::encode(hash_at(metadata, 272)?) == envelope.session.network,
        "AUTH_NATIVE_METADATA_BINDING",
    )?;
    let session = PeerSessionIdentityV0::new(
        session_digest(metadata, 208)?,
        session_digest(metadata, 240)?,
        session_digest(metadata, 112)?,
        session_digest(metadata, 144)?,
        session_digest(metadata, 176)?,
        word(metadata, 32)?,
    )
    .map_err(|error| Error::from(format!("AUTH_SESSION:{error}")))?;
    let frame = AuthenticatedPeerFrameV0::new(
        session,
        word(metadata, 24)?,
        IoDigest32V0::new(hash_at(metadata, 80)?)
            .map_err(|error| Error::from(format!("AUTH_FRAME:{error}")))?,
        payload_len,
    )
    .map_err(|error| Error::from(format!("AUTH_FRAME:{error}")))?;
    Ok(VerifiedAuthenticatedRequest {
        wire: wire.to_vec(),
        request: envelope.request,
        session: envelope.session,
        frame,
        payload: payload.to_vec(),
        request_digest: hash_at(metadata, 48)?,
    })
}

fn owner_input(wire: &[u8], settings: &Settings, server: &AuthenticatedServer) -> Result<Vec<u8>> {
    ensure((1..=MAX_FRAME).contains(&wire.len()), "FRAME_LIMIT")?;
    let mut input = Vec::with_capacity(156 + server.peers.len() * 32 + wire.len());
    input.extend_from_slice(b"TRNMAQ01");
    input.extend_from_slice(&server.generation.to_le_bytes());
    input.extend_from_slice(&settings.network());
    input.extend_from_slice(&settings.parameters());
    input.extend_from_slice(&settings.genesis());
    input.extend_from_slice(&digest(server.identity.public_key())?);
    input.extend_from_slice(&(server.peers.len() as u64).to_le_bytes());
    for peer in &server.peers {
        input.extend_from_slice(&digest(peer)?);
    }
    input.extend_from_slice(&(wire.len() as u32).to_be_bytes());
    input.extend_from_slice(wire);
    Ok(input)
}

pub(super) fn authenticate(
    wire: &[u8],
    settings: &Settings,
    server: &AuthenticatedServer,
    progress: &mut impl FnMut(u64) -> Result<()>,
) -> Result<VerifiedAuthenticatedRequest> {
    // Keep the original typed/canonical/schema/allowlist error order before
    // checking the current owner scope. HIA independently checks all of these,
    // then computes the full original domains and performs strict Ed25519.
    let envelope: AuthenticatedRequest = serde_json::from_slice(wire)?;
    ensure(serde_json::to_vec(&envelope)? == wire, "AUTH_NONCANONICAL")?;
    ensure(envelope.schema == AUTH_REQUEST_SCHEMA, "AUTH_SCHEMA")?;
    ensure(
        server.peers.contains(&envelope.session.peer),
        "AUTH_PEER_NOT_ALLOWED",
    )?;
    require_classical_network_settings(settings)?;
    let input = owner_input(wire, settings, server)?;
    let result = run_owned_worker(executable()?, &input, progress)?;
    let verified = publish(wire, envelope, settings, server, &result)?;
    progress(0)?;
    Ok(verified)
}

#[cfg(test)]
#[path = "hia_classical_auth_tests.rs"]
mod tests;
