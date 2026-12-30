//! TAS1 recovery floors through the existing checkpoint Unix persistence owner.
//! New namespace, codec and recovery pin; no whole-node V2 field is repurposed.
//! Private configured scope access is a trust assumption, not model-use authority.

use super::*;
mod pin_file;
#[cfg(test)]
mod tests;
use engine_profile_v1::domain_hash;
pub use pin_file::{
    read_cell_adoption_journal_checkpoint_v1, write_new_cell_adoption_journal_checkpoint_v1,
};
pub use trnm_checkpoint_types::{
    CellAdoptionFloorNamespaceV1, CellAdoptionFloorV1, CELL_ADOPTION_FLOOR_BYTES_V1,
};

const REQUEST: &[u8; 4] = b"CF1R";
const RESPONSE: &[u8; 4] = b"CF1S";
const PIN_MAGIC: &[u8; 8] = b"TRNMCFX1";
const PIN_DOMAIN: &[u8] = b"trnm.cell-adoption-floor.journal-export.v1\0";
pub const CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1: usize = 180;
const OP_PIN: u8 = 3;
const STATUS_PIN: u8 = 8;

/// Full journal pin including the explicitly enrolled scope and policy.
/// It must be retained outside the custodian journal's own rollback domain.
/// A same-host test directory or a decoded checksum supplies no such independence.
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub struct CellAdoptionJournalCheckpointV1 {
    namespace: CellAdoptionFloorNamespaceV1,
    count: u64,
    root: [u8; 32],
}
impl CellAdoptionJournalCheckpointV1 {
    pub const fn namespace(self) -> CellAdoptionFloorNamespaceV1 {
        self.namespace
    }
    pub const fn record_count(self) -> u64 {
        self.count
    }
    pub const fn root(self) -> [u8; 32] {
        self.root
    }
    pub fn encode_canonical(self) -> [u8; CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1] {
        let mut out = [0; CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1];
        out[..8].copy_from_slice(PIN_MAGIC);
        out[8] = 1;
        out[12..20].copy_from_slice(&self.count.to_be_bytes());
        out[20..52].copy_from_slice(&self.root);
        out[52..84].copy_from_slice(&self.namespace.scope());
        out[84..148].copy_from_slice(&self.namespace.policy_digest());
        let checksum = domain_hash(PIN_DOMAIN, &out[..148]);
        out[148..].copy_from_slice(&checksum);
        out
    }
    pub fn decode_canonical_exact(
        bytes: &[u8],
    ) -> Result<Self, ExternalCheckpointAuthorityErrorV2> {
        if bytes.len() != CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1
            || &bytes[..8] != PIN_MAGIC
            || bytes[8] != 1
            || bytes[9..12] != [0; 3]
            || bytes[148..] != domain_hash(PIN_DOMAIN, &bytes[..148])
        {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
                "adoption journal pin encoding",
            ));
        }
        let namespace = CellAdoptionFloorNamespaceV1::new(
            bytes[52..84].try_into().expect("fixed scope"),
            bytes[84..148].try_into().expect("fixed policy"),
        )
        .map_err(|_| {
            ExternalCheckpointAuthorityErrorV2::InvalidConfig("adoption journal pin namespace")
        })?;
        let value = Self {
            namespace,
            count: u64::from_be_bytes(bytes[12..20].try_into().expect("fixed count")),
            root: bytes[20..52].try_into().expect("fixed root"),
        };
        let profile = CheckpointProfile::Adoption(namespace);
        profile.length(value.count)?;
        if value.root == [0; 32] || (value.count == 0 && value.root != profile.initial_hash()) {
            return Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
                "adoption journal pin shape",
            ));
        }
        Ok(value)
    }
}

/// Typed facade over the same descriptor/lease/fsync/replay engine as V2.
/// A service owns exactly one configured adoption namespace.
pub struct CellAdoptionFloorAuthorityV1 {
    inner: ExternalCheckpointAuthorityV2,
    namespace: CellAdoptionFloorNamespaceV1,
}
impl CellAdoptionFloorAuthorityV1 {
    /// Explicit first provisioning only. Never call after missing recovery data.
    /// This provisions a namespace, not a floor; initial TAS1 enrollment is a
    /// separate explicit compare(None, exact real TCA1 genesis) operation.
    pub fn register_new(
        log: impl AsRef<Path>,
        namespace: CellAdoptionFloorNamespaceV1,
    ) -> Result<Self, ExternalCheckpointAuthorityErrorV2> {
        let inner = ExternalCheckpointAuthorityV2::open_profile(
            log.as_ref(),
            AuthorityOpenModeV2::RegisterNew,
            CheckpointProfile::Adoption(namespace),
        )?;
        Ok(Self { inner, namespace })
    }
    /// Exact independently retained full-journal pin; no repair/reseed fallback.
    pub fn reopen(
        log: impl AsRef<Path>,
        pin: CellAdoptionJournalCheckpointV1,
    ) -> Result<Self, ExternalCheckpointAuthorityErrorV2> {
        let inner = ExternalCheckpointAuthorityV2::open_profile(
            log.as_ref(),
            AuthorityOpenModeV2::ExistingPinned(OwnerJournalPin {
                count: pin.count,
                root: pin.root,
            }),
            CheckpointProfile::Adoption(pin.namespace),
        )?;
        Ok(Self {
            inner,
            namespace: pin.namespace,
        })
    }
    pub const fn namespace(&self) -> CellAdoptionFloorNamespaceV1 {
        self.namespace
    }
    pub fn load_checked(
        &self,
    ) -> Result<Option<CellAdoptionFloorV1>, ExternalCheckpointAuthorityErrorV2> {
        self.inner
            .load_value_checked(self.namespace.scope())?
            .map(CheckpointValue::adoption)
            .transpose()
    }
    pub fn compare_and_advance_checked(
        &mut self,
        expected: Option<CellAdoptionFloorV1>,
        target: CellAdoptionFloorV1,
    ) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
        self.inner.compare_value_checked(
            expected.map(|v| CheckpointValue::Adoption(Box::new(v))),
            CheckpointValue::Adoption(Box::new(target)),
        )
    }
    pub fn journal_checkpoint(
        &self,
    ) -> Result<CellAdoptionJournalCheckpointV1, ExternalCheckpointAuthorityErrorV2> {
        let pin = self.inner.journal_pin_checked()?;
        Ok(CellAdoptionJournalCheckpointV1 {
            namespace: self.namespace,
            count: pin.count,
            root: pin.root,
        })
    }
    pub fn serve_unix(
        self,
        socket: impl AsRef<Path>,
    ) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
        self.inner.serve_unix(socket)
    }
}

/// Concrete fresh-connection client. It shares framing/timeouts with the V2
/// client but can neither read nor mutate a V2 owner through this protocol.
#[derive(Clone, Debug)]
pub struct UnixCellAdoptionFloorStoreV1 {
    transport: UnixExternalCheckpointStoreV2,
}
impl UnixCellAdoptionFloorStoreV1 {
    pub fn new(path: impl AsRef<Path>) -> Result<Self, ExternalCheckpointAuthorityErrorV2> {
        Ok(Self {
            transport: UnixExternalCheckpointStoreV2::new(path)?,
        })
    }
    pub fn with_timeout(mut self, timeout: Duration) -> Self {
        self.transport = self.transport.with_timeout(timeout);
        self
    }
    pub fn socket_path(&self) -> &Path {
        self.transport.socket_path()
    }
    pub fn load_checked(
        &self,
        namespace: CellAdoptionFloorNamespaceV1,
    ) -> Result<Option<CellAdoptionFloorV1>, ExternalCheckpointAuthorityErrorV2> {
        let response = self.exchange(Request::Load(namespace))?;
        match response {
            Response::Value(value) if value.namespace() == namespace => Ok(Some(value)),
            Response::None => Ok(None),
            other => Err(response_error(other)),
        }
    }
    pub fn compare_and_advance_checked(
        &self,
        expected: Option<CellAdoptionFloorV1>,
        target: CellAdoptionFloorV1,
    ) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
        match self.exchange(Request::Compare(Box::new((expected, target))))? {
            Response::Status(STATUS_APPLIED_V2) => Ok(()),
            other => Err(response_error(other)),
        }
    }
    pub fn journal_checkpoint(
        &self,
    ) -> Result<CellAdoptionJournalCheckpointV1, ExternalCheckpointAuthorityErrorV2> {
        match self.exchange(Request::Pin)? {
            Response::Pin(pin) => Ok(pin),
            other => Err(response_error(other)),
        }
    }
    fn exchange(&self, request: Request) -> Result<Response, ExternalCheckpointAuthorityErrorV2> {
        decode_response(&self.transport.exchange_frame_v2(&encode_request(request))?)
    }
}

enum Request {
    Load(CellAdoptionFloorNamespaceV1),
    Compare(Box<(Option<CellAdoptionFloorV1>, CellAdoptionFloorV1)>),
    Pin,
}
enum Response {
    Value(CellAdoptionFloorV1),
    None,
    Pin(CellAdoptionJournalCheckpointV1),
    Status(u8),
}
fn namespace_bytes(ns: CellAdoptionFloorNamespaceV1, out: &mut Vec<u8>) {
    out.extend(ns.scope());
    out.extend(ns.policy_digest());
}
fn decode_namespace(
    bytes: &[u8],
) -> Result<CellAdoptionFloorNamespaceV1, ExternalCheckpointAuthorityErrorV2> {
    if bytes.len() != 96 {
        return Err(ExternalCheckpointAuthorityErrorV2::Protocol(
            "adoption namespace length",
        ));
    }
    CellAdoptionFloorNamespaceV1::new(
        bytes[..32].try_into().expect("fixed scope"),
        bytes[32..].try_into().expect("fixed policy"),
    )
    .map_err(|_| ExternalCheckpointAuthorityErrorV2::Protocol("adoption namespace"))
}
fn header(magic: &[u8; 4], op: u8) -> Vec<u8> {
    let mut out = magic.to_vec();
    out.extend([1, op, 0, 0]);
    out
}
fn encode_request(request: Request) -> Vec<u8> {
    match request {
        Request::Pin => header(REQUEST, OP_PIN),
        Request::Load(ns) => {
            let mut out = header(REQUEST, OP_LOAD_V2);
            namespace_bytes(ns, &mut out);
            out
        }
        Request::Compare(pair) => {
            let (expected, target) = *pair;
            let mut out = header(REQUEST, OP_COMPARE_AND_ADVANCE_V2);
            out[6] = u8::from(expected.is_some());
            namespace_bytes(target.namespace(), &mut out);
            if let Some(value) = expected {
                out.extend(value.encode_canonical());
            }
            out.extend(target.encode_canonical());
            out
        }
    }
}
fn decode_request(bytes: &[u8]) -> Result<Request, ExternalCheckpointAuthorityErrorV2> {
    let invalid = || ExternalCheckpointAuthorityErrorV2::Protocol("adoption request encoding");
    if bytes.len() < 8 || &bytes[..4] != REQUEST || bytes[4] != 1 || bytes[7] != 0 {
        return Err(invalid());
    }
    if bytes[5] == OP_PIN && bytes.len() == 8 && bytes[6] == 0 {
        return Ok(Request::Pin);
    }
    if bytes.len() < 104 {
        return Err(invalid());
    }
    let ns = decode_namespace(&bytes[8..104])?;
    match bytes[5] {
        OP_LOAD_V2 if bytes.len() == 104 && bytes[6] == 0 => Ok(Request::Load(ns)),
        OP_COMPARE_AND_ADVANCE_V2
            if bytes[6] <= 1
                && bytes.len()
                    == 104 + (1 + usize::from(bytes[6])) * CELL_ADOPTION_FLOOR_BYTES_V1 =>
        {
            let decode =
                |b: &[u8]| CellAdoptionFloorV1::decode_canonical_exact(b).map_err(|_| invalid());
            let (expected, start) = if bytes[6] == 1 {
                (
                    Some(decode(&bytes[104..104 + CELL_ADOPTION_FLOOR_BYTES_V1])?),
                    104 + CELL_ADOPTION_FLOOR_BYTES_V1,
                )
            } else {
                (None, 104)
            };
            let target = decode(&bytes[start..])?;
            if target.namespace() != ns || expected.is_some_and(|v| v.namespace() != ns) {
                return Err(invalid());
            }
            Ok(Request::Compare(Box::new((expected, target))))
        }
        _ => Err(invalid()),
    }
}
fn encode_response(response: Response) -> Vec<u8> {
    match response {
        Response::Value(value) => {
            let mut out = header(RESPONSE, STATUS_VALUE_V2);
            out.extend(value.encode_canonical());
            out
        }
        Response::None => header(RESPONSE, STATUS_NONE_V2),
        Response::Pin(pin) => {
            let mut out = header(RESPONSE, STATUS_PIN);
            out.extend(pin.encode_canonical());
            out
        }
        Response::Status(status) => header(RESPONSE, status),
    }
}
fn decode_response(bytes: &[u8]) -> Result<Response, ExternalCheckpointAuthorityErrorV2> {
    let invalid = || ExternalCheckpointAuthorityErrorV2::Protocol("adoption response encoding");
    if bytes.len() < 8 || &bytes[..4] != RESPONSE || bytes[4] != 1 || bytes[6..8] != [0; 2] {
        return Err(invalid());
    }
    match bytes[5] {
        STATUS_VALUE_V2 => Ok(Response::Value(
            CellAdoptionFloorV1::decode_canonical_exact(&bytes[8..]).map_err(|_| invalid())?,
        )),
        STATUS_PIN => Ok(Response::Pin(
            CellAdoptionJournalCheckpointV1::decode_canonical_exact(&bytes[8..])
                .map_err(|_| invalid())?,
        )),
        STATUS_NONE_V2 if bytes.len() == 8 => Ok(Response::None),
        status @ STATUS_APPLIED_V2..=STATUS_PROTOCOL_V2 if bytes.len() == 8 => {
            Ok(Response::Status(status))
        }
        _ => Err(invalid()),
    }
}
fn response_error(response: Response) -> ExternalCheckpointAuthorityErrorV2 {
    match response {
        Response::Status(STATUS_COMPARE_FAILED_V2) => {
            ExternalCheckpointAuthorityErrorV2::CompareFailed
        }
        Response::Status(STATUS_INVALID_STATE_V2) => {
            ExternalCheckpointAuthorityErrorV2::InvalidLog("remote adoption journal rejected")
        }
        Response::Status(STATUS_UNAVAILABLE_V2) => ExternalCheckpointAuthorityErrorV2::Unavailable,
        _ => ExternalCheckpointAuthorityErrorV2::Protocol("unexpected adoption response"),
    }
}

pub(crate) fn handle_connection(
    owner: &mut ExternalCheckpointAuthorityV2,
    mut stream: UnixStream,
    frame: &[u8],
    namespace: CellAdoptionFloorNamespaceV1,
) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
    let request = match decode_request(frame) {
        Ok(value) => value,
        Err(error) => {
            write_frame_v2(
                &mut stream,
                &encode_response(Response::Status(STATUS_PROTOCOL_V2)),
            )?;
            return Err(error);
        }
    };
    let result = match request {
        Request::Pin => owner.journal_pin_checked().map(|pin| {
            Response::Pin(CellAdoptionJournalCheckpointV1 {
                namespace,
                count: pin.count,
                root: pin.root,
            })
        }),
        Request::Load(ns) if ns == namespace => owner
            .load_value_checked(ns.scope())
            .and_then(|v| v.map(CheckpointValue::adoption).transpose())
            .map(|v| v.map_or(Response::None, Response::Value)),
        Request::Compare(pair) if pair.1.namespace() == namespace => {
            let (expected, target) = *pair;
            owner
                .compare_value_checked(
                    expected.map(|v| CheckpointValue::Adoption(Box::new(v))),
                    CheckpointValue::Adoption(Box::new(target)),
                )
                .map(|()| Response::Status(STATUS_APPLIED_V2))
        }
        _ => Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
            "adoption namespace not enrolled here",
        )),
    };
    match result {
        Ok(response) => write_frame_v2(&mut stream, &encode_response(response)),
        Err(ExternalCheckpointAuthorityErrorV2::CompareFailed) => write_frame_v2(
            &mut stream,
            &encode_response(Response::Status(STATUS_COMPARE_FAILED_V2)),
        ),
        Err(error) => {
            let integrity = matches!(error, ExternalCheckpointAuthorityErrorV2::InvalidLog(_));
            let status = if matches!(
                error,
                ExternalCheckpointAuthorityErrorV2::Io { .. }
                    | ExternalCheckpointAuthorityErrorV2::Unavailable
            ) {
                STATUS_UNAVAILABLE_V2
            } else {
                STATUS_INVALID_STATE_V2
            };
            let written = write_frame_v2(&mut stream, &encode_response(Response::Status(status)));
            if integrity {
                owner.poisoned = true;
                written?;
                Err(error)
            } else {
                written
            }
        }
    }
}
