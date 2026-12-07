//! Fixed no-label dense worker. The local process ceiling is installed before
//! opening any workload file. Outputs are historical data, never owner tokens.
#[path = "support/hepta_cell_head_v1.rs"]
pub mod hepta_cell_head_v1;
#[path = "support/hepta_head_grading.rs"]
pub mod hepta_head_grading;

use hepta_head_grading::{evaluate_panel, PanelPrediction};
use serde::Serialize;
use std::{env, io::Write};
use trnm_pon_node::{
    process_cpu_ceiling::{install_absolute_process_cpu_ceiling, MAX_SECONDS},
    Result,
};

fn cpu_seconds(raw: &str) -> Result<u64> {
    let value = raw.parse::<u64>().map_err(|_| "HEAD_PROCESS_CPU_BUDGET")?;
    if !(1..=MAX_SECONDS).contains(&value) || value.to_string() != raw {
        return Err("HEAD_PROCESS_CPU_BUDGET".into());
    }
    Ok(value)
}

#[cfg(target_os = "linux")]
fn read(path: &str) -> Result<Vec<u8>> {
    use std::{
        fs::OpenOptions,
        io::Read,
        os::unix::fs::{MetadataExt, OpenOptionsExt},
    };
    let mut file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let before = file.metadata()?;
    if !before.is_file()
        || before.nlink() != 1
        || before.len() == 0
        || before.len() > hepta_cell_head_v1::MAX_BYTES as u64
    {
        return Err("HEAD_PROCESS_INPUT".into());
    }
    let mut raw = Vec::new();
    std::io::Read::by_ref(&mut file)
        .take(hepta_cell_head_v1::MAX_BYTES as u64 + 1)
        .read_to_end(&mut raw)?;
    let after = file.metadata()?;
    let identity = |m: &std::fs::Metadata| {
        (
            m.dev(),
            m.ino(),
            m.len(),
            m.mtime(),
            m.mtime_nsec(),
            m.ctime(),
            m.ctime_nsec(),
        )
    };
    if identity(&before) != identity(&after) || raw.len() as u64 != before.len() {
        return Err("HEAD_PROCESS_INPUT_CHANGED".into());
    }
    Ok(raw)
}

#[cfg(not(target_os = "linux"))]
fn read(_: &str) -> Result<Vec<u8>> {
    Err("HEAD_PROCESS_UNSUPPORTED".into())
}

#[cfg(target_os = "linux")]
fn process_cpu_ns() -> Result<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let value = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ProcessCPUTime))
        .map_err(|_| "HEAD_PROCESS_CPU_CLOCK")?;
    let seconds = u64::try_from(value.tv_sec).map_err(|_| "HEAD_PROCESS_CPU_CLOCK")?;
    let nanos = u64::try_from(value.tv_nsec).map_err(|_| "HEAD_PROCESS_CPU_CLOCK")?;
    if nanos >= 1_000_000_000 {
        return Err("HEAD_PROCESS_CPU_CLOCK".into());
    }
    seconds
        .checked_mul(1_000_000_000)
        .and_then(|x| x.checked_add(nanos))
        .ok_or_else(|| "HEAD_PROCESS_CPU_CLOCK".into())
}

#[cfg(not(target_os = "linux"))]
fn process_cpu_ns() -> Result<u64> {
    Err("HEAD_PROCESS_UNSUPPORTED".into())
}

fn pin(raw: &str) -> Result<[u8; 32]> {
    trnm_pon_node::digest(raw)
}

#[derive(Serialize)]
struct ProcessOutput {
    profile: &'static str,
    process_id: u32,
    kernel_process_cpu_seconds: u64,
    process_cpu_before_input_ns: u64,
    prediction: PanelPrediction,
}

fn main() -> Result<()> {
    let a: Vec<_> = env::args().skip(1).collect();
    if a.len() != 6 {
        return Err(
            "usage: hepta_head_process CPU_SECONDS WORKER_REQUEST SHA256 PAIR PARENT CANDIDATE"
                .into(),
        );
    }
    let installed = install_absolute_process_cpu_ceiling(cpu_seconds(&a[0])?)
        .map_err(|error| trnm_pon_node::Error::from(error.to_string()))?;
    let process_cpu_before_input_ns = process_cpu_ns()?;
    // No workload path is opened and no prediction is computed before the
    // original kernel primitive succeeds. Inherited pre-exec CPU is not renewed.
    let prediction = evaluate_panel(
        &read(&a[1])?,
        pin(&a[2])?,
        &read(&a[3])?,
        &read(&a[4])?,
        &read(&a[5])?,
    )?;
    let output = ProcessOutput {
        profile: "trnm-hepta-head-process-output-v1",
        process_id: std::process::id(),
        kernel_process_cpu_seconds: installed.seconds(),
        process_cpu_before_input_ns,
        prediction,
    };
    let raw = serde_json::to_vec(&output)?;
    if raw.len() > hepta_cell_head_v1::MAX_BYTES {
        return Err("HEAD_PROCESS_OUTPUT_BOUND".into());
    }
    let mut stdout = std::io::stdout().lock();
    stdout.write_all(&raw)?;
    stdout.write_all(b"\n")?;
    Ok(())
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use std::{fs, os::unix::fs::symlink};

    #[test]
    fn cpu_argument_cannot_alias_or_disable_the_explicit_envelope() {
        for raw in [
            "0",
            "31",
            "01",
            "+1",
            "-1",
            "1.0",
            "true",
            " 1",
            "18446744073709551615",
        ] {
            assert!(cpu_seconds(raw).is_err(), "{raw}");
        }
        assert_eq!(cpu_seconds("1").unwrap(), 1);
        assert_eq!(cpu_seconds("30").unwrap(), 30);
    }

    #[test]
    fn workload_paths_refuse_links_special_files_and_oversized_bytes() {
        let root = tempfile::tempdir().unwrap();
        let input = root.path().join("input");
        fs::write(&input, b"frozen").unwrap();
        assert_eq!(read(input.to_str().unwrap()).unwrap(), b"frozen");
        let alias = root.path().join("alias");
        symlink(&input, &alias).unwrap();
        assert!(read(alias.to_str().unwrap()).is_err());
        let hard = root.path().join("hard");
        fs::hard_link(&input, &hard).unwrap();
        assert!(read(input.to_str().unwrap()).is_err());
        fs::remove_file(hard).unwrap();
        assert!(read(root.path().to_str().unwrap()).is_err());
        assert!(read("/dev/null").is_err());
        fs::write(&input, vec![0; hepta_cell_head_v1::MAX_BYTES + 1]).unwrap();
        assert!(read(input.to_str().unwrap()).is_err());
        fs::write(&input, b"").unwrap();
        assert!(read(input.to_str().unwrap()).is_err());
    }
}
