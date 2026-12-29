//! One process-lifetime native owner for the ordinary descendant setup.
use anyhow::Result;

#[path = "../../../../hia/platform/worker_subreaper_consumer_v1/binding.rs"]
mod callable;

/// Called only by the checked native install point with its actual own PID.
/// A successful descriptor is transferred once to the unchanged native
/// wait/checked-close continuation; an error transfers no descriptor.
#[cfg(all(feature = "worker-pidfd-candidate", worker_pidfd_hia))]
pub(super) unsafe extern "C" fn ordinary_pidfd_open(pid: u32) -> i64 {
    use std::os::fd::IntoRawFd;
    let pid = rustix::process::Pid::from_raw(
        i32::try_from(pid).expect("native own pid fits Linux pid_t"),
    )
    .expect("native own pid is nonzero");
    match super::native_pidfd::open_owned(pid) {
        Ok(descriptor) => i64::from(descriptor.into_raw_fd()),
        Err(error) => -i64::from(error.raw_os_error()),
    }
}

pub(super) fn install() -> Result<()> {
    callable::install()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ordinary_subreaper_keeps_one_image_and_releases_each_result() {
        let output = super::super::run_command_with_timeout(
            "/usr/bin/true",
            &[],
            &[],
            std::time::Duration::from_secs(5),
        )
        .unwrap();
        assert!(output.status.success());
        assert!(output.stdout.is_empty() && output.stderr.is_empty());
        let first = callable::probe_take().expect("first ordinary native result");
        let output = super::super::run_command_with_timeout(
            "/usr/bin/true",
            &[],
            &[],
            std::time::Duration::from_secs(5),
        )
        .unwrap();
        assert!(output.status.success());
        let second = callable::probe_take().expect("second ordinary native result");
        assert!(first.released && second.released);
        assert_eq!(first.image_base, second.image_base);
        assert_eq!(second.image_base, callable::probe_mapping().unwrap());
        for result in [first, second] {
            assert_eq!(&result.raw[..8], b"WSCO0001");
            assert_eq!(
                u32::from_le_bytes(result.raw[16..20].try_into().unwrap()),
                8
            );
            assert_eq!(
                u32::from_le_bytes(result.raw[24..28].try_into().unwrap()),
                1
            );
            assert_eq!(
                u64::from_le_bytes(result.raw[40..48].try_into().unwrap()),
                1
            );
            assert_ne!(result.handle, 0);
        }
        assert!(
            u64::from_le_bytes(second.raw[32..40].try_into().unwrap())
                > u64::from_le_bytes(first.raw[32..40].try_into().unwrap())
        );
    }

    #[test]
    fn ordinary_pidfd_callback_matches_selection_and_immutable_image() {
        install().unwrap();
        let probe = callable::probe_take().expect("actual native install observation");
        assert!(probe.released);
        #[cfg(all(feature = "worker-pidfd-candidate", worker_pidfd_hia))]
        let expected = ordinary_pidfd_open as *const () as usize;
        #[cfg(not(all(feature = "worker-pidfd-candidate", worker_pidfd_hia)))]
        let expected = 0_usize;
        assert_eq!(probe.pidfd_callback, expected);
        // SAFETY: the probe holds the process-lifetime verified RX prefix.
        let runtime = unsafe { std::slice::from_raw_parts(probe.image_base as *const u8, 36864) };
        assert_eq!(
            usize::from_le_bytes(runtime[2496..2504].try_into().unwrap()),
            expected
        );
        let mut normalized = runtime.to_vec();
        normalized[2496..2504].fill(0);
        let expected_image = include_bytes!(env!("TRNM_WORKER_SUBREAPER_IMAGE"));
        assert_eq!(normalized, expected_image[..36864]);
    }
}
