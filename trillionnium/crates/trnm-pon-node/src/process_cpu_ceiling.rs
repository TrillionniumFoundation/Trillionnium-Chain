//! Kernel CPU envelope for an explicitly disposable local process.
//!
//! This mutates the calling process. It is not a task-tree quota, billing meter,
//! durable once owner, current data permission or consensus/settlement evidence.
//! The second unit is the kernel RLIMIT_CPU unit, not a nanosecond contract cap.
use std::fmt;

/// The original packet observer's maximum; each caller may select a lower value.
pub const MAX_SECONDS: u64 = 30;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CpuCeilingError {
    Budget,
    Unavailable,
    Unsupported,
}
impl fmt::Display for CpuCeilingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Budget => "PROCESS_CPU_CEILING_BUDGET",
            Self::Unavailable => "PROCESS_CPU_CEILING_UNAVAILABLE",
            Self::Unsupported => "PROCESS_CPU_CEILING_UNSUPPORTED",
        })
    }
}
impl std::error::Error for CpuCeilingError {}

/// Readback of a successfully installed limit in this invocation. This is not
/// serializable/deserializable permission and cannot be constructed by a caller.
#[derive(Debug)]
pub struct InstalledProcessCpuCeiling {
    seconds: u64,
}
impl InstalledProcessCpuCeiling {
    pub fn seconds(&self) -> u64 {
        self.seconds
    }
}

/// Install the original packet observer's absolute, nonrenewable CPU ceiling.
///
/// Call only in a disposable child, before reading/processing workload inputs.
/// All threads in this process share the kernel envelope. Forked children and
/// supervisor/preparation costs do not debit a single aggregate task allowance.
/// Re-entry and inherited stricter limits can only tighten the absolute value.
/// No custom signal handler, cooperative checkpoint or posthoc duration is used.
#[cfg(target_os = "linux")]
pub fn install_absolute_process_cpu_ceiling(
    seconds: u64,
) -> Result<InstalledProcessCpuCeiling, CpuCeilingError> {
    use rustix::{
        process::{getrlimit, setrlimit, Resource, Rlimit},
        time::{clock_gettime_dynamic, ClockId, DynamicClockId},
    };
    // The former private caller already enforced 1..=30. Keep that domain on
    // this reusable entry too, including refusal of an infinity-shaped integer.
    if !(1..=MAX_SECONDS).contains(&seconds) {
        return Err(CpuCeilingError::Budget);
    }
    let prior = getrlimit(Resource::Cpu);
    let ceiling = seconds
        .min(prior.current.unwrap_or(seconds))
        .min(prior.maximum.unwrap_or(seconds));
    if ceiling == 0 {
        return Err(CpuCeilingError::Budget);
    }
    setrlimit(
        Resource::Core,
        Rlimit {
            current: Some(0),
            maximum: Some(0),
        },
    )
    .map_err(|_| CpuCeilingError::Unavailable)?;
    let limit = Rlimit {
        current: Some(ceiling),
        maximum: Some(ceiling),
    };
    setrlimit(Resource::Cpu, limit).map_err(|_| CpuCeilingError::Unavailable)?;
    if getrlimit(Resource::Cpu) != limit {
        return Err(CpuCeilingError::Unavailable);
    }
    let used = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ProcessCPUTime))
        .map_err(|_| CpuCeilingError::Unavailable)?;
    if u64::try_from(used.tv_sec).map_or(true, |used| used >= ceiling) {
        return Err(CpuCeilingError::Budget);
    }
    Ok(InstalledProcessCpuCeiling { seconds: ceiling })
}

#[cfg(not(target_os = "linux"))]
pub fn install_absolute_process_cpu_ceiling(
    _: u64,
) -> Result<InstalledProcessCpuCeiling, CpuCeilingError> {
    Err(CpuCeilingError::Unsupported)
}
