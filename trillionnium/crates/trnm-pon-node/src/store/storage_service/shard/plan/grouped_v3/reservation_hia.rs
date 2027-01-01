//! Optional HIA calculation. The original caller owns all budget mutations.
use super::*;
use trnm_sqlite_io_boundary::grouped_shard_reservation::{
    reserve, Limits, ReservationError, ReservationInput, Usage,
};

pub(super) fn storage_reservation(
    verification: &NativeCellRetainedShardVerificationBudgetV1,
    chunks: usize,
    wire_bytes: u64,
    source_bytes: u64,
) -> Result<CellRs46RepairUsageV1> {
    let used = verification.usage();
    let proposed = reserve(ReservationInput {
        chunks: u64::try_from(chunks).map_err(|_| "NATIVE_CELL_GROUPED_SIZE")?,
        wire_bytes,
        source_bytes,
        used: Usage {
            attempts: used.attempts_committed,
            input_bytes: used.input_bytes_committed,
            reconstruction_bytes: used.reconstruction_bytes_committed,
            cache_bytes: used.cache_bytes_committed,
        },
        limits: Limits {
            attempts: verification.attempts,
            input_bytes: verification.input_bytes,
            reconstruction_bytes: verification.reconstruction_bytes,
        },
    })
    .map_err(|error| match error {
        ReservationError::Size => "NATIVE_CELL_GROUPED_SIZE",
        ReservationError::Reservation => "NATIVE_CELL_GROUPED_VERIFICATION_RESERVATION",
        ReservationError::NativeContract => "NATIVE_CELL_GROUPED_HIA_CONTRACT",
    })?;
    Ok(CellRs46RepairUsageV1 {
        attempts_committed: proposed.attempts,
        input_bytes_committed: proposed.input_bytes,
        reconstruction_bytes_committed: proposed.reconstruction_bytes,
        cache_bytes_committed: proposed.cache_bytes,
    })
}
