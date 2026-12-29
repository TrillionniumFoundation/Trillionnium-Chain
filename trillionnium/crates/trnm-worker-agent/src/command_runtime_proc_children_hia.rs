//! Ordinary Worker child-list selection with concrete standard errors.
use anyhow::{Error, Result};

#[path = "../../../../hia/platform/worker_proc_children_consumer_v1/binding.rs"]
mod callable;

#[cfg(test)]
std::thread_local! {
    static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

// A boxed trait object would hide ParseIntError from the retained whole-scan
// retry classifier. Preserve concrete error identity, not only its display text.
fn into_anyhow(error: Box<dyn std::error::Error + Send + Sync>) -> Error {
    let error = match error.downcast::<std::str::Utf8Error>() {
        Ok(error) => return Error::new(*error),
        Err(error) => error,
    };
    let error = match error.downcast::<std::num::ParseIntError>() {
        Ok(error) => return Error::new(*error),
        Err(error) => error,
    };
    let error = match error.downcast::<callable::InvalidNativeChildren>() {
        Ok(error) => return Error::new(*error),
        Err(error) => error,
    };
    if error.to_string() == "worker proc input limit" {
        anyhow::anyhow!("worker proc input limit")
    } else {
        Error::from_boxed(error)
    }
}

/// One retained HIA invocation; the callable owns token conversion and ordering.
pub(super) fn parse(bytes: &[u8]) -> Result<Vec<u32>> {
    #[cfg(test)]
    CALLS.with(|calls| calls.set(calls.get() + 1));
    callable::parse_children(bytes).map_err(into_anyhow)
}

#[cfg(test)]
pub(super) fn call_count() -> usize {
    CALLS.with(std::cell::Cell::get)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn children_conversion_keeps_typed_errors_through_original_context() {
        let invalid = std::hint::black_box([0xff]);
        let original = std::str::from_utf8(&invalid).unwrap_err();
        let error = into_anyhow(Box::new(original)).context("original complete proc scan");
        let actual = error.downcast_ref::<std::str::Utf8Error>().unwrap();
        assert_eq!(
            (actual.valid_up_to(), actual.error_len()),
            (original.valid_up_to(), original.error_len())
        );
        for literal in ["", "x", "4294967296"] {
            let original = literal.parse::<u32>().unwrap_err();
            let error =
                into_anyhow(Box::new(original.clone())).context("original complete proc scan");
            assert_eq!(
                error
                    .downcast_ref::<std::num::ParseIntError>()
                    .unwrap()
                    .kind(),
                original.kind()
            );
            assert_eq!(error.chain().count(), 2);
        }
        assert!(into_anyhow(Box::new(callable::InvalidNativeChildren))
            .downcast_ref::<callable::InvalidNativeChildren>()
            .is_some());
    }
    #[test]
    fn conversion_keeps_standard_errors_visible_through_anyhow_context() {
        let invalid = std::hint::black_box([b'0', b' ', 0xe2, 0x82]);
        let utf8 = std::str::from_utf8(&invalid).unwrap_err();
        let error = into_anyhow(Box::new(utf8)).context("original child-list observation");
        let actual = error.downcast_ref::<std::str::Utf8Error>().unwrap();
        assert_eq!(actual.valid_up_to(), utf8.valid_up_to());
        assert_eq!(actual.error_len(), utf8.error_len());

        for literal in ["", "bad", "4294967296"] {
            let original = literal.parse::<u32>().unwrap_err();
            let error =
                into_anyhow(Box::new(original.clone())).context("original child-list observation");
            assert_eq!(
                error
                    .downcast_ref::<std::num::ParseIntError>()
                    .unwrap()
                    .kind(),
                original.kind()
            );
            assert_eq!(error.chain().count(), 2);
        }
        let error = into_anyhow(Box::new(callable::InvalidNativeChildren));
        assert!(error
            .downcast_ref::<callable::InvalidNativeChildren>()
            .is_some());
        let error = into_anyhow("worker proc input limit".into());
        assert_eq!(
            error.downcast_ref::<&'static str>(),
            Some(&"worker proc input limit")
        );
    }
}
