//! Actual ordinary dispatch versus its retained, source-guarded Rust declarations.
use super::*;

// This is the exact active caller with only its declaration and resolver names
// changed. The numeric source guard independently checks the frozen body.
pub(crate) fn resolve_tx_retry_policy_from_sources_original(
    max_retries_cli: Option<u32>,
    backoff_ms_cli: Option<u64>,
    env_max_retries_raw: Option<&str>,
    env_backoff_ms_raw: Option<&str>,
) -> RetryPolicy {
    RetryPolicy {
        max_retries: resolve_u32_original(
            max_retries_cli,
            env_max_retries_raw,
            DEFAULT_TX_ADAPTER_MAX_RETRIES,
            0,
        ),
        backoff_ms: resolve_u64_original(
            backoff_ms_cli,
            env_backoff_ms_raw,
            DEFAULT_TX_ADAPTER_BACKOFF_MS,
            0,
        ),
    }
}

#[test]
fn selected_numeric_resolvers_match_original_full_width_precedence() {
    let inputs = [
        None,
        Some(""),
        Some("0"),
        Some("+0"),
        Some("-0"),
        Some("1"),
        Some("33"),
        Some("4294967295"),
        Some("4294967296"),
        Some("18446744073709551615"),
        Some("18446744073709551616"),
        Some(" ‘＋１２３’ "),
        Some("＋１８４４６７４４０７３７０９５５１６１５"),
        Some("−1"),
        Some("－１"),
        Some("1\0\u{200b}2\u{feff}3"),
        Some("1 2"),
        Some("1‘2"),
        Some("+\t\u{200b}1"),
        Some("not a number"),
        Some("\u{0085}\u{3000}42\u{2060}\u{202f}"),
    ];
    for cli in [None, Some(0), Some(1), Some(33), Some(u32::MAX)] {
        for default in [0, 7, u32::MAX] {
            for minimum in [0, 1, 33, u32::MAX] {
                for env in inputs {
                    assert_eq!(
                        resolve_u32(cli, env, default, minimum),
                        resolve_u32_original(cli, env, default, minimum),
                        "u32 cli={cli:?}, env={env:?}, default={default}, min={minimum}"
                    );
                }
            }
        }
    }
    for cli in [None, Some(0), Some(1), Some(33), Some(u64::MAX)] {
        for default in [0, 7, u64::MAX] {
            for minimum in [0, 1, 33, u64::MAX] {
                for env in inputs {
                    assert_eq!(
                        resolve_u64(cli, env, default, minimum),
                        resolve_u64_original(cli, env, default, minimum),
                        "u64 cli={cli:?}, env={env:?}, default={default}, min={minimum}"
                    );
                }
            }
        }
    }
}

#[test]
fn selected_numeric_config_borrows_large_utf8_and_preserves_cli_short_circuit() {
    let padding = "\u{200b}".repeat(262_145);
    let large = format!("{padding}‘＋１８４４６７４４０７３７０９５５１６１５’{padding}");
    let invalid = format!("{}\0{}", "🦀".repeat(262_145), padding);
    for text in [&large, &invalid] {
        assert!(text.len() > 1_048_576);
        let before = text.clone();
        for (cli, default, minimum) in
            [(None, 7, 0), (Some(u64::MAX), 0, u64::MAX), (Some(0), 3, 1)]
        {
            assert_eq!(
                resolve_u64(cli, Some(text), default, minimum),
                resolve_u64_original(cli, Some(text), default, minimum)
            );
        }
        assert_eq!(text, &before);
    }
    for text in [None, Some("")] {
        assert_eq!(resolve_u64(None, text, 0, u64::MAX), 0);
        assert_eq!(resolve_u32(None, text, 0, u32::MAX), 0);
        assert_eq!(resolve_u64(Some(u64::MAX), text, 0, 0), u64::MAX);
        assert_eq!(resolve_u32(Some(u32::MAX), text, 0, 0), u32::MAX);
    }
}

#[test]
fn selected_numeric_config_preserves_actual_transaction_policy_caller() {
    let inputs = [
        None,
        Some(""),
        Some("1"),
        Some("‘＋４２’"),
        Some("4294967295"),
        Some("18446744073709551615"),
        Some("18446744073709551616"),
        Some("－１"),
        Some("1\0\u{200b}2"),
    ];
    for retries in [None, Some(0), Some(u32::MAX)] {
        for backoff in [None, Some(0), Some(u64::MAX)] {
            for env_retries in inputs {
                for env_backoff in inputs {
                    let actual = resolve_tx_retry_policy_from_sources(
                        retries,
                        backoff,
                        env_retries,
                        env_backoff,
                    );
                    let original = resolve_tx_retry_policy_from_sources_original(
                        retries,
                        backoff,
                        env_retries,
                        env_backoff,
                    );
                    assert_eq!(
                        (actual.max_retries, actual.backoff_ms),
                        (original.max_retries, original.backoff_ms)
                    );
                }
            }
        }
    }
}
