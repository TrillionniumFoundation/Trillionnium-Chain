//! Exact TAS1 adoption recovery floors, separate from whole-node V2 checkpoints.
//! Canonical decoding is integrity/shape checking, not provenance or authority.

use sha2::{Digest, Sha256, Sha512};
use std::{error::Error, fmt};

pub const CELL_ADOPTION_FLOOR_BYTES_V1: usize = 288;
pub const CELL_ADOPTION_FLOOR_MAX_REVISION_V1: u64 = 1024;
const MAGIC: &[u8; 8] = b"TRNMCAF1";
const DOMAIN: &[u8] = b"trnm.cell-adoption-floor.record.v1\0";

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct CellAdoptionFloorDecodeErrorV1(pub &'static str);

impl fmt::Display for CellAdoptionFloorDecodeErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "cell adoption floor: {}", self.0)
    }
}
impl Error for CellAdoptionFloorDecodeErrorV1 {}

type Result<T> = std::result::Result<T, CellAdoptionFloorDecodeErrorV1>;

/// Independently configured owner scope and complete immutable TCA1 policy.
/// A namespace is not a peer credential; private service access remains required.
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct CellAdoptionFloorNamespaceV1 {
    scope: [u8; 32],
    policy: [u8; 64],
}

impl CellAdoptionFloorNamespaceV1 {
    pub fn new(scope: [u8; 32], policy: [u8; 64]) -> Result<Self> {
        if scope == [0; 32] || policy == [0; 64] {
            return Err(CellAdoptionFloorDecodeErrorV1("zero namespace identity"));
        }
        Ok(Self { scope, policy })
    }
    pub const fn scope(self) -> [u8; 32] {
        self.scope
    }
    pub const fn policy_digest(self) -> [u8; 64] {
        self.policy
    }
}

/// An exact TAS1 snapshot carried without invented whole-node checkpoint roots.
///
/// This records a trusted local owner's observation. It does not prove a local
/// SQLite COMMIT, validate the underlying decision history, authorize inference
/// or payment, or establish independent custody by itself.
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct CellAdoptionFloorV1 {
    namespace: CellAdoptionFloorNamespaceV1,
    revision: u64,
    selected: Option<[u8; 64]>,
    history: [u8; 64],
}

impl CellAdoptionFloorV1 {
    /// Import the existing canonical TAS1 bytes exactly; no alternate encoding.
    pub fn from_tas1(namespace: CellAdoptionFloorNamespaceV1, bytes: &[u8]) -> Result<Self> {
        if !matches!(bytes.len(), 141 | 205) || &bytes[..4] != b"TAS1" {
            return Err(CellAdoptionFloorDecodeErrorV1("TAS1 length or magic"));
        }
        let policy: [u8; 64] = bytes[4..68].try_into().expect("fixed policy");
        let revision = u64::from_be_bytes(bytes[68..76].try_into().expect("fixed revision"));
        let (selected, history_start) = match bytes[76] {
            0 if bytes.len() == 141 => (None, 77),
            1 if bytes.len() == 205 => (
                Some(bytes[77..141].try_into().expect("fixed selected root")),
                141,
            ),
            _ => return Err(CellAdoptionFloorDecodeErrorV1("TAS1 selected marker")),
        };
        let value = Self {
            namespace,
            revision,
            selected,
            history: bytes[history_start..].try_into().expect("fixed history"),
        };
        if policy != namespace.policy {
            return Err(CellAdoptionFloorDecodeErrorV1("TAS1 policy mismatch"));
        }
        value.validate()?;
        Ok(value)
    }

    pub const fn namespace(self) -> CellAdoptionFloorNamespaceV1 {
        self.namespace
    }
    pub const fn scope(self) -> [u8; 32] {
        self.namespace.scope
    }
    pub const fn policy_digest(self) -> [u8; 64] {
        self.namespace.policy
    }
    pub const fn revision(self) -> u64 {
        self.revision
    }
    pub const fn selected(self) -> Option<[u8; 64]> {
        self.selected
    }
    pub const fn history_digest(self) -> [u8; 64] {
        self.history
    }

    pub fn encode_tas1(self) -> Vec<u8> {
        let mut bytes = b"TAS1".to_vec();
        bytes.extend(self.namespace.policy);
        bytes.extend(self.revision.to_be_bytes());
        bytes.push(u8::from(self.selected.is_some()));
        if let Some(selected) = self.selected {
            bytes.extend(selected);
        }
        bytes.extend(self.history);
        bytes
    }

    /// Checks only the monotonic CAS shape. The protected TCA1 caller must audit
    /// the real receipt and its before/after history before asking for this CAS.
    pub fn validate_successor_of(self, before: Self) -> Result<()> {
        if self.namespace != before.namespace
            || before.revision.checked_add(1) != Some(self.revision)
            || self.history == before.history
        {
            return Err(CellAdoptionFloorDecodeErrorV1(
                "not an exact namespace successor",
            ));
        }
        Ok(())
    }

    /// Exact existing TCA1 genesis shape, for explicit enrollment only.
    pub fn is_initial(self) -> bool {
        let mut hash = Sha512::new();
        hash.update(b"TRNM/Cell/LocalAdoptionInitial/v1\0");
        hash.update(self.namespace.policy);
        self.revision == 0
            && self.selected.is_none()
            && self.history == <[u8; 64]>::from(hash.finalize())
    }

    pub fn encode_canonical(self) -> [u8; CELL_ADOPTION_FLOOR_BYTES_V1] {
        let mut bytes = [0; CELL_ADOPTION_FLOOR_BYTES_V1];
        bytes[..8].copy_from_slice(MAGIC);
        bytes[8] = 1;
        bytes[16..48].copy_from_slice(&self.namespace.scope);
        bytes[48..112].copy_from_slice(&self.namespace.policy);
        bytes[112..120].copy_from_slice(&self.revision.to_be_bytes());
        if let Some(selected) = self.selected {
            bytes[120] = 1;
            bytes[128..192].copy_from_slice(&selected);
        }
        bytes[192..256].copy_from_slice(&self.history);
        let checksum = checksum(&bytes[..256]);
        bytes[256..].copy_from_slice(&checksum);
        bytes
    }

    pub fn decode_canonical_exact(bytes: &[u8]) -> Result<Self> {
        if bytes.len() != CELL_ADOPTION_FLOOR_BYTES_V1
            || &bytes[..8] != MAGIC
            || bytes[8] != 1
            || bytes[9..16] != [0; 7]
            || bytes[121..128] != [0; 7]
            || bytes[256..] != checksum(&bytes[..256])
        {
            return Err(CellAdoptionFloorDecodeErrorV1("carrier encoding"));
        }
        let namespace = CellAdoptionFloorNamespaceV1::new(
            bytes[16..48].try_into().expect("fixed scope"),
            bytes[48..112].try_into().expect("fixed policy"),
        )?;
        let selected = match bytes[120] {
            0 if bytes[128..192] == [0; 64] => None,
            1 => Some(bytes[128..192].try_into().expect("fixed selected root")),
            _ => return Err(CellAdoptionFloorDecodeErrorV1("carrier selected marker")),
        };
        let value = Self {
            namespace,
            revision: u64::from_be_bytes(bytes[112..120].try_into().expect("fixed revision")),
            selected,
            history: bytes[192..256].try_into().expect("fixed history"),
        };
        value.validate()?;
        Ok(value)
    }

    fn validate(self) -> Result<()> {
        if self.revision > CELL_ADOPTION_FLOOR_MAX_REVISION_V1
            || self.history == [0; 64]
            || self.selected == Some([0; 64])
        {
            return Err(CellAdoptionFloorDecodeErrorV1("TAS1 fields"));
        }
        Ok(())
    }
}

fn checksum(bytes: &[u8]) -> [u8; 32] {
    let mut hash = Sha256::new();
    hash.update(DOMAIN);
    hash.update(bytes);
    hash.finalize().into()
}

#[cfg(test)]
mod tests {
    use super::*;
    fn snapshot(selected: Option<[u8; 64]>) -> Vec<u8> {
        let mut bytes = b"TAS1".to_vec();
        bytes.extend([7; 64]);
        bytes.extend(3u64.to_be_bytes());
        bytes.push(u8::from(selected.is_some()));
        if let Some(value) = selected {
            bytes.extend(value);
        }
        bytes.extend([9; 64]);
        bytes
    }
    #[test]
    fn tas1_exact_roundtrip_both_option_shapes() {
        let ns = CellAdoptionFloorNamespaceV1::new([5; 32], [7; 64]).unwrap();
        for selected in [None, Some([8; 64])] {
            let wire = snapshot(selected);
            let floor = CellAdoptionFloorV1::from_tas1(ns, &wire).unwrap();
            assert_eq!(floor.encode_tas1(), wire);
            assert_eq!(floor.selected(), selected);
            assert_eq!(floor.revision(), 3);
            assert_eq!(
                CellAdoptionFloorV1::decode_canonical_exact(&floor.encode_canonical()).unwrap(),
                floor
            );
        }
    }
    #[test]
    fn carrier_refuses_trailing_bytes_reserved_flags_and_namespace_substitution() {
        let ns = CellAdoptionFloorNamespaceV1::new([5; 32], [7; 64]).unwrap();
        let floor = CellAdoptionFloorV1::from_tas1(ns, &snapshot(None)).unwrap();
        let wire = floor.encode_canonical();
        for offset in [8, 9, 120, 121, 128, 192, 256] {
            let mut altered = wire;
            altered[offset] ^= 1;
            assert!(CellAdoptionFloorV1::decode_canonical_exact(&altered).is_err());
        }
        let mut trailing = wire.to_vec();
        trailing.push(0);
        assert!(CellAdoptionFloorV1::decode_canonical_exact(&trailing).is_err());
        assert!(CellAdoptionFloorV1::from_tas1(
            CellAdoptionFloorNamespaceV1::new([5; 32], [6; 64]).unwrap(),
            &snapshot(None)
        )
        .is_err());
    }
}
