//! Selected Oracle ID validation through the source-bound HIA callable.
use crate::OracleError;

#[path = "../../../../hia/platform/oracle_id_callable_v1/binding.rs"]
mod callable;
use callable::IdDecision;

#[cfg(test)]
std::thread_local! {
    static CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

fn classify(raw: &str) -> IdDecision {
    #[cfg(test)]
    CALLS.with(|counter| counter.set(counter.get() + 1));
    callable::classify(raw).expect("native Oracle ID ABI integrity failure")
}

pub(super) fn source(raw: &str) -> Result<String, OracleError> {
    match classify(raw) {
        IdDecision::Canonical(canonical) => Ok(canonical),
        IdDecision::Empty => Err(OracleError::EmptySourceId),
        IdDecision::NonCanonical(canonical) => Err(OracleError::NonCanonicalSourceId {
            raw: raw.to_owned(),
            canonical,
        }),
    }
}

pub(super) fn feed(raw: &str) -> Result<String, OracleError> {
    match classify(raw) {
        IdDecision::Canonical(canonical) => Ok(canonical),
        IdDecision::Empty => Err(OracleError::EmptyFeedId),
        IdDecision::NonCanonical(canonical) => Err(OracleError::NonCanonicalFeedId {
            raw: raw.to_owned(),
            canonical,
        }),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{OracleSnapshot, OracleSourceId};

    fn count() -> usize {
        CALLS.with(std::cell::Cell::get)
    }

    #[test]
    fn public_source_parser_uses_the_native_callable() {
        let before = count();
        assert_eq!(
            OracleSourceId::parse("venue.main").unwrap().as_str(),
            "venue.main"
        );
        assert_eq!(count(), before + 1);
        let raw = "\u{2003}VENUE\u{a0}";
        assert_eq!(
            OracleSourceId::parse(raw),
            Err(OracleError::NonCanonicalSourceId {
                raw: raw.to_owned(),
                canonical: "venue".to_owned(),
            })
        );
        assert_eq!(count(), before + 2);
        assert_eq!(
            OracleSourceId::parse("\u{2003}"),
            Err(OracleError::EmptySourceId)
        );
        assert_eq!(count(), before + 3);
    }

    #[test]
    fn public_snapshot_constructor_uses_native_feed_and_source_validation() {
        let source = OracleSourceId::parse("venue").unwrap();
        let before = count();
        let snapshot = OracleSnapshot::new(
            "btc/usd",
            100,
            vec![source],
            1,
            Some(100),
            Some(0),
            1_000,
            2_000,
            3_000,
        )
        .unwrap();
        assert_eq!(snapshot.feed_id, "btc/usd");
        assert_eq!(snapshot.sources[0].as_str(), "venue");
        assert_eq!(count(), before + 2);
        let before = count();
        let raw = " BTC/USD ";
        assert_eq!(
            OracleSnapshot::new(
                raw,
                100,
                Vec::new(),
                1,
                Some(100),
                Some(0),
                1_000,
                2_000,
                3_000,
            ),
            Err(OracleError::NonCanonicalFeedId {
                raw: raw.to_owned(),
                canonical: "btc/usd".to_owned(),
            })
        );
        assert_eq!(count(), before + 1);
    }

    #[test]
    fn deserialized_source_reaches_native_validation_in_original_order() {
        let unchecked: OracleSourceId = serde_json::from_str("\" VENUE \"").unwrap();
        let before = count();
        assert_eq!(
            OracleSnapshot::new(
                "btc/usd",
                100,
                vec![unchecked],
                1,
                Some(100),
                Some(0),
                1_000,
                2_000,
                3_000,
            ),
            Err(OracleError::NonCanonicalSourceId {
                raw: " VENUE ".to_owned(),
                canonical: "venue".to_owned(),
            })
        );
        assert_eq!(count(), before + 2);
        let unchecked: OracleSourceId = serde_json::from_str("\" VENUE \"").unwrap();
        let before = count();
        assert_eq!(
            OracleSnapshot::new(
                "btc/usd",
                100,
                vec![unchecked],
                1,
                Some(100),
                Some(0),
                2_000,
                1_000,
                3_000,
            ),
            Err(OracleError::InvalidWindow {
                start_ms: 2_000,
                end_ms: 1_000
            })
        );
        assert_eq!(count(), before + 1);
    }

    #[test]
    fn typed_errors_keep_raw_strings_and_display_text() {
        for raw in ["a\0b", "a\u{85}b", "\u{7f}Ab", "\u{2003}Ab\u{3000}"] {
            let canonical = raw.trim().to_ascii_lowercase();
            let expected_source = OracleError::NonCanonicalSourceId {
                raw: raw.to_owned(),
                canonical: canonical.clone(),
            };
            let expected_feed = OracleError::NonCanonicalFeedId {
                raw: raw.to_owned(),
                canonical,
            };
            let before = count();
            let actual_source = source(raw).unwrap_err();
            let actual_feed = feed(raw).unwrap_err();
            assert_eq!(actual_source, expected_source);
            assert_eq!(actual_source.to_string(), expected_source.to_string());
            assert_eq!(actual_feed, expected_feed);
            assert_eq!(actual_feed.to_string(), expected_feed.to_string());
            assert_eq!(count(), before + 2);
        }
    }
}
