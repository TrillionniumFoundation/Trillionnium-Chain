//! Marshal original contract fields; all checked additions execute in HIA.
use super::*;
use trnm_sqlite_io_boundary::grouped_shard_byte_totals::{
    advance, ByteTotals, ByteTotalsError, ChunkBytes,
};

pub(super) fn original_bytes(contracts: &[[CellRs46ShardContractV1; 6]]) -> Result<(u64, u64)> {
    let mut total = ByteTotals::default();
    for chunk in contracts {
        let next = ChunkBytes {
            source: chunk[0].binding().source_bytes(),
            wire: std::array::from_fn(|index| chunk[index].manifest().size()),
        };
        total = advance(total, next).map_err(|error| match error {
            ByteTotalsError::Size => "NATIVE_CELL_GROUPED_SIZE",
            ByteTotalsError::NativeContract => "NATIVE_CELL_GROUPED_BYTE_TOTALS_HIA_CONTRACT",
        })?;
    }
    Ok((total.source, total.wire))
}
