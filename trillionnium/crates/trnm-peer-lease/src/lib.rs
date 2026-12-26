#![forbid(unsafe_code)]
//! Cross-process external peer lease/fencing authority.
//!
//! This crate supplies a deliberately narrow Unix daemon/client boundary for
//! authenticated P2P admission.  The daemon owns an append-only, SHA-256
//! hash-chain journal and allocates strictly increasing generations for a
//! `(local, remote, direction, epoch, peer-scope)` scope.  Restart,
//! tampering, truncation and stale tokens fail closed.
//!
//! It does **not** carry consensus payloads, evaluate ledger rules, attest a
//! host, resolve a private key, or activate a node runtime.  A P2P node
//! must explicitly consume and revalidate a token before each worker/generation
//! action; this crate cannot make that runtime integration implicitly safe.

// Authority journals require the Unix owner/mode/link and descriptor guarantees
// implemented by this crate. Merely compiling the portable protocol on another
// platform must never authorize a weaker filesystem owner.
fn require_private_storage_platform() -> std::io::Result<()> {
    #[cfg(unix)]
    {
        Ok(())
    }
    #[cfg(not(unix))]
    {
        Err(std::io::Error::new(
            std::io::ErrorKind::Unsupported,
            "peer lease private authority storage requires Unix owner and descriptor semantics",
        ))
    }
}

mod payload;
mod payload_body;
mod payload_recovery;
mod protocol;
mod store;

#[cfg(unix)]
mod unix;

pub use payload::{
    payload_replay_run_id_hash_v1, PayloadReplayDirectionV1, PayloadReplayErrorV1,
    PayloadReplayFrameV1, PayloadReplayNamespaceV1, PayloadReplayReceiptV1, PayloadReplayStoreV1,
    PAYLOAD_REPLAY_APPEND_ONLY_HASH_CHAIN_V1, PAYLOAD_REPLAY_CANDIDATE_V1,
    PAYLOAD_REPLAY_MAX_PAYLOAD_BYTES_V1, PAYLOAD_REPLAY_MAX_RECORDS_V1,
    PAYLOAD_REPLAY_MAX_TEMPORARY_FILES_V1, PAYLOAD_REPLAY_MAX_TEMPORARY_SCAN_ENTRIES_V1,
    PAYLOAD_REPLAY_MAX_WAL_BYTES_V1, PAYLOAD_REPLAY_PRODUCTION_ACTIVATION_V1,
};
pub use payload_body::{
    payload_replay_body_digest_v1, PayloadReplayAuthenticatedBodyV1, PayloadReplayBodyReceiptV1,
    PayloadReplayBodyStoreV1, PAYLOAD_REPLAY_BODY_STORE_CANDIDATE_V1,
    PAYLOAD_REPLAY_BODY_STORE_PRODUCTION_ACTIVATION_V1, PAYLOAD_REPLAY_MAX_BODY_STORE_BYTES_V1,
};
pub use payload_recovery::{
    PayloadReplayCoreAckReceiptV1, PayloadReplayCoreAcknowledgementV1,
    PayloadReplayRecoveryErrorV1, PayloadReplayRecoveryOwnerV1,
    PayloadReplayRecoveryStatusProjectionV1, PayloadReplayRecoveryStatusV1,
    PayloadReplayRecoveryTargetV1, PAYLOAD_REPLAY_CORE_ACK_ATOMIC_WITH_CORE_V1,
    PAYLOAD_REPLAY_CORE_ACK_LEDGER_CANDIDATE_V1,
    PAYLOAD_REPLAY_EXTERNAL_RECOVERY_OWNER_CANDIDATE_V1,
    PAYLOAD_REPLAY_RECOVERY_ENDPOINT_IDENTITY_SCHEMA_V1,
    PAYLOAD_REPLAY_RECOVERY_PRODUCTION_ACTIVATION_V1,
    PAYLOAD_REPLAY_RECOVERY_STATUS_PROJECTION_CANDIDATE_V1,
    PAYLOAD_REPLAY_RECOVERY_STATUS_PROJECTION_PRODUCTION_ACTIVATION_V1,
    PAYLOAD_REPLAY_RECOVERY_STATUS_PROJECTION_SCHEMA_V1,
};
#[cfg(all(unix, feature = "candidate-recovery-socket"))]
pub use payload_recovery::{
    PayloadReplayRecoveryClientV1, PayloadReplayRecoveryDaemonV1, PayloadReplayRecoverySocketAckV1,
    PayloadReplayRecoverySocketErrorV1, PayloadReplayRecoverySocketStatusV1,
    PAYLOAD_REPLAY_RECOVERY_SOCKET_CANDIDATE_V1,
    PAYLOAD_REPLAY_RECOVERY_SOCKET_CLIENT_TRANSPORT_ERRORS_NON_FATAL_V1,
    PAYLOAD_REPLAY_RECOVERY_SOCKET_MAX_CONCURRENT_CONNECTIONS_V1,
    PAYLOAD_REPLAY_RECOVERY_SOCKET_PRODUCTION_ACTIVATION_V1,
    PAYLOAD_REPLAY_RECOVERY_SOCKET_SCHEMA_V1,
};
pub use protocol::{
    LeaseRejectCodeV1, PeerLeaseDirectionV1, PeerLeaseErrorV1, PeerLeaseScopeV1, PeerLeaseTokenV1,
    ProtocolErrorV1, MAX_FRAME_BYTES_V1, PEER_LEASE_SCHEMA_V1,
};
pub use store::PeerLeaseStoreV1;

#[cfg(unix)]
pub use unix::{
    run_daemon, ExternalPeerLeaseAuthorityV1, PeerLeaseAuthorityDaemonV1, PeerLeaseClientV1,
    UnixPeerLeaseClientV1, UnixPeerLeaseDaemonV1,
};

/// Metadata truth flags.  Every authority beyond the lease itself remains
/// deliberately disabled until a separately reviewed Core/P2P integration is
/// proven on real nodes.
pub const PEER_LEASE_UNIX_SOCKET_TRANSPORT_V1: bool = true;
pub const PEER_LEASE_APPEND_ONLY_HASH_CHAIN_V1: bool = true;
pub const PEER_LEASE_CROSS_PROCESS_FENCING_V1: bool = true;
pub const PEER_LEASE_HOST_ATTESTATION_V1: bool = false;
pub const PEER_LEASE_PRIVATE_KEY_HANDLING_V1: bool = false;
pub const PEER_LEASE_CONSENSUS_PAYLOAD_TRANSPORT_V1: bool = false;
pub const PEER_LEASE_CONSENSUS_RUNTIME_V1: bool = false;
pub const PEER_LEASE_CORE_SAFETY_AUTHORITY_V1: bool = false;
pub const PEER_LEASE_PRODUCTION_ACTIVATION_V1: bool = false;

#[cfg(test)]
mod source_truth_tests {
    #[test]
    fn activation_and_credential_boundaries_remain_false() {
        let manifest = include_str!("../Cargo.toml");
        for required_false in [
            "local_private_key_handling = false",
            "host_attestation = false",
            "consensus_runtime = false",
            "consensus_payload_transport = false",
            "core_safety_authority = false",
            "payload_replay_core_ack_atomic_with_core = false",
            "payload_replay_recovery_production_activation = false",
            "production_activation = false",
            "production_candidate = false",
        ] {
            assert!(
                manifest.contains(required_false),
                "missing truth flag: {required_false}"
            );
        }
        for required_true in [
            "payload_replay_append_only_hash_chain = true",
            "payload_replay_candidate = true",
            "payload_replay_body_store_candidate = true",
            "payload_replay_body_store_production_activation = false",
            "payload_replay_external_recovery_owner_candidate = true",
            "payload_replay_recovery_socket_candidate = true",
            "payload_replay_recovery_socket_peer_credentials = true",
            "payload_replay_recovery_socket_mac = false",
            "payload_replay_recovery_socket_production_activation = false",
            "payload_replay_recovery_socket_client_transport_errors_non_fatal = true",
            "payload_replay_recovery_socket_max_concurrent_connections = 1",
            "payload_replay_core_ack_ledger_candidate = true",
            "payload_replay_bounded_wal_replay_memory = true",
            "payload_replay_bounded_temporary_scan = true",
            "payload_replay_generation_overflow_fail_closed = true",
        ] {
            assert!(
                manifest.contains(required_true),
                "missing payload replay truth flag: {required_true}"
            );
        }
        assert!(!include_str!("lib.rs").contains(concat!("Signing", "Key")));
    }
}

#[cfg(all(test, not(unix)))]
mod unsupported_storage_tests {
    use super::*;

    #[test]
    fn non_unix_refuses_authority_storage_before_creating_paths() {
        let base = tempfile::tempdir().unwrap();
        let parent = base.path().join("not-created");
        let path = parent.join("journal");
        let result = PeerLeaseStoreV1::open(&path);
        assert!(matches!(result, Err(PeerLeaseErrorV1::Io(ref error))
            if error.kind() == std::io::ErrorKind::Unsupported));
        assert!(!parent.exists());
    }
}
