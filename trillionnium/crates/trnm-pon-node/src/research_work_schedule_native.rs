//! Explicitly selected, checked research arithmetic observation.
//! The image is compile-time embedded and fully sealed before process exec.
//! Never selects an executable from a request, an environment path or PATH.
//! The private context and original Rust refusal remain authoritative.

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
compile_error!("hia-research-schedule-precheck-native requires Linux x86-64");

use crate::{ensure, Error, Result};
use rustix::fs::{
    fchmod, fcntl_add_seals, fcntl_get_seals, memfd_create, MemfdFlags, Mode, SealFlags,
};
use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::{Read, Seek, SeekFrom, Write};
use std::os::fd::AsRawFd;
use std::os::unix::process::CommandExt;
use std::process::{Child, Command, Stdio};
use std::sync::OnceLock;
use std::thread;
use std::time::{Duration, Instant};

mod binding {
    include!("research_work_schedule_native/binding.rs");
}
use binding::*;

pub(super) const INPUT_BYTES: usize = 336;
const OUTPUT_BYTES: usize = 376;
const IMAGE: &[u8] = include_bytes!("research_work_schedule_native/image.elf");
const SOURCES: &[(&[u8], usize, &str)] = &[
    (
        include_bytes!("../../../../hia/src/consensus/work_schedule_history_precheck.hepta"),
        HIA_SOURCE_BYTES,
        HIA_SOURCE_SHA256,
    ),
    (
        include_bytes!(
            "../../../../hia/platform/research_work_schedule_history_precheck/transport.S"
        ),
        TRANSPORT_SOURCE_BYTES,
        TRANSPORT_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/platform/research_work_schedule_history_precheck/build.py"),
        BUILD_SOURCE_BYTES,
        BUILD_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/components.json"),
        COMPONENTS_SOURCE_BYTES,
        COMPONENTS_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/toolchain.lock.json"),
        TOOLCHAIN_SOURCE_BYTES,
        TOOLCHAIN_SOURCE_SHA256,
    ),
    (
        include_bytes!("research_work_schedule_native.rs"),
        OWNER_SOURCE_BYTES,
        OWNER_SOURCE_SHA256,
    ),
    (
        include_bytes!("native_process_owner_fence.rs"),
        FENCE_SOURCE_BYTES,
        FENCE_SOURCE_SHA256,
    ),
    (
        include_bytes!("research_work_schedule.rs"),
        CALLER_SOURCE_BYTES,
        CALLER_SOURCE_SHA256,
    ),
];
const WORKER_LIMIT: Duration = Duration::from_secs(2);
const OUTPUT_FILL: u8 = 0xa5;
const SCRATCH: [u8; 8] = [0x19, 0x7e, 0, 0xff, 0x31, 0x55, 0xa6, 0xcc];

static EXECUTABLE: OnceLock<std::result::Result<File, String>> = OnceLock::new();

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Observation {
    Accepted(u64, u64),
    Refused(u32),
}

#[cfg(test)]
thread_local! {
    static NATIVE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
    static LAST: std::cell::Cell<Option<Observation>> = const { std::cell::Cell::new(None) };
}
#[cfg(test)]
pub(super) fn test_observation() -> (usize, Option<Observation>) {
    (NATIVE_CALLS.get(), LAST.get())
}

pub(super) fn exact(bytes: &[u8], size: usize, expected: &str) -> bool {
    bytes.len() == size && hex::encode(Sha256::digest(bytes)) == expected
}

pub(super) fn sealed(bytes: &[u8], executable: bool) -> Result<File> {
    let kind = if executable {
        MemfdFlags::EXEC
    } else {
        MemfdFlags::NOEXEC_SEAL
    };
    let mut file = File::from(
        memfd_create(
            if executable {
                "trnm-schedule-precheck-image"
            } else {
                "trnm-schedule-precheck-input"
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
        "SCHEDULE_HIA_PRECHECK_SEALS",
    )?;
    file.seek(SeekFrom::Start(0))?;
    Ok(file)
}

fn executable() -> Result<&'static File> {
    match EXECUTABLE.get_or_init(|| {
        if !exact(IMAGE, IMAGE_BYTES, IMAGE_SHA256)
            || !SOURCES
                .iter()
                .all(|(bytes, len, sha)| exact(bytes, *len, sha))
        {
            return Err("SCHEDULE_HIA_PRECHECK_IMAGE_IDENTITY".into());
        }
        sealed(IMAGE, true).map_err(|error| format!("SCHEDULE_HIA_PRECHECK_IMAGE:{error}"))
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
            let _ = child.kill();
            if let Err(error) = child.wait() {
                self.0 = Some(child);
                return Err(Error::from(format!(
                    "SCHEDULE_HIA_PRECHECK_CLEANUP:{error}"
                )));
            }
        }
        Ok(())
    }
}
impl Drop for Running {
    fn drop(&mut self) {
        let _ = self.terminate();
    }
}

pub(super) fn capture_bytes(image: &File, frame: &[u8], expected_bytes: usize) -> Result<Vec<u8>> {
    // Fixed and bounded dynamic research projections share the same sealed
    // child process and exact-length output/readback boundary.
    ensure(
        expected_bytes <= 329000 && frame.len() <= 327840,
        "SCHEDULE_HIA_PRECHECK_OUTPUT_LENGTH",
    )?;
    let input = sealed(frame, false)?;
    let mut output = capture("trnm-schedule-precheck-output")?;
    let error = capture("trnm-schedule-precheck-error")?;
    let mut command = Command::new(format!("/proc/self/fd/{}", image.as_raw_fd()));
    command
        .arg0("trnm-schedule-history-precheck")
        .env_clear()
        .current_dir("/")
        .stdin(Stdio::from(input))
        .stdout(Stdio::from(output.try_clone()?))
        .stderr(Stdio::from(error.try_clone()?));
    let fence = crate::native_process_owner_fence::acquire()?;
    let mut running = Running(Some(command.spawn()?));
    #[cfg(test)]
    NATIVE_CALLS.set(NATIVE_CALLS.get() + 1);
    let started = Instant::now();
    if let Err(error) = crate::native_process_owner_fence::await_entry(
        &mut running.0,
        &error,
        started,
        WORKER_LIMIT,
        crate::native_process_owner_fence::EntryErrors {
            deadline: "SCHEDULE_HIA_PRECHECK_DEADLINE",
            stderr: "SCHEDULE_HIA_PRECHECK_STDERR",
            process_exit: "SCHEDULE_HIA_PRECHECK_PROCESS_EXIT",
        },
        &mut || Ok(()),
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
            ensure(
                started.elapsed() < WORKER_LIMIT,
                "SCHEDULE_HIA_PRECHECK_DEADLINE",
            )?;
            ensure(
                output.metadata()?.len() <= expected_bytes as u64,
                "SCHEDULE_HIA_PRECHECK_OUTPUT_LENGTH",
            )?;
            ensure(
                crate::native_process_owner_fence::marker(&error, "SCHEDULE_HIA_PRECHECK_STDERR")?,
                "SCHEDULE_HIA_PRECHECK_STDERR",
            )?;
            let child = running.0.as_mut().ok_or("SCHEDULE_HIA_PRECHECK_CHILD")?;
            if let Some(status) = child.try_wait()? {
                running.0.take();
                ensure(status.success(), "SCHEDULE_HIA_PRECHECK_PROCESS_EXIT")?;
                break;
            }
            thread::sleep(Duration::from_millis(1));
        }
        ensure(
            output.metadata()?.len() == expected_bytes as u64,
            "SCHEDULE_HIA_PRECHECK_OUTPUT_LENGTH",
        )?;
        ensure(
            crate::native_process_owner_fence::marker(&error, "SCHEDULE_HIA_PRECHECK_STDERR")?,
            "SCHEDULE_HIA_PRECHECK_STDERR",
        )?;
        let mut result = vec![0; expected_bytes];
        output.seek(SeekFrom::Start(0))?;
        output.read_exact(&mut result)?;
        Ok(result)
    })();
    running.terminate()?;
    result
}

fn capture_observation(image: &File, frame: &[u8; INPUT_BYTES]) -> Result<[u8; OUTPUT_BYTES]> {
    capture_bytes(image, frame, OUTPUT_BYTES)?
        .try_into()
        .map_err(|_| Error::from("SCHEDULE_HIA_PRECHECK_OUTPUT_LENGTH"))
}

fn word(raw: &[u8]) -> Result<u64> {
    Ok(u64::from_le_bytes(
        raw.try_into()
            .map_err(|_| "SCHEDULE_HIA_PRECHECK_OUTPUT_LENGTH")?,
    ))
}

fn decode(frame: &[u8; INPUT_BYTES], raw: &[u8; OUTPUT_BYTES]) -> Result<Observation> {
    ensure(
        raw[32..40] == SCRATCH && raw[40..] == frame[..],
        "SCHEDULE_HIA_PRECHECK_IMMUTABLE_SPANS",
    )?;
    let status = word(&raw[..8])?;
    if status == 0 {
        ensure(
            raw[24..32].iter().all(|byte| *byte == OUTPUT_FILL),
            "SCHEDULE_HIA_PRECHECK_OUTPUT_CANARY",
        )?;
        Ok(Observation::Accepted(
            word(&raw[8..16])?,
            word(&raw[16..24])?,
        ))
    } else {
        ensure(
            raw[8..32].iter().all(|byte| *byte == OUTPUT_FILL),
            "SCHEDULE_HIA_PRECHECK_REFUSAL_OUTPUT",
        )?;
        ensure((32..=37).contains(&status), "SCHEDULE_HIA_PRECHECK_STATUS")?;
        Ok(Observation::Refused(status as u32))
    }
}

pub(super) fn run(frame: &[u8; INPUT_BYTES]) -> Result<Observation> {
    #[cfg(test)]
    LAST.set(None);
    let observation = decode(frame, &capture_observation(executable()?, frame)?)?;
    #[cfg(test)]
    LAST.set(Some(observation));
    Ok(observation)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn malformed_transport_observations_are_not_acceptance() {
        let frame = [7; INPUT_BYTES];
        let mut raw = [0; OUTPUT_BYTES];
        raw[8..32].fill(OUTPUT_FILL);
        raw[32..40].copy_from_slice(&SCRATCH);
        raw[40..].copy_from_slice(&frame);
        raw[..8].copy_from_slice(&32_u64.to_le_bytes());
        assert_eq!(decode(&frame, &raw).unwrap(), Observation::Refused(32));
        raw[8] ^= 1;
        assert_eq!(
            decode(&frame, &raw).unwrap_err().to_string(),
            "SCHEDULE_HIA_PRECHECK_REFUSAL_OUTPUT"
        );
        raw[8] ^= 1;
        raw[..8].copy_from_slice(&1_u64.to_le_bytes());
        assert_eq!(
            decode(&frame, &raw).unwrap_err().to_string(),
            "SCHEDULE_HIA_PRECHECK_STATUS"
        );
        raw[..8].fill(0);
        raw[33] ^= 1;
        assert_eq!(
            decode(&frame, &raw).unwrap_err().to_string(),
            "SCHEDULE_HIA_PRECHECK_IMMUTABLE_SPANS"
        );
        raw[33] ^= 1;
        raw[25] ^= 1;
        assert_eq!(
            decode(&frame, &raw).unwrap_err().to_string(),
            "SCHEDULE_HIA_PRECHECK_OUTPUT_CANARY"
        );
        raw[25] ^= 1;
        raw[40] ^= 1;
        assert_eq!(
            decode(&frame, &raw).unwrap_err().to_string(),
            "SCHEDULE_HIA_PRECHECK_IMMUTABLE_SPANS"
        );
    }
}
