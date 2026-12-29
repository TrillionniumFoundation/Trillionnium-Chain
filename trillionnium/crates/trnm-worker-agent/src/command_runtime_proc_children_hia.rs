//! Selected child-list parser; retain ordinary Worker's concrete error types.
use anyhow::{Error, Result};

#[path = "../../../../hia/platform/worker_proc_children_callable_v1/binding.rs"]
mod callable;

#[cfg(test)]
std::thread_local! {
    static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

/// Recover concrete standard errors before entering the ordinary scan's
/// anyhow chain, so its original numeric retry classifier can still see them.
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

/// HIA validates, parses, sorts and deduplicates one complete bounded proc file.
/// The ordinary caller only unions the returned IDs with other task files.
pub(super) fn parse(bytes: &[u8]) -> Result<Vec<u32>> {
    #[cfg(test)]
    CALLS.with(|counter| counter.set(counter.get() + 1));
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
