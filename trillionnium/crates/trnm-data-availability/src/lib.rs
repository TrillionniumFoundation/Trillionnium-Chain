//! Candidate-only local transaction-batch DA kernel for portable application AI-native v1.
//!
//! The crate is deliberately non-normative and cannot activate protocol v1,
//! authorize Order votes, or release a production DA attestation.
//!
//! The durable signing carrier is intentionally linear and cannot be forged
//! or copied outside this crate:
//!
//! ```compile_fail
//! use trnm_data_availability::DurableAttestationIntentV1;
//! fn copy_intent(intent: DurableAttestationIntentV1) {
//!     let _copy = intent.clone();
//! }
//! ```
//!
//! ```compile_fail
//! use trnm_data_availability::DurableAttestationIntentV1;
//! let _forged = DurableAttestationIntentV1 {};
//! ```
//!
//! Production byte deletion is likewise unreachable until a later Node/CAS
//! tranche owns the sole authority issuer:
//!
//! ```compile_fail
//! use trnm_data_availability::CommittedGcPermitV1;
//! let _forged = CommittedGcPermitV1 {};
//! ```
//!
//! ```compile_fail
//! use trnm_data_availability::CommittedGcPermitV1;
//! fn copy_permit(permit: CommittedGcPermitV1) {
//!     let _copy = permit.clone();
//! }
//! ```
//!
//! Signed retrieval response intents and verified repair proofs are likewise
//! linear and cannot be forged or copied by downstream callers:
//!
//! ```compile_fail
//! use trnm_data_availability::RetrievalResponseIntentV1;
//! fn copy_response(intent: RetrievalResponseIntentV1) {
//!     let _copy = intent.clone();
//! }
//! ```
//!
//! ```compile_fail
//! use trnm_data_availability::RetrievalResponseIntentV1;
//! let _forged = RetrievalResponseIntentV1 {};
//! ```
//!
//! ```compile_fail
//! use trnm_data_availability::VerifiedRetrievalProofV1;
//! fn copy_proof(proof: VerifiedRetrievalProofV1) {
//!     let _copy = proof.clone();
//! }
//! ```
//!
//! ```compile_fail
//! use trnm_data_availability::VerifiedRetrievalProofV1;
//! let _forged = VerifiedRetrievalProofV1 {};
//! ```

#![forbid(unsafe_code)]

// Default builds expand these hooks to the original operation.
macro_rules! normal_phase_scope {
    ($phase:ident) => {
        #[cfg(feature = "normal-phase-observer")]
        let _normal_phase_span =
            crate::normal_phase_observer::Span::new(crate::normal_phase_observer::Phase::$phase);
    };
}
macro_rules! normal_phase_measure {
    ($phase:ident, $operation:expr) => {{
        normal_phase_scope!($phase);
        $operation
    }};
}
macro_rules! normal_phase_io {
    ($phase:ident, $operation:expr) => {{
        #[cfg(feature = "normal-phase-observer")]
        let normal_phase_span =
            crate::normal_phase_observer::Span::new(crate::normal_phase_observer::Phase::$phase);
        let result = $operation;
        #[cfg(feature = "normal-phase-observer")]
        {
            drop(normal_phase_span);
            crate::normal_phase_observer::note_io(
                crate::normal_phase_observer::Phase::$phase,
                &result,
            );
        }
        result
    }};
}

// The operation keeps its value and original ownership in either feature mode.
macro_rules! normal_publication_measure {
    ($part:ident, $operation:expr $(,)?) => {{
        #[cfg(feature = "normal-phase-observer")]
        let _normal_publication_span =
            crate::normal_phase_observer::publication_subphases::Span::new(
                crate::normal_phase_observer::publication_subphases::Part::$part,
            );
        $operation
    }};
}

// A separate opt-in parent for one original batch store call. The result is
// evaluated once and returned unchanged; early return/unwind drops the token.
macro_rules! normal_batch_publication_measure {
    ($members:expr, $operation:expr $(,)?) => {{
        #[cfg(feature = "normal-phase-observer")]
        {
            let span = crate::normal_phase_observer::batch_publication::ParentSpan::new($members);
            let result = $operation;
            span.finish(result.is_ok());
            result
        }
        #[cfg(not(feature = "normal-phase-observer"))]
        {
            $operation
        }
    }};
}

#[cfg(feature = "normal-phase-observer")]
#[doc(hidden)]
pub mod normal_phase_observer;

macro_rules! ready_batch_measure {
    ($owner:expr, $manifest:expr, $chunks:expr, $operation:expr) => {{
        #[cfg(feature = "normal-phase-observer")]
        let span = crate::ready_batch_observer::Span::new($owner, $manifest, $chunks);
        let result = $operation;
        #[cfg(feature = "normal-phase-observer")]
        span.finish(result.is_ok());
        result
    }};
}

#[cfg(feature = "normal-phase-observer")]
#[doc(hidden)]
pub mod ready_batch_observer;

mod codec;
mod error;
mod retrieval;
mod store;
mod types;

pub mod cell;

pub use error::{DaErrorCodeV1, DaErrorV1, DaResultV1};
pub use retrieval::{
    DaChunkInclusionProofV1, MerkleStepV1, RetrievalProofV1, RetrievalReceiptBodyV1,
    RetrievalRequestBodyV1, RetrievalRequestV1, RetrievalRequesterAuthorityV1,
    RetrievalResponseIntentV1, RetrievalResponseV1, ReturnedChunkEntryV1, VerifiedRetrievalProofV1,
};
pub use store::{
    AttestationPreparationOutcomeV1, BatchAdmissionOutcomeV1, BatchAvailabilityStateV1,
    CertifiedBatchFactsV1, CertifiedBatchV1, CommittedGcPermitV1, DaCertifiedBatchFreshReadbackV1,
    DaFreshReadbackV1, DaStoreConfigV1, DataAvailabilityStoreV1, DurableAttestationIntentV1,
    LocalRetrievalV1,
};
pub use types::{
    AttestorEquivocationEvidenceV1, AvailabilityCertificateIdV1, AvailabilityCertificateV1,
    BatchIdV1, ChunkIdV1, DaAttestationBodyV1, DaAttestationIdV1, DaAttestationV1,
    DaAuthorAuthorityV1, DaBatchAuthorV1, DaBatchEnvelopeV1, DaCommitteeDescriptorV1,
    DaCommitteeIdV1, DaMemberV1, DaNamespaceV1, DaObjectKindV1, DaObligationIdV1, DaObligationV1,
    DaPolicyV1, Hash32V1, ProtocolContextV1, TypedDaObjectIdV1, UnsignedTransactionBatchV1,
    WithholdingEvidenceIdV1,
};

#[cfg(test)]
mod tests;
