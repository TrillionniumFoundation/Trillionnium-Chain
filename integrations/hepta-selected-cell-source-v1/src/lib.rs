//! Explicit opt-in, read-only source observations from real Hepta CURRENT and
//! selection into the original complete V3 byte owner. No effect authorization.
//!
//! This crate does not make CURRENT linearizable with model execution. Its
//! private tokens record checks performed by this particular owner instance.
#![forbid(unsafe_code)]

mod descriptor;
mod source_owner;

pub use descriptor::{
    DESCRIPTOR_BYTES_V1, HeptaSelectedCellSourceDescriptorV1, SELECTED_CELL_SOURCE_PROFILE_V1,
    selected_cell_source_compatibility_v1,
};
#[cfg(target_os = "linux")]
pub use source_owner::VerifiedSelectedCellSealedV1;
pub use source_owner::{
    SelectedCellSourceConfigV1, SelectedCellSourceErrorV1, SelectedCellSourceLimitsV1,
    SelectedCellSourceObservationV1, SelectedCellSourceOwnerV1, SelectedCellSourceReadbackV1,
    SelectedCellSourceUsageV1,
};

pub type SourceResultV1<T> = Result<T, SelectedCellSourceErrorV1>;
