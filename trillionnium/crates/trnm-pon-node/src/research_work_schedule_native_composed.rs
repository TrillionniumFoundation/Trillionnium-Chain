//! Source-bound selected research target-route, accepted-window and anchor/receipt observation.
//! All actual Selfhost executables share the original sealed process boundary.
use super::history_precheck_native::{capture_bytes, exact, sealed};
use crate::{ensure, Error, Result};
use std::fs::File;
use std::sync::OnceLock;

mod binding {
    include!("research_work_schedule_native_composed/binding.rs");
}
use binding::*;

pub(super) const ROUTE_BYTES: usize = 192;
pub(super) const WINDOW_BYTES: usize = 112;
pub(super) const ANCHOR_BYTES: usize = 400;
const ANCHOR_INPUT_BYTES: usize = 496;
const ROUTE_INPUT_MAX: usize = 327_840;
const WINDOW_INPUT_BYTES: usize = 120;
const SUFFIX: usize = 16;
const SCRATCH: [u8; 8] = [0x19, 0x7e, 0, 0xff, 0x31, 0x55, 0xa6, 0xcc];
const ROUTE_IMAGE: &[u8] = include_bytes!("research_work_schedule_native_composed/route.elf");
const WINDOW_IMAGE: &[u8] = include_bytes!("research_work_schedule_native_composed/window.elf");
const ANCHOR_IMAGE: &[u8] = include_bytes!("research_work_schedule_native_composed/anchor.elf");
const SOURCES: &[(&[u8], usize, &str)] = &[
    (
        include_bytes!("../../../../hia/src/consensus/work_schedule_target_route.hepta"),
        ROUTE_SOURCE_BYTES,
        ROUTE_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/src/consensus/work_schedule_window_append.hepta"),
        WINDOW_SOURCE_BYTES,
        WINDOW_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/src/consensus/work_schedule_anchor_append.hepta"),
        ANCHOR_SOURCE_BYTES,
        ANCHOR_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/platform/research_work_schedule_composed/transport.S"),
        TRANSPORT_SOURCE_BYTES,
        TRANSPORT_SOURCE_SHA256,
    ),
    (
        include_bytes!("../../../../hia/platform/research_work_schedule_composed/build.py"),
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
        include_bytes!("research_work_schedule_native_composed.rs"),
        OWNER_SOURCE_BYTES,
        OWNER_SOURCE_SHA256,
    ),
    (
        include_bytes!("research_work_schedule_native.rs"),
        SHARED_SOURCE_BYTES,
        SHARED_SOURCE_SHA256,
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
    (
        include_bytes!("../../../../hia/platform/research_work_schedule_history_precheck/build.py"),
        PRECHECK_BUILD_SOURCE_BYTES,
        PRECHECK_BUILD_SOURCE_SHA256,
    ),
];

static ROUTE_EXEC: OnceLock<std::result::Result<File, String>> = OnceLock::new();
static WINDOW_EXEC: OnceLock<std::result::Result<File, String>> = OnceLock::new();
static ANCHOR_EXEC: OnceLock<std::result::Result<File, String>> = OnceLock::new();

#[cfg(test)]
thread_local! {
    static ROUTE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
    static WINDOW_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}
#[cfg(test)]
pub(super) fn test_calls() -> (usize, usize) {
    (ROUTE_CALLS.get(), WINDOW_CALLS.get())
}

fn executable(
    slot: &'static OnceLock<std::result::Result<File, String>>,
    bytes: &[u8],
    length: usize,
    sha256: &str,
) -> Result<&'static File> {
    match slot.get_or_init(|| {
        if !exact(bytes, length, sha256) || !SOURCES.iter().all(|(raw, n, sha)| exact(raw, *n, sha))
        {
            return Err("SCHEDULE_HIA_COMPOSED_IMAGE_IDENTITY".into());
        }
        sealed(bytes, true).map_err(|error| format!("SCHEDULE_HIA_COMPOSED_IMAGE:{error}"))
    }) {
        Ok(file) => Ok(file),
        Err(error) => Err(Error::from(error.clone())),
    }
}

fn decode<const N: usize>(frame: &[u8], raw: &[u8]) -> Result<[u8; N]> {
    let suffix_start = 8 + N;
    let scratch_start = suffix_start + SUFFIX;
    let input_start = scratch_start + SCRATCH.len();
    ensure(
        raw.len() == input_start + frame.len(),
        "SCHEDULE_HIA_COMPOSED_OUTPUT_LENGTH",
    )?;
    ensure(
        raw[suffix_start..scratch_start].iter().all(|v| *v == 0xa5),
        "SCHEDULE_HIA_COMPOSED_OUTPUT_CANARY",
    )?;
    ensure(
        raw[scratch_start..input_start] == SCRATCH && raw[input_start..] == frame[..],
        "SCHEDULE_HIA_COMPOSED_IMMUTABLE_SPANS",
    )?;
    let status = u64::from_le_bytes(
        raw[..8]
            .try_into()
            .map_err(|_| "SCHEDULE_HIA_COMPOSED_OUTPUT_LENGTH")?,
    );
    ensure(status == 0, "SCHEDULE_HIA_COMPOSED_REFUSAL")?;
    raw[8..suffix_start]
        .try_into()
        .map_err(|_| Error::from("SCHEDULE_HIA_COMPOSED_OUTPUT_LENGTH"))
}

pub(super) fn route(frame: &[u8]) -> Result<[u8; ROUTE_BYTES]> {
    ensure(
        (160..=ROUTE_INPUT_MAX).contains(&frame.len()),
        "SCHEDULE_HIA_COMPOSED_INPUT_LENGTH",
    )?;
    let image = executable(
        &ROUTE_EXEC,
        ROUTE_IMAGE,
        ROUTE_IMAGE_BYTES,
        ROUTE_IMAGE_SHA256,
    )?;
    let raw = capture_bytes(
        image,
        frame,
        8 + ROUTE_BYTES + SUFFIX + SCRATCH.len() + frame.len(),
    )?;
    let result = decode(frame, &raw)?;
    #[cfg(test)]
    ROUTE_CALLS.set(ROUTE_CALLS.get() + 1);
    Ok(result)
}

pub(super) fn window(frame: &[u8; WINDOW_INPUT_BYTES]) -> Result<[u8; WINDOW_BYTES]> {
    let image = executable(
        &WINDOW_EXEC,
        WINDOW_IMAGE,
        WINDOW_IMAGE_BYTES,
        WINDOW_IMAGE_SHA256,
    )?;
    let raw = capture_bytes(
        image,
        frame,
        8 + WINDOW_BYTES + SUFFIX + SCRATCH.len() + frame.len(),
    )?;
    let result = decode(frame, &raw)?;
    #[cfg(test)]
    WINDOW_CALLS.set(WINDOW_CALLS.get() + 1);
    Ok(result)
}

pub(super) fn anchor_append(frame: &[u8; ANCHOR_INPUT_BYTES]) -> Result<[u8; ANCHOR_BYTES]> {
    let image = executable(
        &ANCHOR_EXEC,
        ANCHOR_IMAGE,
        ANCHOR_IMAGE_BYTES,
        ANCHOR_IMAGE_SHA256,
    )?;
    let raw = capture_bytes(
        image,
        frame,
        8 + ANCHOR_BYTES + SUFFIX + SCRATCH.len() + frame.len(),
    )?;
    decode(frame, &raw)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn composed_transport_never_accepts_nonzero_status_or_mutated_spans() {
        let frame = [3; WINDOW_INPUT_BYTES];
        let mut raw = vec![0; 8 + WINDOW_BYTES + SUFFIX + SCRATCH.len() + frame.len()];
        let a = 8 + WINDOW_BYTES;
        let b = a + SUFFIX;
        let c = b + SCRATCH.len();
        raw[a..b].fill(0xa5);
        raw[b..c].copy_from_slice(&SCRATCH);
        raw[c..].copy_from_slice(&frame);
        assert_eq!(
            decode::<WINDOW_BYTES>(&frame, &raw).unwrap(),
            [0; WINDOW_BYTES]
        );
        raw[0] = 1;
        assert!(decode::<WINDOW_BYTES>(&frame, &raw).is_err());
        raw[0] = 0;
        raw[a] ^= 1;
        assert!(decode::<WINDOW_BYTES>(&frame, &raw).is_err());
        raw[a] ^= 1;
        raw[b] ^= 1;
        assert!(decode::<WINDOW_BYTES>(&frame, &raw).is_err());
        raw[b] ^= 1;
        raw[c] ^= 1;
        assert!(decode::<WINDOW_BYTES>(&frame, &raw).is_err());
        assert!(decode::<WINDOW_BYTES>(&frame, &raw[..raw.len() - 1]).is_err());
    }
}
