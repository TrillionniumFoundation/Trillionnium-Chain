//! Safe synchronous carrier for the statically linked V32 HIA prepare program.
//!
//! This crate selects no generation event, deadline, funding rule, SQL or
//! transaction order. Those commands come from the verified native program.
//! It borrows the caller's existing Connection and trusted owner for one call.
#![deny(unsafe_op_in_unsafe_fn)]

pub mod errors;
pub mod io;

#[cfg(feature = "native")]
mod native;
#[cfg(feature = "native")]
pub use native::{
    execute, Committed, Execution, Failure, Fence, Funding, InvocationHead, Owner, Request,
};

#[cfg(feature = "local-mutation")]
pub use native::{execute_local, LocalFailureKind, LocalMutation, LocalRequest};

#[cfg(feature = "verify")]
pub use native::verify_v39;

#[cfg(feature = "dispatch")]
pub use native::dispatch_v40::{
    execute_dispatch, DispatchDecision, DispatchExecution, DispatchRequest, Dispatched,
};

#[cfg(feature = "payment")]
pub use native::payment_v41::{execute_payment, PaymentOwner, PaymentRequest};

#[cfg(feature = "checked-bulk-fold")]
pub use native::readback_v44::{execute_readback, ReadbackExecution, ReadbackRequest};

#[cfg(feature = "checked-bulk-fold")]
pub use native::recovery_digests_v47::{
    execute_recovery_checkpoint_parts, execute_recovery_checkpoint_parts_with_scratch,
    execute_recovery_context, execute_recovery_context_with_scratch, RecoveryDigestFailure,
    RecoveryDigestScratch,
};

#[cfg(feature = "checked-bulk-fold")]
pub use native::checkpoint_v45::{
    execute_checkpoint, CheckpointExecution, CheckpointRequest, CheckpointValue,
};

#[cfg(feature = "payment")]
pub use native::reobserve_v43::{execute_reobserve, ReobserveExecution, ReobserveRequest};

#[cfg(feature = "settlement")]
pub use native::settlement_v42::{
    execute_settlement, Settled, SettlementDecision, SettlementExecution, SettlementOwner,
    SettlementRequest,
};
