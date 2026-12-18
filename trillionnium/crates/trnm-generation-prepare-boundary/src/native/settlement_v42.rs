//! Synchronous carrier for the statically selected HIA settlement coordinator.
//! Owner callbacks and SQLite operations transport actual results only. The HIA
//! program selects all funding, record, replay and transaction decisions.
use super::{
    callback_failure, decode_error, field, invoke, io, need, private_bank, word, Arena, Committed,
    Connection, ErrorAbiFault, Failure, Fence, Funding, InvocationHead, Provider, ARENA_BYTES,
    FOLD_STEP, REQUEST_AT,
};

extern "C" {
    fn trnm_g42_settlement_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

/// Original owner capabilities required by settlement preparation. The wire
/// is borrowed in full; the private packet contains only its admitted prefix.
pub trait SettlementOwner<E> {
    fn clock(&mut self) -> Result<[u8; 40], E>;
    fn funding(&mut self, source: [u8; 33]) -> Result<Funding, E>;
    fn settlement(&mut self, statement: &[u8; 569], exact_wire: &[u8]) -> Result<[u8; 137], E>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SettlementDecision {
    New,
    Pending,
    Done,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Settled {
    pub head: Committed,
    pub decision: SettlementDecision,
}

#[derive(Debug)]
pub struct SettlementExecution<E> {
    pub committed: Option<InvocationHead>,
    pub result: Result<Settled, Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

pub struct SettlementRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub record: [u8; 32],
    pub exact_wire: &'a [u8],
    pub fence: Option<Fence>,
}

fn packet(request: &SettlementRequest<'_>) -> Result<Vec<u8>, ErrorAbiFault> {
    let mut out = Vec::new();
    let prefix = request.exact_wire.len().min(4096);
    out.try_reserve_exact(268 + prefix)
        .map_err(|_| ErrorAbiFault("V42 private request allocation failed"))?;
    out.extend(b"GS42\x01\0\0\0");
    out.extend(request.journal);
    out.extend(request.configuration);
    out.extend(6u64.to_le_bytes());
    out.extend(request.record);
    if let Some(fence) = request.fence {
        out.extend(1u64.to_le_bytes());
        out.extend(fence.sequence.to_le_bytes());
        out.extend(fence.root);
    } else {
        out.extend(0u64.to_le_bytes());
        out.extend([0u8; 72]);
    }
    let length = u64::try_from(request.exact_wire.len())
        .map_err(|_| ErrorAbiFault("V42 original wire length exceeds the private word"))?;
    out.extend(length.to_le_bytes());
    out.extend(&request.exact_wire[..prefix]);
    Ok(out)
}

/// Borrow the existing connection and actual owner for one native settlement.
/// The HIA program chooses all record, funding, replay and append decisions.
/// An observed COMMIT survives a later readback failure as a separate result.
pub fn execute_settlement<E>(
    connection: &mut Connection,
    owner: &mut impl SettlementOwner<E>,
    request: SettlementRequest<'_>,
) -> SettlementExecution<E> {
    let mut committed = None;
    let mut lifecycle = None;
    let result =
        execute_settlement_inner(connection, owner, request, &mut committed, &mut lifecycle);
    SettlementExecution {
        committed,
        result,
        lifecycle,
    }
}

fn execute_settlement_inner<E>(
    connection: &mut Connection,
    owner: &mut impl SettlementOwner<E>,
    request: SettlementRequest<'_>,
    committed: &mut Option<InvocationHead>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<Settled, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V42 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new(connection);
    let mut observation: Option<Funding> = None;
    let mut just_committed = false;
    let mut first_commit_attempted = false;
    let mut response = packet(&request)?;
    let terminal = loop {
        let code = invoke(
            trnm_g42_settlement_step,
            &response,
            &mut coordinate,
            &mut state,
        )?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V42 native settlement reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V42 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V42 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V42 native request exceeds its private arena",
        ))?;
        let prior_commit = just_committed;
        just_committed = false;
        if action == 7 && raw == b"COMMIT" && committed.is_none() {
            first_commit_attempted = true;
        }
        response = match action {
            1..=13 => provider.invoke(action, raw)?,
            16 => {
                need(raw.is_empty(), "V42 clock request is not empty")?;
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
                    .map_err(|_| ErrorAbiFault("V42 funding source extent differs"))?;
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
                need(raw.len() == 577, "V42 settlement request extent differs")?;
                let statement = raw[..569]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V42 settlement statement extent differs"))?;
                let length = u64::try_from(request.exact_wire.len()).map_err(|_| {
                    ErrorAbiFault("V42 original wire length exceeds the private word")
                })?;
                need(
                    word(raw, 569)? == length,
                    "V42 owner request changed the retained wire length",
                )?;
                // A zero or oversized wire still reaches the real owner in
                // the original order. Only HIA selects the event-size fence.
                match owner.settlement(statement, request.exact_wire) {
                    Ok(query) => {
                        let mut out = 0u64.to_le_bytes().to_vec();
                        out.extend(query);
                        out
                    }
                    Err(original) => callback_failure(&mut provider, original)?,
                }
            }
            20 => field(&observation, raw)?,
            32 => {
                let mut code = invoke(FOLD_STEP, raw, &mut state, private_bank(&mut banks, 0)?)?;
                if code == 198 {
                    let index = usize::try_from(word(&state.0, 456)?)
                        .map_err(|_| ErrorAbiFault("V42 private bank index overflows"))?;
                    let bank = private_bank(&mut banks, index)?;
                    code = invoke(FOLD_STEP, &3u64.to_le_bytes(), &mut state, bank)?;
                    need(
                        code != 198,
                        "V42 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            33 => {
                need(
                    prior_commit && committed.is_none(),
                    "V42 commit observation does not follow its one real COMMIT",
                )?;
                need(raw.len() == 40, "V42 commit observation extent differs")?;
                *committed = Some(InvocationHead {
                    event_count: word(raw, 0)?,
                    event_root: raw[8..40]
                        .try_into()
                        .map_err(|_| ErrorAbiFault("V42 commit observation root extent differs"))?,
                });
                0u64.to_le_bytes().to_vec()
            }
            34 => {
                need(raw.len() == 24, "V42 private bank read extent differs")?;
                let index = usize::try_from(word(raw, 0)?)
                    .map_err(|_| ErrorAbiFault("V42 private bank read index overflows"))?;
                let offset = usize::try_from(word(raw, 8)?)
                    .map_err(|_| ErrorAbiFault("V42 private bank read offset overflows"))?;
                let count = usize::try_from(word(raw, 16)?)
                    .map_err(|_| ErrorAbiFault("V42 private bank read length overflows"))?;
                need(
                    count <= ARENA_BYTES - 8,
                    "V42 private bank read exceeds the admitted response span",
                )?;
                let end = offset
                    .checked_add(count)
                    .ok_or(ErrorAbiFault("V42 private bank read range overflows"))?;
                let bank = banks
                    .get(index)
                    .and_then(Option::as_ref)
                    .ok_or(ErrorAbiFault(
                        "V42 private bank read selected an unallocated span",
                    ))?;
                let selected = bank.0.get(offset..end).ok_or(ErrorAbiFault(
                    "V42 private bank read exceeds its allocation",
                ))?;
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(selected);
                out
            }
            _ => {
                return Err(
                    ErrorAbiFault("V42 native program requested an unknown operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            just_committed = true;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V42 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean(),
            "V42 native success abandoned its transaction or cleanup failed",
        )?;
        need(
            !finished.cleanup_started,
            "V42 native success previously selected a failure cleanup",
        )?;
        need(
            finished.retained.is_none(),
            "V42 success would discard an original physical error",
        )?;
        need(word(&coordinate.0, 24)? == 80, "V42 success extent differs")?;
        let raw = &coordinate.0[4096..4176];
        need(
            raw[..32] == request.record,
            "V42 result changed the requested record",
        )?;
        let observed = committed.ok_or(ErrorAbiFault(
            "V42 success omitted its real COMMIT observation",
        ))?;
        need(
            word(raw, 32)? == observed.event_count && raw[40..72] == observed.event_root,
            "V42 success changed the independently observed invocation head",
        )?;
        let decision = match word(raw, 72)? {
            0 => SettlementDecision::New,
            1 => SettlementDecision::Pending,
            2 => SettlementDecision::Done,
            _ => return Err(ErrorAbiFault("V42 settlement decision discriminant differs").into()),
        };
        return Ok(Settled {
            head: Committed {
                id: raw[..32]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V42 record ID extent differs"))?,
                event_count: word(raw, 32)?,
                event_root: raw[40..72]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V42 invocation root extent differs"))?,
            },
            decision,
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
        "V42 error commit phase differs from the actual COMMIT observations",
    )?;
    let failure = decode_error(packet, &mut finished.retained)?;
    Err(Failure::Original(failure))
}
