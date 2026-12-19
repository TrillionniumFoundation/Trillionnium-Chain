use crate::errors::{decode_error, DecodedFailure, ErrorAbiFault};
use crate::io::{self, Provider};
use rusqlite::Connection;
use serde_json::Value;
use std::sync::atomic::{compiler_fence, Ordering};

#[cfg(feature = "local-mutation")]
mod local_v33;
#[cfg(feature = "local-mutation")]
pub use local_v33::{execute_local, LocalFailureKind, LocalMutation, LocalRequest};

#[cfg(feature = "checked-bulk-fold")]
pub mod checkpoint_v45;
#[cfg(feature = "dispatch")]
pub mod dispatch_v40;
#[cfg(feature = "payment")]
pub mod payment_v41;
#[cfg(feature = "checked-bulk-fold")]
pub mod readback_v44;
#[cfg(feature = "checked-bulk-fold")]
pub mod recovery_digests_v47;
#[cfg(feature = "payment")]
pub mod reobserve_v43;
#[cfg(feature = "settlement")]
pub mod settlement_v42;
#[cfg(feature = "verify")]
pub mod verify_v39;

const ARENA_BYTES: usize = 1 << 20;
const REQUEST_AT: usize = 8192;

type Step = unsafe extern "C" fn(*const u8, u64, *mut u8, u64, *mut u8, u64) -> u64;

extern "C" {
    fn trnm_g32_prepare_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
    #[cfg(not(feature = "checked-bulk-fold"))]
    fn trnm_g32_fold_step(
        input: *const u8,
        input_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
        bank: *mut u8,
        bank_bytes: u64,
    ) -> u64;
    #[cfg(feature = "checked-bulk-fold")]
    fn trnm_g34_fold_step(
        input: *const u8,
        input_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
        bank: *mut u8,
        bank_bytes: u64,
    ) -> u64;
}

// Select the actual public HIA entry; no symbol alias or fallback archive.
#[cfg(not(feature = "checked-bulk-fold"))]
const FOLD_STEP: Step = trnm_g32_fold_step;
#[cfg(feature = "checked-bulk-fold")]
const FOLD_STEP: Step = trnm_g34_fold_step;

#[derive(Clone, Copy, Debug)]
pub struct Fence {
    pub sequence: u64,
    pub root: [u8; 64],
}

pub struct Request<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub statement: &'a [u8; 569],
    pub fence: Option<Fence>,
}

pub struct Funding {
    pub anchor: [u8; 176],
    pub source: [u8; 33],
    pub row: Option<Value>,
}

/// The trusted application owner remains a live borrowed capability. These
/// methods perform exactly one original call and transport its actual result.
pub trait Owner<E> {
    fn clock(&mut self) -> Result<[u8; 40], E>;
    fn funding(&mut self, source: [u8; 33]) -> Result<Funding, E>;
    fn claim(&mut self, statement: &[u8; 569], journal: [u8; 32]) -> Result<(), E>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Committed {
    pub id: [u8; 32],
    pub event_count: u64,
    pub event_root: [u8; 32],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct InvocationHead {
    pub event_count: u64,
    pub event_root: [u8; 32],
}

/// The independent COMMIT observation is not a success result. It is retained
/// even when a later physical readback fails, matching the original store.
#[derive(Debug)]
pub struct Execution<E> {
    pub committed: Option<InvocationHead>,
    pub result: Result<Committed, Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

#[derive(Debug)]
pub enum Failure<E> {
    Original(DecodedFailure<E>),
    Abi(ErrorAbiFault),
}

impl<E> From<ErrorAbiFault> for Failure<E> {
    fn from(value: ErrorAbiFault) -> Self {
        Self::Abi(value)
    }
}

struct Arena(Vec<u8>);

impl Arena {
    fn new() -> Result<Self, ErrorAbiFault> {
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(ARENA_BYTES)
            .map_err(|_| ErrorAbiFault("V32 private arena allocation failed"))?;
        bytes.resize(ARENA_BYTES, 0);
        Ok(Self(bytes))
    }
}

impl Drop for Arena {
    fn drop(&mut self) {
        for byte in &mut self.0 {
            // SAFETY: this byte is exclusively borrowed from this private live
            // allocation. Volatile stores prevent eliding the final clearing.
            unsafe { std::ptr::write_volatile(byte, 0) };
        }
        compiler_fence(Ordering::SeqCst);
    }
}

fn private_bank(banks: &mut [Option<Arena>], index: usize) -> Result<&mut Arena, ErrorAbiFault> {
    let slot = banks.get_mut(index).ok_or(ErrorAbiFault(
        "V32 native fold selected an absent private bank",
    ))?;
    if slot.is_none() {
        // Allocation follows the HIA-selected bounded bank borrow. Ordinary
        // calls need only occupied banks; no record/state decision is made.
        *slot = Some(Arena::new()?);
    }
    slot.as_mut()
        .ok_or(ErrorAbiFault("V32 allocated private bank disappeared"))
}

fn need(value: bool, reason: &'static str) -> Result<(), ErrorAbiFault> {
    if value {
        Ok(())
    } else {
        Err(ErrorAbiFault(reason))
    }
}

fn word(raw: &[u8], at: usize) -> Result<u64, ErrorAbiFault> {
    let bytes = raw
        .get(at..at + 8)
        .ok_or(ErrorAbiFault("V32 private integer is truncated"))?;
    Ok(u64::from_le_bytes(
        bytes
            .try_into()
            .map_err(|_| ErrorAbiFault("V32 integer width differs"))?,
    ))
}

fn invoke(
    step: Step,
    input: &[u8],
    left: &mut Arena,
    right: &mut Arena,
) -> Result<u32, ErrorAbiFault> {
    need(
        input.len() <= ARENA_BYTES,
        "V32 private transfer exceeds the admitted ABI span",
    )?;
    // SAFETY: the three spans are nonoverlapping, live and exclusively borrowed
    // for this synchronous call. The fixed statically linked entry was emitted
    // by the pinned Core verifier with exactly this 3-span Linux x86_64 ABI.
    let code = unsafe {
        step(
            input.as_ptr(),
            input.len() as u64,
            left.0.as_mut_ptr(),
            left.0.len() as u64,
            right.0.as_mut_ptr(),
            right.0.len() as u64,
        )
    };
    need(
        code >> 32 == 0,
        "V32 foreign-buffer wrapper rejected its borrowed spans",
    )?;
    Ok(code as u32)
}

fn field(observation: &Option<Funding>, request: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
    let funding = observation
        .as_ref()
        .ok_or(ErrorAbiFault("V32 field query precedes its funding call"))?;
    let key =
        std::str::from_utf8(request).map_err(|_| ErrorAbiFault("V32 field name is not UTF-8"))?;
    let value = funding.row.as_ref().and_then(|row| row.get(key));
    let mut response = 0u64.to_le_bytes().to_vec();
    match value {
        None => {
            response.extend(0u64.to_le_bytes());
            response.extend(0u64.to_le_bytes());
        }
        Some(Value::Null) => {
            response.extend(1u64.to_le_bytes());
            response.extend(0u64.to_le_bytes());
        }
        Some(Value::String(text)) => {
            response.extend(2u64.to_le_bytes());
            response.extend((text.len() as u64).to_le_bytes());
            // Full byte length is retained. HIA decides whether any prefix is
            // meaningful; oversized strings are never clipped into valid ones.
            response.extend(&text.as_bytes()[..text.len().min(64)]);
        }
        Some(value) => {
            if let Some(number) = value.as_u64() {
                response.extend(3u64.to_le_bytes());
                response.extend(number.to_le_bytes());
            } else {
                response.extend(4u64.to_le_bytes());
                response.extend(0u64.to_le_bytes());
            }
        }
    }
    Ok(response)
}

fn callback_failure<E>(
    provider: &mut Provider<'_, E>,
    original: E,
) -> Result<Vec<u8>, ErrorAbiFault> {
    provider.retain_callback(original)?;
    let (token, kind) = provider
        .retained_status()
        .ok_or(ErrorAbiFault("V32 callback lost its actual error"))?;
    let mut response = token.to_le_bytes().to_vec();
    response.extend(u64::from(kind).to_le_bytes());
    Ok(response)
}

/// Execute one real HIA prepare against the exclusively borrowed connection.
/// Success publishes only the invocation's own committed head. The failure
/// packet carries no success output; an independently observed COMMIT remains
/// available even after a later error. No Rust decision is replayed.
pub fn execute<E>(
    connection: &mut Connection,
    owner: &mut impl Owner<E>,
    request: Request<'_>,
) -> Execution<E> {
    let mut committed = None;
    let mut lifecycle = None;
    let result = execute_inner(connection, owner, request, &mut committed, &mut lifecycle);
    Execution {
        committed,
        result,
        lifecycle,
    }
}

fn execute_inner<E>(
    connection: &mut Connection,
    owner: &mut impl Owner<E>,
    request: Request<'_>,
    committed: &mut Option<InvocationHead>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<Committed, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V32 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new(connection);
    let mut observation: Option<Funding> = None;
    let mut just_committed = false;
    let mut first_commit_attempted = false;
    let mut response = b"GS32\x01\0\0\0".to_vec();
    response.extend(request.journal);
    response.extend(request.configuration);
    response.extend(request.statement);
    if let Some(fence) = request.fence {
        response.extend(1u64.to_le_bytes());
        response.extend(fence.sequence.to_le_bytes());
        response.extend(fence.root);
    } else {
        response.extend(0u64.to_le_bytes());
        response.extend([0u8; 72]);
    }
    let terminal = loop {
        let code = invoke(
            trnm_g32_prepare_step,
            &response,
            &mut coordinate,
            &mut state,
        )?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V32 native prepare reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V32 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V32 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V32 native request exceeds its private arena",
        ))?;
        let prior_commit = just_committed;
        just_committed = false;
        if action == 7 && raw == b"COMMIT" && committed.is_none() {
            first_commit_attempted = true;
        }
        response = match action {
            1..=13 => provider.invoke(action, raw)?,
            16 => {
                need(raw.is_empty(), "V32 clock request is not empty")?;
                match owner.clock() {
                    Ok(clock) => {
                        let mut out = 0u64.to_le_bytes().to_vec();
                        out.extend(clock);
                        out
                    }
                    Err(original) => callback_failure(&mut provider, original)?,
                }
            }
            17 => {
                let source = raw
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V32 funding source extent differs"))?;
                match owner.funding(source) {
                    Ok(funding) => {
                        let mut out = 0u64.to_le_bytes().to_vec();
                        out.extend(funding.anchor);
                        out.extend(funding.source);
                        out.extend(u64::from(funding.row.is_some()).to_le_bytes());
                        observation = Some(funding);
                        out
                    }
                    Err(original) => callback_failure(&mut provider, original)?,
                }
            }
            18 => {
                need(raw.len() == 601, "V32 claim request extent differs")?;
                let statement = raw[..569]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V32 claim statement extent differs"))?;
                let journal = raw[569..]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V32 claim journal extent differs"))?;
                match owner.claim(statement, journal) {
                    Ok(()) => 0u64.to_le_bytes().to_vec(),
                    Err(original) => callback_failure(&mut provider, original)?,
                }
            }
            20 => field(&observation, raw)?,
            32 => {
                let mut code = invoke(FOLD_STEP, raw, &mut state, private_bank(&mut banks, 0)?)?;
                if code == 198 {
                    let index = usize::try_from(word(&state.0, 456)?)
                        .map_err(|_| ErrorAbiFault("V32 private bank index overflows"))?;
                    let bank = private_bank(&mut banks, index)?;
                    code = invoke(FOLD_STEP, &3u64.to_le_bytes(), &mut state, bank)?;
                    need(
                        code != 198,
                        "V32 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            33 => {
                need(
                    prior_commit && committed.is_none(),
                    "V32 commit observation does not follow its one real COMMIT",
                )?;
                need(raw.len() == 40, "V32 commit observation extent differs")?;
                *committed = Some(InvocationHead {
                    event_count: word(raw, 0)?,
                    event_root: raw[8..40]
                        .try_into()
                        .map_err(|_| ErrorAbiFault("V32 commit observation root extent differs"))?,
                });
                0u64.to_le_bytes().to_vec()
            }
            34 => {
                need(raw.len() == 24, "V32 private bank read extent differs")?;
                let index = usize::try_from(word(raw, 0)?)
                    .map_err(|_| ErrorAbiFault("V32 private bank read index overflows"))?;
                let offset = usize::try_from(word(raw, 8)?)
                    .map_err(|_| ErrorAbiFault("V32 private bank read offset overflows"))?;
                let count = usize::try_from(word(raw, 16)?)
                    .map_err(|_| ErrorAbiFault("V32 private bank read length overflows"))?;
                need(
                    count <= ARENA_BYTES - 8,
                    "V32 private bank read exceeds the admitted response span",
                )?;
                let end = offset
                    .checked_add(count)
                    .ok_or(ErrorAbiFault("V32 private bank read range overflows"))?;
                let bank = banks
                    .get(index)
                    .and_then(Option::as_ref)
                    .ok_or(ErrorAbiFault(
                        "V32 private bank read selected an unallocated span",
                    ))?;
                let selected = bank.0.get(offset..end).ok_or(ErrorAbiFault(
                    "V32 private bank read exceeds its allocation",
                ))?;
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(selected);
                out
            }
            _ => {
                return Err(
                    ErrorAbiFault("V32 native program requested an unknown operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            just_committed = true;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V32 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean(),
            "V32 native success abandoned its transaction or cleanup failed",
        )?;
        need(
            !finished.cleanup_started,
            "V32 native success previously selected a failure cleanup",
        )?;
        need(
            finished.retained.is_none(),
            "V32 success would discard an original physical error",
        )?;
        need(word(&coordinate.0, 24)? == 72, "V32 success extent differs")?;
        let raw = &coordinate.0[4096..4168];
        let observed = committed.ok_or(ErrorAbiFault(
            "V32 success omitted its real COMMIT observation",
        ))?;
        need(
            word(raw, 32)? == observed.event_count && raw[40..72] == observed.event_root,
            "V32 success changed the independently observed invocation head",
        )?;
        return Ok(Committed {
            id: raw[..32]
                .try_into()
                .map_err(|_| ErrorAbiFault("V32 record ID extent differs"))?,
            event_count: word(raw, 32)?,
            event_root: raw[40..72]
                .try_into()
                .map_err(|_| ErrorAbiFault("V32 invocation root extent differs"))?,
        });
    }
    let packet = &coordinate.0[4200..4264];
    let phase = word(packet, 48)?;
    need(
        match phase {
            0 => !first_commit_attempted && committed.is_none(),
            1 => first_commit_attempted && committed.is_none(),
            2 => first_commit_attempted && committed.is_some(),
            _ => false,
        },
        "V32 error commit phase differs from the actual COMMIT observations",
    )?;
    let failure = decode_error(packet, &mut finished.retained)?;
    Err(Failure::Original(failure))
}
