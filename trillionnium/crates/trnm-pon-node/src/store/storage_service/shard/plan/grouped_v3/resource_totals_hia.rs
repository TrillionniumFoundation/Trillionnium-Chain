//! Marshal only the five totals after the original child identity checks.
use crate::Result;
use trnm_sqlite_io_boundary::grouped_shard_resource_totals::{
    advance, ResourceTotals, ResourceTotalsError,
};

pub(super) fn next_totals(
    monetary: u64,
    resources: [u64; 4],
    child_monetary: u64,
    child_resources: [u64; 4],
) -> Result<(u64, [u64; 4])> {
    let next = advance(
        ResourceTotals {
            monetary,
            resources,
        },
        ResourceTotals {
            monetary: child_monetary,
            resources: child_resources,
        },
    )
    .map_err(|error| match error {
        ResourceTotalsError::Monetary => "NATIVE_CELL_GROUP_MONETARY_OVERFLOW",
        ResourceTotalsError::Resource => "NATIVE_CELL_GROUP_RESOURCE_OVERFLOW",
        ResourceTotalsError::NativeContract => "NATIVE_CELL_GROUP_RESOURCE_TOTALS_HIA_CONTRACT",
    })?;
    Ok((next.monetary, next.resources))
}
