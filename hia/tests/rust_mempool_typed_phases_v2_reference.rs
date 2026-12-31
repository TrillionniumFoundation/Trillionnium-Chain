//! Same public-API observer linked separately to default and ordinary native Cargo builds.
//! Every adapter getter appends to mutable callback state, including short circuits.
use std::cell::{Cell, RefCell};
use std::io::{self, BufRead};
use trnm_mempool::{
    AdmissionReject, CanonicalSignerId, CanonicalTxDigest, IngressClass, ResourceLimits,
    SignedAdmissionHooks, SignedEnvelopeMetadata, SignedEnvelopeView, TypedAdmissionGate,
    TypedAdmitOutcome,
};

fn word(raw: &[u8], pos: usize) -> u64 {
    u64::from_le_bytes(raw[pos..pos + 8].try_into().unwrap())
}

fn decode(raw: &str) -> Vec<u8> {
    assert_eq!(raw.len() % 2, 0);
    raw.as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let digit = |x: u8| match x {
                b'0'..=b'9' => x - b'0',
                b'a'..=b'f' => x - b'a' + 10,
                _ => panic!("noncanonical test input"),
            };
            digit(pair[0]) * 16 + digit(pair[1])
        })
        .collect()
}

fn hex(raw: &[u8]) -> String {
    raw.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn status(error: AdmissionReject) -> u32 {
    match error {
        AdmissionReject::CanonicalValidationUnavailable => 3,
        AdmissionReject::CanonicalValidationFailed => 4,
        AdmissionReject::CanonicalDigestChanged => 5,
        AdmissionReject::ZeroDigest => 6,
        AdmissionReject::SignerIdentityUnavailable => 7,
        AdmissionReject::ZeroSignerId => 8,
        AdmissionReject::EmptyBody => 9,
        AdmissionReject::BodyTooLarge => 10,
        AdmissionReject::InvalidNonce => 11,
        AdmissionReject::InvalidResourceLimits => 12,
        AdmissionReject::ResourceLimitExceeded => 13,
        AdmissionReject::InconsistentState => 14,
        AdmissionReject::SignatureUnavailable => 15,
        AdmissionReject::SignatureRejected => 16,
        AdmissionReject::ReplayCheckUnavailable => 17,
        AdmissionReject::Replay => 18,
        AdmissionReject::RecheckUnavailable => 19,
        AdmissionReject::RecheckFailed => 20,
        AdmissionReject::ReservationUnavailable => 21,
        AdmissionReject::ReservationStateConflict => 22,
        AdmissionReject::SlotIdExhausted => 23,
    }
}

fn rejection(code: u64) -> AdmissionReject {
    match code {
        3 => AdmissionReject::CanonicalValidationUnavailable,
        4 => AdmissionReject::CanonicalValidationFailed,
        5 => AdmissionReject::CanonicalDigestChanged,
        6 => AdmissionReject::ZeroDigest,
        7 => AdmissionReject::SignerIdentityUnavailable,
        8 => AdmissionReject::ZeroSignerId,
        9 => AdmissionReject::EmptyBody,
        10 => AdmissionReject::BodyTooLarge,
        11 => AdmissionReject::InvalidNonce,
        12 => AdmissionReject::InvalidResourceLimits,
        13 => AdmissionReject::ResourceLimitExceeded,
        14 => AdmissionReject::InconsistentState,
        15 => AdmissionReject::SignatureUnavailable,
        16 => AdmissionReject::SignatureRejected,
        17 => AdmissionReject::ReplayCheckUnavailable,
        18 => AdmissionReject::Replay,
        19 => AdmissionReject::RecheckUnavailable,
        20 => AdmissionReject::RecheckFailed,
        21 => AdmissionReject::ReservationUnavailable,
        22 => AdmissionReject::ReservationStateConflict,
        23 => AdmissionReject::SlotIdExhausted,
        _ => panic!("invalid test original rejection"),
    }
}

struct Envelope {
    probe: [u8; 32],
    digest: [u8; 32],
    signer: [u8; 32],
    nonce: u64,
    fee: u128,
    limits: ResourceLimits,
    body: Vec<u8>,
    canonical_status: u64,
    signer_status: u64,
    trace: RefCell<Vec<u8>>,
    digest_calls: Cell<usize>,
    canonical_calls: Cell<usize>,
    signer_calls: Cell<usize>,
}

impl Envelope {
    fn from_frame(raw: &[u8], queued: bool) -> Self {
        let offset = if queued { 176 } else { 64 };
        let size = word(raw, offset + 104) as usize;
        let start = 304 + if queued { word(raw, 168) as usize } else { 0 };
        let digest: [u8; 32] = raw[offset..offset + 32].try_into().unwrap();
        Self {
            probe: if queued {
                digest
            } else {
                raw[32..64].try_into().unwrap()
            },
            digest,
            signer: raw[offset + 32..offset + 64].try_into().unwrap(),
            nonce: word(raw, offset + 64),
            fee: u128::from_le_bytes(raw[offset + 72..offset + 88].try_into().unwrap()),
            limits: ResourceLimits {
                max_gas: word(raw, offset + 88),
                max_bytes: word(raw, offset + 96),
            },
            body: raw[start..start + size].to_vec(),
            canonical_status: if queued { 0 } else { word(raw, 288) },
            signer_status: if queued { 0 } else { word(raw, 296) },
            trace: RefCell::new(Vec::new()),
            digest_calls: Cell::new(0),
            canonical_calls: Cell::new(0),
            signer_calls: Cell::new(0),
        }
    }
}

impl SignedEnvelopeView for Envelope {
    fn canonical_digest(&self) -> CanonicalTxDigest {
        self.trace.borrow_mut().push(b"D"[0]);
        let n = self.digest_calls.get();
        self.digest_calls.set(n + 1);
        CanonicalTxDigest::from_bytes(if n == 0 { self.probe } else { self.digest }).unwrap()
    }
    fn canonical_signer_id(&self) -> Result<CanonicalSignerId, AdmissionReject> {
        self.trace.borrow_mut().push(b"S"[0]);
        self.signer_calls.set(self.signer_calls.get() + 1);
        match self.signer_status {
            0 => CanonicalSignerId::from_bytes(self.signer),
            code => Err(rejection(code)),
        }
    }
    fn canonical_body(&self) -> &[u8] {
        self.trace.borrow_mut().push(b"B"[0]);
        &self.body
    }
    fn nonce(&self) -> u64 {
        self.trace.borrow_mut().push(b"N"[0]);
        self.nonce
    }
    fn fee_limit(&self) -> u128 {
        self.trace.borrow_mut().push(b"F"[0]);
        self.fee
    }
    fn resource_limits(&self) -> ResourceLimits {
        self.trace.borrow_mut().push(b"R"[0]);
        self.limits
    }
    fn validate_canonical(&self) -> Result<(), AdmissionReject> {
        self.trace.borrow_mut().push(b"C"[0]);
        self.canonical_calls.set(self.canonical_calls.get() + 1);
        match self.canonical_status {
            0 => Ok(()),
            code => Err(rejection(code)),
        }
    }
}

#[derive(Default)]
struct Hooks {
    signature: usize,
    replay: usize,
    recheck: usize,
}
impl SignedAdmissionHooks<Envelope> for Hooks {
    fn verify_signature(
        &mut self,
        _: &Envelope,
        _: &SignedEnvelopeMetadata,
    ) -> Result<(), AdmissionReject> {
        self.signature += 1;
        Ok(())
    }
    fn check_replay(&mut self, _: &SignedEnvelopeMetadata) -> Result<(), AdmissionReject> {
        self.replay += 1;
        Ok(())
    }
    fn recheck(&mut self, _: &SignedEnvelopeMetadata) -> Result<(), AdmissionReject> {
        self.recheck += 1;
        Ok(())
    }
}

fn encoded(metadata: &SignedEnvelopeMetadata) -> Vec<u8> {
    let mut out = b"TMDR0001".to_vec();
    out.extend_from_slice(&metadata.digest().as_bytes());
    out.extend_from_slice(&metadata.signer_id().as_bytes());
    out.extend_from_slice(&metadata.nonce().to_le_bytes());
    out.extend_from_slice(&metadata.fee_limit().to_le_bytes());
    out.extend_from_slice(&metadata.resource_limits().max_gas.to_le_bytes());
    out.extend_from_slice(&metadata.resource_limits().max_bytes.to_le_bytes());
    out.extend_from_slice(&(metadata.body().len() as u64).to_le_bytes());
    out.extend_from_slice(metadata.body());
    out
}

fn main() {
    for line in io::stdin().lock().lines() {
        let raw = decode(&line.unwrap());
        assert_eq!(&raw[..8], b"TMDV0001");
        let candidate = Envelope::from_frame(&raw, false);
        let mut gate = TypedAdmissionGate::new(4, 1, word(&raw, 16));
        let mut candidate_hooks = Hooks::default();
        let (code, output) = if word(&raw, 8) == 0 {
            let result = gate.canonical_metadata_v0(&candidate);
            assert_eq!(gate.queued_counts(), (0, 0, 0));
            match result {
                Ok(metadata) => (0, encoded(&metadata)),
                Err(error) => (status(error), Vec::new()),
            }
        } else {
            assert_eq!(word(&raw, 24), 1, "public queue observation must exist");
            let queued = Envelope::from_frame(&raw, true);
            let mut setup_hooks = Hooks::default();
            assert_eq!(
                gate.admit_signed(&queued, IngressClass::Normal, &mut setup_hooks),
                TypedAdmitOutcome::Accepted,
                "queued original fixture must be independently admitted"
            );
            assert_eq!(
                (
                    setup_hooks.signature,
                    setup_hooks.replay,
                    setup_hooks.recheck
                ),
                (1, 1, 1)
            );
            assert_eq!(
                candidate.probe, queued.digest,
                "must enter original duplicate path"
            );
            let before = gate.qos_snapshot();
            let result =
                gate.admit_signed(&candidate, IngressClass::Critical, &mut candidate_hooks);
            assert_eq!(
                gate.qos_snapshot(),
                before,
                "duplicate changed real original lanes"
            );
            assert!(gate.contains_digest(CanonicalTxDigest::from_bytes(queued.digest).unwrap()));
            let preserved = gate.pop_ready().unwrap();
            assert_eq!(preserved.body(), queued.body);
            assert_eq!(preserved.nonce(), queued.nonce);
            assert_eq!(preserved.fee_limit(), queued.fee);
            assert_eq!(preserved.resource_limits(), queued.limits);
            assert_eq!(preserved.signer_id().as_bytes(), queued.signer);
            assert_eq!(gate.queued_counts(), (0, 0, 0));
            match result {
                TypedAdmitOutcome::Duplicate => (0, encoded(&preserved)),
                TypedAdmitOutcome::Rejected(error) => (status(error), Vec::new()),
                other => panic!("unexpected original duplicate result: {other:?}"),
            }
        };
        assert_eq!(
            (
                candidate_hooks.signature,
                candidate_hooks.replay,
                candidate_hooks.recheck
            ),
            (0, 0, 0),
            "metadata/duplicate observer invoked authority hooks"
        );
        assert_eq!(candidate.canonical_calls.get(), 1);
        assert_eq!(
            candidate.digest_calls.get(),
            if candidate.canonical_status == 0 {
                2
            } else {
                1
            }
        );
        let signer_observed =
            candidate.canonical_status == 0 && candidate.probe == candidate.digest;
        assert_eq!(candidate.signer_calls.get(), usize::from(signer_observed));
        println!(
            "{} {} {}",
            code,
            hex(&output),
            hex(&candidate.trace.borrow())
        );
    }
}
