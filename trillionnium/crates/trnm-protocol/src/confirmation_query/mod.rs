//! Bounded M14 query admission shared by the two existing Node confirmation owners.
//! Only the count and exact (transaction, block) uniqueness are decided here.
#[cfg(all(feature = "hia-confirmation-query-native", not(confirmation_query_hia)))]
compile_error!("confirmation query native feature requires source-bound native cfg");
#[cfg(all(confirmation_query_hia, not(feature = "hia-confirmation-query-native")))]
compile_error!("confirmation query native cfg requires explicit native feature");

use crate::pon_wire::Hash;

#[cfg(confirmation_query_hia)]
mod selected;
#[cfg(test)]
mod tests;

/// Preserve the original error order before any observation callback or SQL read.
pub fn validate(queries: &[(Hash, Hash)]) -> Result<(), &'static str> {
    #[cfg(confirmation_query_hia)]
    {
        selected::validate(queries)
    }
    #[cfg(not(confirmation_query_hia))]
    {
        original(queries)
    }
}

fn original(queries: &[(Hash, Hash)]) -> Result<(), &'static str> {
    use std::collections::BTreeSet;
    if !(1..=256).contains(&queries.len()) {
        return Err("CONFIRMATION_LIMIT");
    }
    let unique: BTreeSet<_> = queries.iter().copied().collect();
    if unique.len() != queries.len() {
        return Err("DUPLICATE_QUERY");
    }
    Ok(())
}

// Retain the reference's type checking; selected runtime never falls back to it.
#[cfg(confirmation_query_hia)]
type OriginalAdmission = fn(&[(Hash, Hash)]) -> Result<(), &'static str>;
#[cfg(confirmation_query_hia)]
const _: OriginalAdmission = original;
