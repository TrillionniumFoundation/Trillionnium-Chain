//! Mechanical GE32-to-public-error conversion; no generation decision replay.
use crate::native_budget::NativeBudgetErrorV1;
#[cfg(test)]
use trnm_generation_prepare_boundary::errors::{decode_error, ErrorAbiFault, RetainedError};
use trnm_generation_prepare_boundary::errors::{CommitPhase, DecodedError, DecodedFailure};

/// Convert an already validated, once-consumed boundary failure to the unchanged
/// public error type. The service consumer must not decode or consume it again.
pub(super) fn map_native_failure(
    decoded: DecodedFailure<NativeBudgetErrorV1>,
) -> (NativeBudgetErrorV1, CommitPhase) {
    let error = match decoded.error {
        DecodedError::Invalid(reason) => NativeBudgetErrorV1::Invalid(reason),
        DecodedError::Callback(original) => original,
        DecodedError::Store(original) => NativeBudgetErrorV1::Store(original),
        DecodedError::Io(original) => NativeBudgetErrorV1::Io(original),
    };
    (error, decoded.commit_phase)
}

#[cfg(test)]
pub(super) fn decode_native_error(
    raw: &[u8],
    retained: &mut Option<RetainedError<NativeBudgetErrorV1>>,
) -> std::result::Result<(NativeBudgetErrorV1, CommitPhase), ErrorAbiFault> {
    Ok(map_native_failure(decode_error(raw, retained)?))
}

#[cfg(test)]
mod tests {
    use super::*;
    use rusqlite::{types::Type, Connection, Error as StoreError};
    use std::{fmt, io, sync::Arc};
    use trnm_generation_prepare_boundary::errors::{RetainedCause, INVALID_REASONS, PACKET_BYTES};
    use trnm_generation_prepare_boundary::io::Provider;

    fn packet(kind: u32, detail: u32, token: u64, phase: u32) -> Vec<u8> {
        let mut raw = vec![0; PACKET_BYTES];
        raw[..4].copy_from_slice(b"GE32");
        raw[4..8].copy_from_slice(&1u32.to_le_bytes());
        raw[8..12].copy_from_slice(&kind.to_le_bytes());
        raw[12..16].copy_from_slice(&detail.to_le_bytes());
        raw[16..24].copy_from_slice(&token.to_le_bytes());
        raw[48..52].copy_from_slice(&phase.to_le_bytes());
        raw
    }

    fn from_store(error: StoreError, phase: u32) -> (NativeBudgetErrorV1, CommitPhase) {
        let mut retained = Some(RetainedError {
            token: 91,
            cause: RetainedCause::Store(error),
        });
        let decoded = decode_native_error(&packet(3, 0, 91, phase), &mut retained).unwrap();
        assert!(retained.is_none());
        decoded
    }

    #[test]
    fn v32_every_native_invalid_reason_keeps_the_original_public_cause() {
        for (index, reason) in INVALID_REASONS.iter().enumerate() {
            let mut retained = None;
            let (error, phase) =
                decode_native_error(&packet(1, index as u32 + 1, 0, 0), &mut retained).unwrap();
            match error {
                NativeBudgetErrorV1::Invalid(actual) => assert_eq!(actual, *reason),
                other => panic!("Invalid was changed to another original variant: {other:?}"),
            }
            assert_eq!(phase, CommitPhase::NotAttempted);
        }
        for unknown in [0, INVALID_REASONS.len() as u32 + 1, 101, 198, u32::MAX] {
            assert!(decode_native_error(&packet(1, unknown, 0, 0), &mut None).is_err());
        }
    }

    #[test]
    fn v32_real_sqlite_errors_keep_the_exact_variant_code_column_and_message() {
        let connection = Connection::open_in_memory().unwrap();
        let errors = [
            connection
                .query_row("SELECT value FROM absent_table", [], |row| {
                    row.get::<_, i64>(0)
                })
                .unwrap_err(),
            connection
                .query_row("SELECT 1 WHERE 0", [], |row| row.get::<_, i64>(0))
                .unwrap_err(),
            connection
                .query_row("SELECT 'text' AS sequence", [], |row| row.get::<_, u64>(0))
                .unwrap_err(),
            connection
                .query_row("SELECT -1 AS sequence", [], |row| row.get::<_, u64>(0))
                .unwrap_err(),
            connection
                .query_row("SELECT CAST(x'ff' AS TEXT) AS sql", [], |row| {
                    row.get::<_, String>(0)
                })
                .unwrap_err(),
            connection
                .query_row("SELECT FROM", [], |row| row.get::<_, i64>(0))
                .unwrap_err(),
        ];
        assert!(matches!(&errors[0], StoreError::SqliteFailure(..)));
        assert!(matches!(&errors[1], StoreError::QueryReturnedNoRows));
        assert!(
            matches!(&errors[2], StoreError::InvalidColumnType(0, name, Type::Text) if name == "sequence")
        );
        assert!(matches!(
            &errors[3],
            StoreError::IntegralValueOutOfRange(0, -1)
        ));
        assert!(matches!(&errors[4], StoreError::Utf8Error(0, _)));
        assert!(matches!(&errors[5], StoreError::SqlInputError { offset, .. } if *offset >= 0));
        for original in errors {
            let debug = format!("{original:?}");
            let display = original.to_string();
            let (error, phase) = from_store(original, 0);
            let NativeBudgetErrorV1::Store(actual) = error else {
                panic!("A real Store error changed its original class");
            };
            assert_eq!(format!("{actual:?}"), debug);
            assert_eq!(actual.to_string(), display);
            assert_eq!(phase, CommitPhase::NotAttempted);
        }
    }

    #[derive(Debug)]
    struct OwnedCause(Arc<String>);

    impl fmt::Display for OwnedCause {
        fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
            formatter.write_str(&self.0)
        }
    }

    impl std::error::Error for OwnedCause {}

    #[test]
    fn v32_store_conversion_failure_retains_its_original_boxed_source() {
        let identity = Arc::new(String::from("original conversion source"));
        let cause: Box<dyn std::error::Error + Send + Sync> =
            Box::new(OwnedCause(Arc::clone(&identity)));
        let original_pointer = std::ptr::from_ref(cause.as_ref());
        let original = StoreError::FromSqlConversionFailure(7, Type::Blob, cause);
        let (actual, _) = from_store(original, 0);
        let NativeBudgetErrorV1::Store(StoreError::FromSqlConversionFailure(column, kind, cause)) =
            actual
        else {
            panic!("The original boxed Store cause was reconstructed or changed");
        };
        assert_eq!((column, kind), (7, Type::Blob));
        assert!(std::ptr::eq(
            original_pointer,
            std::ptr::from_ref(cause.as_ref())
        ));
        assert!(Arc::ptr_eq(
            &cause.downcast_ref::<OwnedCause>().unwrap().0,
            &identity
        ));
    }

    #[test]
    fn v32_io_preserves_raw_errno_and_the_original_owned_custom_cause() {
        let identity = Arc::new(String::from("original Borsh parse cause"));
        let original = io::Error::new(
            io::ErrorKind::InvalidData,
            OwnedCause(Arc::clone(&identity)),
        );
        let mut retained = Some(RetainedError {
            token: 5,
            cause: RetainedCause::Io(original),
        });
        let (actual, _) = decode_native_error(&packet(4, 0, 5, 0), &mut retained).unwrap();
        let NativeBudgetErrorV1::Io(cause) = actual else {
            panic!("Io changed class")
        };
        assert_eq!(cause.kind(), io::ErrorKind::InvalidData);
        assert!(Arc::ptr_eq(
            &cause
                .get_ref()
                .unwrap()
                .downcast_ref::<OwnedCause>()
                .unwrap()
                .0,
            &identity
        ));
        let mut retained = Some(RetainedError {
            token: 6,
            cause: RetainedCause::Io(io::Error::from_raw_os_error(13)),
        });
        let (actual, _) = decode_native_error(&packet(4, 0, 6, 0), &mut retained).unwrap();
        let NativeBudgetErrorV1::Io(cause) = actual else {
            panic!("OS Io changed class")
        };
        assert_eq!(cause.raw_os_error(), Some(13));
        assert!(retained.is_none());
    }

    #[test]
    fn v32_callback_moves_the_original_owner_string_allocation_once() {
        let cause = "owner cause without a private diagnostic size limit: ".repeat(2048);
        let original_pointer = cause.as_ptr();
        let mut retained = Some(RetainedError {
            token: 17,
            cause: RetainedCause::Callback(NativeBudgetErrorV1::Owner(cause)),
        });
        let raw = packet(2, 0, 17, 0);
        let (actual, _) = decode_native_error(&raw, &mut retained).unwrap();
        let NativeBudgetErrorV1::Owner(cause) = actual else {
            panic!("Owner changed class")
        };
        assert_eq!(cause.as_ptr(), original_pointer);
        assert!(retained.is_none());
        assert!(decode_native_error(&raw, &mut retained).is_err());
    }

    #[test]
    fn v32_callback_invalid_store_and_io_are_not_coerced_to_owner_strings() {
        let connection = Connection::open_in_memory().unwrap();
        let originals = [
            NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE"),
            NativeBudgetErrorV1::Store(
                connection
                    .query_row("SELECT 1 WHERE 0", [], |row| row.get::<_, i64>(0))
                    .unwrap_err(),
            ),
            NativeBudgetErrorV1::Io(io::Error::from_raw_os_error(2)),
        ];
        for original in originals {
            let before = format!("{original:?}");
            let mut retained = Some(RetainedError {
                token: 8,
                cause: RetainedCause::Callback(original),
            });
            let (actual, _) = decode_native_error(&packet(2, 0, 8, 0), &mut retained).unwrap();
            assert_eq!(format!("{actual:?}"), before);
            assert!(retained.is_none());
        }
    }

    #[test]
    fn v32_malformed_or_unrelated_tokens_do_not_consume_the_original_cause() {
        let base = packet(3, 0, 7, 0);
        let mut changed = vec![
            packet(3, 0, 8, 0),
            packet(4, 0, 7, 0),
            packet(3, 1, 7, 0),
            packet(1, 1, 0, 0),
            packet(3, 0, 0, 0),
            packet(3, 0, 7, 3),
        ];
        for offset in [0, 4, 24, 32, 40, 52, 56] {
            let mut raw = base.clone();
            raw[offset] ^= 1;
            changed.push(raw);
        }
        changed.push(base[..63].to_vec());
        let mut with_success_head = base.clone();
        with_success_head.extend_from_slice(&[0; 8]);
        changed.push(with_success_head);
        for raw in changed {
            let mut retained = Some(RetainedError {
                token: 7,
                cause: RetainedCause::Store(StoreError::QueryReturnedNoRows),
            });
            assert!(decode_native_error(&raw, &mut retained).is_err());
            assert!(matches!(
                retained,
                Some(RetainedError {
                    token: 7,
                    cause: RetainedCause::Store(StoreError::QueryReturnedNoRows),
                })
            ));
        }
        assert!(decode_native_error(&base, &mut None).is_err());
    }

    #[test]
    fn v32_commit_uncertainty_remains_an_error_without_a_checkpoint() {
        for (value, expected) in [
            (0, CommitPhase::NotAttempted),
            (1, CommitPhase::AttemptedUncertain),
            (2, CommitPhase::Acknowledged),
        ] {
            let (error, phase) = from_store(StoreError::QueryReturnedNoRows, value);
            assert!(matches!(
                error,
                NativeBudgetErrorV1::Store(StoreError::QueryReturnedNoRows)
            ));
            assert_eq!(phase, expected);
            let mut retained = Some(RetainedError {
                token: 9,
                cause: RetainedCause::Callback(NativeBudgetErrorV1::Owner("owner".into())),
            });
            if value != 0 {
                assert!(decode_native_error(&packet(2, 0, 9, value), &mut retained).is_err());
                assert!(retained.is_some());
            }
        }
    }

    fn codec_error(selector: u64, argument0: u64, argument1: u64) -> io::Error {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<NativeBudgetErrorV1>::new(&mut connection);
        let request: Vec<u8> = [selector, argument0, argument1]
            .into_iter()
            .flat_map(u64::to_le_bytes)
            .collect();
        let response = provider.invoke(12, &request).unwrap();
        assert_eq!(response.len(), 16);
        let token = u64::from_le_bytes(response[..8].try_into().unwrap());
        assert_ne!(token, 0);
        assert_eq!(u64::from_le_bytes(response[8..16].try_into().unwrap()), 4);
        let mut finished = provider.finish();
        assert!(finished.lifecycle_clean());
        let (error, phase) =
            decode_native_error(&packet(4, 0, token, 0), &mut finished.retained).unwrap();
        assert_eq!(phase, CommitPhase::NotAttempted);
        assert!(finished.retained.is_none());
        let NativeBudgetErrorV1::Io(error) = error else {
            panic!("native codec error changed class")
        };
        error
    }

    fn same_codec_error(original: io::Error, native: io::Error) {
        assert_eq!(native.kind(), original.kind());
        assert_eq!(native.kind(), io::ErrorKind::InvalidData);
        assert_eq!(native.raw_os_error(), original.raw_os_error());
        assert_eq!(native.to_string(), original.to_string());
        assert_eq!(format!("{native:?}"), format!("{original:?}"));
        assert_eq!(
            native.get_ref().map(|error| format!("{error:?}")),
            original.get_ref().map(|error| format!("{error:?}"))
        );
    }

    #[test]
    fn v32_native_codec_factory_matches_actual_borsh_short_trailing_enum_and_option_errors() {
        use crate::native_generation_budget_v2::GenerationLaneV2;
        same_codec_error(
            borsh::from_slice::<u64>(&[]).unwrap_err(),
            codec_error(1, 0, 0),
        );
        same_codec_error(
            borsh::from_slice::<[u8; 32]>(&[0; 31]).unwrap_err(),
            codec_error(1, 0, 0),
        );
        same_codec_error(
            borsh::from_slice::<u8>(&[0, 1]).unwrap_err(),
            codec_error(2, 0, 0),
        );
        for tag in [1u8, 2, 128, 255] {
            same_codec_error(
                borsh::from_slice::<GenerationLaneV2>(&[tag]).unwrap_err(),
                codec_error(3, u64::from(tag), 0),
            );
        }
        for tag in [2u8, 128, 255] {
            same_codec_error(
                borsh::from_slice::<Option<u8>>(&[tag]).unwrap_err(),
                codec_error(4, u64::from(tag), 0),
            );
        }
    }

    #[test]
    fn v32_native_codec_factory_matches_actual_borsh_string_utf8_error_payloads() {
        for bytes in [
            vec![255],
            vec![b'a', 0xe2, b'b'],
            vec![0xe2, 0x82, b'b'],
            vec![0xf0, 0x90, 0x80, b'b'],
            vec![b'x', b'x', 0xe2, 0x82],
            vec![0xc0, 0x80],
            vec![0xed, 0xa0, 0x80],
            vec![0xf4, 0x90, 0x80, 0x80],
        ] {
            // This is the frozen Rust oracle in a differential test only. The
            // production factory receives no payload and never runs this parse.
            let utf8 = std::str::from_utf8(&bytes).unwrap_err();
            let mut encoded = (bytes.len() as u32).to_le_bytes().to_vec();
            encoded.extend_from_slice(&bytes);
            let (selector, argument1) = match utf8.error_len() {
                Some(length) => (5, length as u64),
                None => (6, 0),
            };
            same_codec_error(
                borsh::from_slice::<String>(&encoded).unwrap_err(),
                codec_error(selector, utf8.valid_up_to() as u64, argument1),
            );
        }
    }

    #[test]
    fn v32_normal_failed_rollback_is_not_retried_after_original_primary() {
        use rusqlite::hooks::{AuthAction, AuthContext, Authorization, TransactionOperation};
        use rusqlite::TransactionBehavior;
        use std::sync::atomic::{AtomicUsize, Ordering};

        fn deny_first_rollback(connection: &mut Connection) -> Arc<AtomicUsize> {
            let attempts = Arc::new(AtomicUsize::new(0));
            let observed = Arc::clone(&attempts);
            connection
                .authorizer(Some(move |context: AuthContext<'_>| {
                    if matches!(
                        context.action,
                        AuthAction::Transaction {
                            operation: TransactionOperation::Rollback,
                        }
                    ) && observed.fetch_add(1, Ordering::SeqCst) == 0
                    {
                        return Authorization::Deny;
                    }
                    Authorization::Allow
                }))
                .unwrap();
            attempts
        }

        fn operation(
            provider: &mut Provider<'_, NativeBudgetErrorV1>,
            opcode: u64,
            words: &[u64],
            tail: &[u8],
        ) -> Vec<u8> {
            let mut raw: Vec<u8> = words.iter().flat_map(|word| word.to_le_bytes()).collect();
            raw.extend_from_slice(tail);
            provider.invoke(opcode, &raw).unwrap()
        }

        for store_failure in [false, true] {
            let mut original = Connection::open_in_memory().unwrap();
            let mut native = Connection::open_in_memory().unwrap();
            let original_attempts = deny_first_rollback(&mut original);
            let native_attempts = deny_first_rollback(&mut native);

            // The original make-error path drops its live Transaction. This
            // actual rusqlite Drop performs one rollback and ignores its error.
            let original_result = (|| -> Result<(), NativeBudgetErrorV1> {
                let transaction =
                    original.transaction_with_behavior(TransactionBehavior::Immediate)?;
                if store_failure {
                    transaction
                        .query_row("SELECT 'text' AS sequence", [], |row| row.get::<_, u64>(0))?;
                }
                Err(NativeBudgetErrorV1::Invalid("GENERATION_ORIGINAL_DEADLINE"))
            })();
            let expected = original_result.unwrap_err();
            assert_eq!(original_attempts.load(Ordering::SeqCst), 1);
            assert!(!original.is_autocommit());

            let mut provider = Provider::<NativeBudgetErrorV1>::new(&mut native);
            assert_eq!(
                operation(&mut provider, 7, &[], b"BEGIN IMMEDIATE"),
                0u64.to_le_bytes()
            );
            let (kind, detail, token) = if store_failure {
                operation(&mut provider, 1, &[0], b"SELECT 'text' AS sequence");
                operation(&mut provider, 3, &[0], &[]);
                operation(&mut provider, 11, &[0], &[]);
                let failed = operation(&mut provider, 5, &[0, 0, 2], &[]);
                (3, 0, u64::from_le_bytes(failed[..8].try_into().unwrap()))
            } else {
                (1, 30, 0)
            };
            operation(&mut provider, 13, &[], &[]);
            operation(&mut provider, 8, &[0], &[]);
            let secondary = operation(&mut provider, 7, &[], b"ROLLBACK");
            assert_ne!(u64::from_le_bytes(secondary[..8].try_into().unwrap()), 0);
            let mut finished = provider.finish();
            assert!(finished.normal_rollback_attempted);
            assert!(!finished.emergency_rollback_attempted);
            assert!(!finished.exit_autocommit);
            assert!(!finished.lifecycle_clean());
            assert!(finished.secondary.is_some());
            let (actual, _) =
                decode_native_error(&packet(kind, detail, token, 0), &mut finished.retained)
                    .unwrap();
            assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
            assert_eq!(native_attempts.load(Ordering::SeqCst), 1);
            assert!(!native.is_autocommit());

            // Test cleanup is explicit and outside both compared invocations.
            for connection in [&mut native, &mut original] {
                connection
                    .authorizer(None::<fn(AuthContext<'_>) -> Authorization>)
                    .unwrap();
                connection.execute_batch("ROLLBACK").unwrap();
            }
        }
    }
}
