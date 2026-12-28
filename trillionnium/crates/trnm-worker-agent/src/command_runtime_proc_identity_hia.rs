//! Selected proc parser; preserve the ordinary Worker's concrete error types.
use anyhow::{Error, Result};

#[path = "../../../../hia/platform/worker_proc_identity_callable_v1/binding.rs"]
mod callable;

pub(super) use callable::Identity;

#[cfg(test)]
static CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

/// Re-box each known standard error through its concrete type. Wrapping the
/// original trait object directly would hide ParseIntError from the retained
/// complete-scan retry classifier.
fn into_anyhow(error: Box<dyn std::error::Error + Send + Sync>) -> Error {
    let error = match error.downcast::<std::str::Utf8Error>() {
        Ok(error) => return Error::new(*error),
        Err(error) => error,
    };
    let error = match error.downcast::<std::num::ParseIntError>() {
        Ok(error) => return Error::new(*error),
        Err(error) => error,
    };
    let error = match error.downcast::<callable::InvalidNativeIdentity>() {
        Ok(error) => return Error::new(*error),
        Err(error) => error,
    };
    // Preserve the original static diagnostic context as well as its text.
    match error.to_string().as_str() {
        "worker proc stat shape" => anyhow::anyhow!("worker proc stat shape"),
        "worker proc pid" => anyhow::anyhow!("worker proc pid"),
        "worker proc stat fields" => anyhow::anyhow!("worker proc stat fields"),
        "worker proc input limit" => anyhow::anyhow!("worker proc input limit"),
        _ => Error::from_boxed(error),
    }
}

/// One native parse. Success only copies its four returned scalar fields.
pub(super) fn parse(bytes: &[u8]) -> Result<Identity> {
    #[cfg(test)]
    CALLS.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    callable::parse_identity(bytes).map_err(into_anyhow)
}

#[cfg(test)]
pub(super) fn call_count() -> usize {
    CALLS.load(std::sync::atomic::Ordering::Relaxed)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn conversion_keeps_standard_errors_visible_through_anyhow_context() {
        let invalid = std::hint::black_box([0xff]);
        let utf8 = std::str::from_utf8(&invalid).unwrap_err();
        let error = into_anyhow(Box::new(utf8)).context("original proc observation");
        let actual = error.downcast_ref::<std::str::Utf8Error>().unwrap();
        assert_eq!(actual.valid_up_to(), utf8.valid_up_to());
        assert_eq!(actual.error_len(), utf8.error_len());

        for literal in ["", "bad", "18446744073709551616"] {
            let original = literal.parse::<u64>().unwrap_err();
            let error =
                into_anyhow(Box::new(original.clone())).context("original proc observation");
            assert_eq!(
                error
                    .downcast_ref::<std::num::ParseIntError>()
                    .unwrap()
                    .kind(),
                original.kind()
            );
            assert_eq!(error.chain().count(), 2);
        }
        let error = into_anyhow(Box::new(callable::InvalidNativeIdentity));
        assert!(error
            .downcast_ref::<callable::InvalidNativeIdentity>()
            .is_some());
    }
}
