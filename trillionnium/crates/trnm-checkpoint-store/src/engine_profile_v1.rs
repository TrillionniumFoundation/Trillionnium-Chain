//! Closed record profiles for the existing checkpoint persistence engine.
//! The V2 codec functions remain the exact legacy implementation. This module
//! adds a separately enrolled TAS1 profile; it is not a second journal owner.

use super::*;
use trnm_checkpoint_types::{
    CellAdoptionFloorNamespaceV1, CellAdoptionFloorV1, CELL_ADOPTION_FLOOR_BYTES_V1,
    CELL_ADOPTION_FLOOR_MAX_REVISION_V1,
};

const FLOOR_LOG_MAGIC: &[u8; 8] = b"TRNMCAJ1";
const FLOOR_LOG_DOMAIN: &[u8] = b"trnm.cell-adoption-floor.log.v1\0";
const FLOOR_HEADER_MAGIC: &[u8; 8] = b"TRNMCAH1";
const FLOOR_HEADER_DOMAIN: &[u8] = b"trnm.cell-adoption-floor.namespace.v1\0";
const FLOOR_ANCHOR_MAGIC: &[u8; 8] = b"TRNMCAA1";
const FLOOR_ANCHOR_DOMAIN: &[u8] = b"trnm.cell-adoption-floor.anchor.v1\0";
pub(crate) const FLOOR_HEADER_BYTES: usize = 144;
const FLOOR_LOG_BYTES: usize =
    8 + 1 + 1 + 2 + 8 + 32 + 1 + 2 * CELL_ADOPTION_FLOOR_BYTES_V1 + 32 + 32;

#[derive(Debug, Clone, Eq, PartialEq)]
pub(crate) enum CheckpointValue {
    Node(Box<ExternalCheckpointV2>),
    Adoption(Box<CellAdoptionFloorV1>),
}
impl CheckpointValue {
    pub(crate) fn scope(&self) -> [u8; 32] {
        match self {
            Self::Node(v) => v.scope(),
            Self::Adoption(v) => v.scope(),
        }
    }
    pub(crate) fn node(self) -> Result<ExternalCheckpointV2, ExternalCheckpointAuthorityErrorV2> {
        match self {
            Self::Node(v) => Ok(*v),
            _ => Err(profile_error()),
        }
    }
    pub(crate) fn adoption(
        self,
    ) -> Result<CellAdoptionFloorV1, ExternalCheckpointAuthorityErrorV2> {
        match self {
            Self::Adoption(v) => Ok(*v),
            _ => Err(profile_error()),
        }
    }
}
#[derive(Debug, Clone)]
pub(crate) struct OwnerRecord {
    pub sequence: u64,
    pub scope: [u8; 32],
    pub expected: Option<CheckpointValue>,
    pub target: CheckpointValue,
    pub previous_hash: [u8; 32],
    pub record_hash: [u8; 32],
}
#[derive(Clone, Copy)]
pub(crate) struct OwnerJournalPin {
    pub count: u64,
    pub root: [u8; 32],
}
impl From<ExternalJournalCheckpointV1> for OwnerJournalPin {
    fn from(value: ExternalJournalCheckpointV1) -> Self {
        Self {
            count: value.record_count(),
            root: value.root(),
        }
    }
}
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub(crate) enum CheckpointProfile {
    NodeV2,
    Adoption(CellAdoptionFloorNamespaceV1),
}
impl CheckpointProfile {
    pub(crate) fn require_node(self) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
        if self != Self::NodeV2 {
            return Err(profile_error());
        }
        Ok(())
    }
    pub(crate) fn require_scope(
        self,
        scope: [u8; 32],
    ) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
        if scope == [0; 32] || matches!(self, Self::Adoption(ns) if ns.scope() != scope) {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
                "checkpoint scope outside enrolled namespace",
            ));
        }
        Ok(())
    }
    pub(crate) fn suffixes(self) -> (&'static str, &'static str) {
        match self {
            Self::NodeV2 => ("lock-v2", "head-v2"),
            Self::Adoption(_) => ("lock-cell-adoption-v1", "head-cell-adoption-v1"),
        }
    }
    pub(crate) fn record_bytes(self) -> usize {
        match self {
            Self::NodeV2 => LOG_RECORD_BYTES_V2,
            Self::Adoption(_) => FLOOR_LOG_BYTES,
        }
    }
    pub(crate) fn prefix(self) -> Vec<u8> {
        match self {
            Self::NodeV2 => Vec::new(),
            Self::Adoption(ns) => {
                let mut bytes = vec![0; FLOOR_HEADER_BYTES];
                bytes[..8].copy_from_slice(FLOOR_HEADER_MAGIC);
                bytes[8] = 1;
                bytes[16..48].copy_from_slice(&ns.scope());
                bytes[48..112].copy_from_slice(&ns.policy_digest());
                let hash = domain_hash(FLOOR_HEADER_DOMAIN, &bytes[..112]);
                bytes[112..].copy_from_slice(&hash);
                bytes
            }
        }
    }
    pub(crate) fn prefix_len(self) -> usize {
        match self {
            Self::NodeV2 => 0,
            Self::Adoption(_) => FLOOR_HEADER_BYTES,
        }
    }
    pub(crate) fn initial_hash(self) -> [u8; 32] {
        match self {
            Self::NodeV2 => [0; 32],
            Self::Adoption(_) => self.prefix()[112..]
                .try_into()
                .expect("fixed namespace checksum"),
        }
    }
    pub(crate) fn length(self, count: u64) -> Result<u64, ExternalCheckpointAuthorityErrorV2> {
        if matches!(self, Self::Adoption(_)) && count > CELL_ADOPTION_FLOOR_MAX_REVISION_V1 + 1 {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidLog(
                "adoption journal capacity",
            ));
        }
        count
            .checked_mul(self.record_bytes() as u64)
            .and_then(|n| n.checked_add(self.prefix_len() as u64))
            .ok_or(ExternalCheckpointAuthorityErrorV2::InvalidLog(
                "checkpoint journal length overflow",
            ))
    }
    pub(crate) fn validate_shape(
        self,
        expected: Option<&CheckpointValue>,
        target: &CheckpointValue,
    ) -> bool {
        match (self, expected, target) {
            (Self::NodeV2, None, CheckpointValue::Node(target)) => {
                valid_successor_shape_v2(None, target)
            }
            (Self::NodeV2, Some(CheckpointValue::Node(before)), CheckpointValue::Node(target)) => {
                valid_successor_shape_v2(Some(before), target)
            }
            (Self::Adoption(ns), None, CheckpointValue::Adoption(target)) => {
                target.namespace() == ns && target.is_initial()
            }
            (
                Self::Adoption(ns),
                Some(CheckpointValue::Adoption(before)),
                CheckpointValue::Adoption(target),
            ) => {
                target.namespace() == ns
                    && before.namespace() == ns
                    && target.validate_successor_of(**before).is_ok()
            }
            _ => false,
        }
    }

    pub(crate) fn digest_record(
        self,
        record: &OwnerRecord,
    ) -> Result<[u8; 32], ExternalCheckpointAuthorityErrorV2> {
        match self {
            Self::NodeV2 => {
                let old = node_record(record)?;
                Ok(digest_record_v2(
                    old.sequence,
                    old.scope,
                    old.expected,
                    old.target,
                    old.previous_hash,
                ))
            }
            Self::Adoption(_) => {
                let body = self.encode_record(record)?;
                // Header flags/reserved bytes have their one canonical value.
                Ok(domain_hash(FLOOR_LOG_DOMAIN, &body[..FLOOR_LOG_BYTES - 32]))
            }
        }
    }
    pub(crate) fn encode_record(
        self,
        record: &OwnerRecord,
    ) -> Result<Vec<u8>, ExternalCheckpointAuthorityErrorV2> {
        if self == Self::NodeV2 {
            return Ok(encode_log_record_v2(node_record(record)?).to_vec());
        }
        let mut bytes = vec![0; FLOOR_LOG_BYTES];
        bytes[..8].copy_from_slice(FLOOR_LOG_MAGIC);
        bytes[8] = 1;
        bytes[9] = OP_COMPARE_AND_ADVANCE_V2;
        bytes[12..20].copy_from_slice(&record.sequence.to_be_bytes());
        bytes[20..52].copy_from_slice(&record.scope);
        if let Some(value) = &record.expected {
            let CheckpointValue::Adoption(value) = value else {
                return Err(profile_error());
            };
            bytes[52] = 1;
            bytes[53..53 + CELL_ADOPTION_FLOOR_BYTES_V1].copy_from_slice(&value.encode_canonical());
        }
        let CheckpointValue::Adoption(target) = &record.target else {
            return Err(profile_error());
        };
        let start = 53 + CELL_ADOPTION_FLOOR_BYTES_V1;
        bytes[start..start + CELL_ADOPTION_FLOOR_BYTES_V1]
            .copy_from_slice(&target.encode_canonical());
        let start = start + CELL_ADOPTION_FLOOR_BYTES_V1;
        bytes[start..start + 32].copy_from_slice(&record.previous_hash);
        bytes[start + 32..].copy_from_slice(&record.record_hash);
        Ok(bytes)
    }
    pub(crate) fn decode_record(
        self,
        bytes: &[u8],
    ) -> Result<OwnerRecord, ExternalCheckpointAuthorityErrorV2> {
        if self == Self::NodeV2 {
            let old = decode_log_record_v2(bytes)?;
            return Ok(OwnerRecord {
                sequence: old.sequence,
                scope: old.scope,
                expected: old.expected.map(|v| CheckpointValue::Node(Box::new(v))),
                target: CheckpointValue::Node(Box::new(old.target)),
                previous_hash: old.previous_hash,
                record_hash: old.record_hash,
            });
        }
        if bytes.len() != FLOOR_LOG_BYTES
            || &bytes[..8] != FLOOR_LOG_MAGIC
            || bytes[8] != 1
            || bytes[9] != OP_COMPARE_AND_ADVANCE_V2
            || bytes[10..12] != [0; 2]
        {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidLog(
                "adoption record header",
            ));
        }
        let target_start = 53 + CELL_ADOPTION_FLOOR_BYTES_V1;
        let previous_start = target_start + CELL_ADOPTION_FLOOR_BYTES_V1;
        let decode = |part: &[u8]| {
            CellAdoptionFloorV1::decode_canonical_exact(part)
                .map(|v| CheckpointValue::Adoption(Box::new(v)))
                .map_err(|_| {
                    ExternalCheckpointAuthorityErrorV2::InvalidLog("adoption floor carrier")
                })
        };
        let expected = match bytes[52] {
            0 if bytes[53..target_start].iter().all(|b| *b == 0) => None,
            1 => Some(decode(&bytes[53..target_start])?),
            _ => {
                return Err(ExternalCheckpointAuthorityErrorV2::InvalidLog(
                    "adoption expected marker",
                ))
            }
        };
        Ok(OwnerRecord {
            sequence: u64::from_be_bytes(bytes[12..20].try_into().expect("fixed sequence")),
            scope: bytes[20..52].try_into().expect("fixed scope"),
            expected,
            target: decode(&bytes[target_start..previous_start])?,
            previous_hash: bytes[previous_start..previous_start + 32]
                .try_into()
                .expect("fixed predecessor"),
            record_hash: bytes[previous_start + 32..]
                .try_into()
                .expect("fixed record hash"),
        })
    }

    pub(crate) fn encode_anchor(self, count: u64, root: [u8; 32]) -> [u8; ANCHOR_BYTES_V2] {
        if self == Self::NodeV2 {
            return encode_anchor_v2(count, root);
        }
        let mut bytes = [0; ANCHOR_BYTES_V2];
        bytes[..8].copy_from_slice(FLOOR_ANCHOR_MAGIC);
        bytes[8] = 1;
        bytes[12..20].copy_from_slice(&count.to_be_bytes());
        bytes[20..52].copy_from_slice(&root);
        let checksum = domain_hash(FLOOR_ANCHOR_DOMAIN, &bytes[..52]);
        bytes[52..].copy_from_slice(&checksum);
        bytes
    }
    pub(crate) fn decode_anchor(
        self,
        bytes: &[u8],
    ) -> Result<(u64, [u8; 32]), ExternalCheckpointAuthorityErrorV2> {
        if self == Self::NodeV2 {
            return decode_anchor_v2(bytes);
        }
        if bytes.len() != ANCHOR_BYTES_V2
            || &bytes[..8] != FLOOR_ANCHOR_MAGIC
            || bytes[8] != 1
            || bytes[9..12] != [0; 3]
            || bytes[52..] != domain_hash(FLOOR_ANCHOR_DOMAIN, &bytes[..52])
        {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidLog(
                "adoption journal head",
            ));
        }
        let count = u64::from_be_bytes(bytes[12..20].try_into().expect("fixed count"));
        let root = bytes[20..52].try_into().expect("fixed root");
        self.length(count)?;
        if root == [0; 32] || (count == 0 && root != self.initial_hash()) {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidLog(
                "adoption head namespace",
            ));
        }
        Ok((count, root))
    }
}

fn node_record(record: &OwnerRecord) -> Result<LogRecordV2, ExternalCheckpointAuthorityErrorV2> {
    let target = match &record.target {
        CheckpointValue::Node(v) => **v,
        _ => return Err(profile_error()),
    };
    let expected = match &record.expected {
        Some(CheckpointValue::Node(v)) => Some(**v),
        None => None,
        _ => return Err(profile_error()),
    };
    Ok(LogRecordV2 {
        sequence: record.sequence,
        scope: record.scope,
        expected,
        target,
        previous_hash: record.previous_hash,
        record_hash: record.record_hash,
    })
}
fn profile_error() -> ExternalCheckpointAuthorityErrorV2 {
    ExternalCheckpointAuthorityErrorV2::InvalidConfig("checkpoint record profile mismatch")
}
pub(crate) fn domain_hash(domain: &[u8], bytes: &[u8]) -> [u8; 32] {
    let mut hash = Sha256::new();
    hash.update(domain);
    hash.update((bytes.len() as u64).to_be_bytes());
    hash.update(bytes);
    hash.finalize().into()
}
