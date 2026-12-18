//! Synchronous carrier for the statically selected HIA BEGIN coordinator.
//! Owner callbacks and SQLite operations transport actual results only. The HIA
//! program selects all funding, record, replay and transaction decisions.
use super::{
    callback_failure, decode_error, field, invoke, io, need, private_bank, word, Arena, Committed,
    Connection, ErrorAbiFault, Failure, Fence, Funding, InvocationHead, Owner, Provider,
    ARENA_BYTES, FOLD_STEP, REQUEST_AT,
};

extern "C" {
    fn trnm_g40_dispatch_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DispatchDecision {
    New,
    Pending,
    Done,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Dispatched {
    pub head: Committed,
    pub decision: DispatchDecision,
}

#[derive(Debug)]
pub struct DispatchExecution<E> {
    pub committed: Option<InvocationHead>,
    pub result: Result<Dispatched, Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

pub struct DispatchRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub record: [u8; 32],
    pub fence: Option<Fence>,
}

fn packet(request: &DispatchRequest<'_>) -> Result<Vec<u8>, ErrorAbiFault> {
    let mut out = Vec::new();
    out.try_reserve_exact(260)
        .map_err(|_| ErrorAbiFault("V40 private request allocation failed"))?;
    out.extend(b"GD40\x01\0\0\0");
    out.extend(request.journal);
    out.extend(request.configuration);
    out.extend(1u64.to_le_bytes());
    out.extend(request.record);
    if let Some(fence) = request.fence {
        out.extend(1u64.to_le_bytes());
        out.extend(fence.sequence.to_le_bytes());
        out.extend(fence.root);
    } else {
        out.extend(0u64.to_le_bytes());
        out.extend([0u8; 72]);
    }
    Ok(out)
}

/// Borrow the existing connection and actual owner for one native dispatch.
/// The HIA program chooses all record, funding, replay and append decisions.
/// An observed COMMIT survives a later readback failure as a separate result.
pub fn execute_dispatch<E>(
    connection: &mut Connection,
    owner: &mut impl Owner<E>,
    request: DispatchRequest<'_>,
) -> DispatchExecution<E> {
    let mut committed = None;
    let mut lifecycle = None;
    let result = execute_dispatch_inner(connection, owner, request, &mut committed, &mut lifecycle);
    DispatchExecution {
        committed,
        result,
        lifecycle,
    }
}

fn execute_dispatch_inner<E>(
    connection: &mut Connection,
    owner: &mut impl Owner<E>,
    request: DispatchRequest<'_>,
    committed: &mut Option<InvocationHead>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<Dispatched, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V40 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new(connection);
    let mut observation: Option<Funding> = None;
    let mut just_committed = false;
    let mut first_commit_attempted = false;
    let mut response = packet(&request)?;
    let terminal = loop {
        let code = invoke(
            trnm_g40_dispatch_step,
            &response,
            &mut coordinate,
            &mut state,
        )?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V40 native dispatch reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V40 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V40 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V40 native request exceeds its private arena",
        ))?;
        let prior_commit = just_committed;
        just_committed = false;
        if action == 7 && raw == b"COMMIT" && committed.is_none() {
            first_commit_attempted = true;
        }
        response = match action {
            1..=13 => provider.invoke(action, raw)?,
            16 => {
                need(raw.is_empty(), "V40 clock request is not empty")?;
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
                    .map_err(|_| ErrorAbiFault("V40 funding source extent differs"))?;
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
                need(raw.len() == 601, "V40 claim request extent differs")?;
                let statement = raw[..569]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V40 claim statement extent differs"))?;
                let journal = raw[569..]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V40 claim journal extent differs"))?;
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
                        .map_err(|_| ErrorAbiFault("V40 private bank index overflows"))?;
                    let bank = private_bank(&mut banks, index)?;
                    code = invoke(FOLD_STEP, &3u64.to_le_bytes(), &mut state, bank)?;
                    need(
                        code != 198,
                        "V40 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            33 => {
                need(
                    prior_commit && committed.is_none(),
                    "V40 commit observation does not follow its one real COMMIT",
                )?;
                need(raw.len() == 40, "V40 commit observation extent differs")?;
                *committed = Some(InvocationHead {
                    event_count: word(raw, 0)?,
                    event_root: raw[8..40]
                        .try_into()
                        .map_err(|_| ErrorAbiFault("V40 commit observation root extent differs"))?,
                });
                0u64.to_le_bytes().to_vec()
            }
            34 => {
                need(raw.len() == 24, "V40 private bank read extent differs")?;
                let index = usize::try_from(word(raw, 0)?)
                    .map_err(|_| ErrorAbiFault("V40 private bank read index overflows"))?;
                let offset = usize::try_from(word(raw, 8)?)
                    .map_err(|_| ErrorAbiFault("V40 private bank read offset overflows"))?;
                let count = usize::try_from(word(raw, 16)?)
                    .map_err(|_| ErrorAbiFault("V40 private bank read length overflows"))?;
                need(
                    count <= ARENA_BYTES - 8,
                    "V40 private bank read exceeds the admitted response span",
                )?;
                let end = offset
                    .checked_add(count)
                    .ok_or(ErrorAbiFault("V40 private bank read range overflows"))?;
                let bank = banks
                    .get(index)
                    .and_then(Option::as_ref)
                    .ok_or(ErrorAbiFault(
                        "V40 private bank read selected an unallocated span",
                    ))?;
                let selected = bank.0.get(offset..end).ok_or(ErrorAbiFault(
                    "V40 private bank read exceeds its allocation",
                ))?;
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(selected);
                out
            }
            _ => {
                return Err(
                    ErrorAbiFault("V40 native program requested an unknown operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            just_committed = true;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V40 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean(),
            "V40 native success abandoned its transaction or cleanup failed",
        )?;
        need(
            !finished.cleanup_started,
            "V40 native success previously selected a failure cleanup",
        )?;
        need(
            finished.retained.is_none(),
            "V40 success would discard an original physical error",
        )?;
        need(word(&coordinate.0, 24)? == 80, "V40 success extent differs")?;
        let raw = &coordinate.0[4096..4176];
        need(
            raw[..32] == request.record,
            "V40 result changed the requested record",
        )?;
        let observed = committed.ok_or(ErrorAbiFault(
            "V40 success omitted its real COMMIT observation",
        ))?;
        need(
            word(raw, 32)? == observed.event_count && raw[40..72] == observed.event_root,
            "V40 success changed the independently observed invocation head",
        )?;
        let decision = match word(raw, 72)? {
            0 => DispatchDecision::New,
            1 => DispatchDecision::Pending,
            2 => DispatchDecision::Done,
            _ => return Err(ErrorAbiFault("V40 dispatch decision discriminant differs").into()),
        };
        return Ok(Dispatched {
            head: Committed {
                id: raw[..32]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V40 record ID extent differs"))?,
                event_count: word(raw, 32)?,
                event_root: raw[40..72]
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V40 invocation root extent differs"))?,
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
        "V40 error commit phase differs from the actual COMMIT observations",
    )?;
    let failure = decode_error(packet, &mut finished.retained)?;
    Err(Failure::Original(failure))
}
