//! Typed, synchronous local-mutation carrier. The HIA program selects every
//! state check, SQL statement, transaction phase, and append/replay decision.
use super::{
    decode_error, invoke, io, need, private_bank, trnm_g32_fold_step, word, Arena, Committed,
    Connection, ErrorAbiFault, Execution, Failure, Fence, InvocationHead, Provider, ARENA_BYTES,
    REQUEST_AT,
};

extern "C" {
    fn trnm_g33_mutate_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

#[derive(Clone, Copy, Debug)]
#[repr(u8)]
pub enum LocalFailureKind {
    InvalidProof = 0,
    Failed = 1,
    Unknown = 2,
    ResourceOverrun = 3,
}

#[derive(Clone, Copy)]
pub enum LocalMutation<'a> {
    BindJob {
        provider_namespace: &'a [u8; 32],
        operation: &'a [u8; 32],
        request_digest: &'a [u8; 32],
        job_id: &'a str,
    },
    Fail {
        kind: LocalFailureKind,
        evidence_digest: &'a [u8; 32],
        consumed: Option<[u64; 4]>,
    },
    Cancel {
        reason: &'a [u8; 32],
    },
}

pub struct LocalRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub record: [u8; 32],
    pub fence: Option<Fence>,
    pub mutation: LocalMutation<'a>,
}

fn packet(request: &LocalRequest<'_>) -> Result<Vec<u8>, ErrorAbiFault> {
    let mut out = Vec::new();
    out.try_reserve_exact(876)
        .map_err(|_| ErrorAbiFault("V33 private request allocation failed"))?;
    out.extend(b"GL33\x01\0\0\0");
    out.extend(request.journal);
    out.extend(request.configuration);
    let kind: u64 = match request.mutation {
        LocalMutation::BindJob { .. } => 2,
        LocalMutation::Fail { .. } => 4,
        LocalMutation::Cancel { .. } => 5,
    };
    out.extend(kind.to_le_bytes());
    out.extend(request.record);
    if let Some(fence) = request.fence {
        out.extend(1u64.to_le_bytes());
        out.extend(fence.sequence.to_le_bytes());
        out.extend(fence.root);
    } else {
        out.extend(0u64.to_le_bytes());
        out.extend([0u8; 72]);
    }
    match request.mutation {
        LocalMutation::BindJob {
            provider_namespace,
            operation,
            request_digest,
            job_id,
        } => {
            out.extend(provider_namespace);
            out.extend(operation);
            out.extend(request_digest);
            out.extend((job_id.len() as u64).to_le_bytes());
            // Retain the complete original byte length. HIA chooses the
            // original UNKNOWN/replay/identity precedence before using this
            // prefix; a split UTF-8 sequence is not decoded by the carrier.
            out.extend(&job_id.as_bytes()[..job_id.len().min(512)]);
        }
        LocalMutation::Fail {
            kind,
            evidence_digest,
            consumed,
        } => {
            out.push(kind as u8);
            out.extend(evidence_digest);
            if let Some(resources) = consumed {
                out.push(1);
                for value in resources {
                    out.extend(value.to_le_bytes());
                }
            } else {
                out.push(0);
            }
        }
        LocalMutation::Cancel { reason } => out.extend(reason),
    }
    Ok(out)
}

/// Borrow the existing connection for one native local mutation. Owner calls
/// and funding-field requests are outside this interface and are rejected.
/// An observed COMMIT survives a later readback failure as a separate result.
pub fn execute_local<E>(connection: &mut Connection, request: LocalRequest<'_>) -> Execution<E> {
    let mut committed = None;
    let mut lifecycle = None;
    let result = execute_local_inner(connection, request, &mut committed, &mut lifecycle);
    Execution {
        committed,
        result,
        lifecycle,
    }
}

fn execute_local_inner<E>(
    connection: &mut Connection,
    request: LocalRequest<'_>,
    committed: &mut Option<InvocationHead>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<Committed, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V33 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new(connection);
    let mut just_committed = false;
    let mut first_commit_attempted = false;
    let mut response = packet(&request)?;
    let terminal = loop {
        let code = invoke(trnm_g33_mutate_step, &response, &mut coordinate, &mut state)?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V33 native local mutation reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V33 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V33 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V33 native request exceeds its private arena",
        ))?;
        let prior_commit = just_committed;
        just_committed = false;
        if action == 7 && raw == b"COMMIT" && committed.is_none() {
            first_commit_attempted = true;
        }
        response = match action {
            1..=13 => provider.invoke(action, raw)?,
            32 => {
                let mut code = invoke(
                    trnm_g32_fold_step,
                    raw,
                    &mut state,
                    private_bank(&mut banks, 0)?,
                )?;
                if code == 198 {
                    let index = usize::try_from(word(&state.0, 456)?)
                        .map_err(|_| ErrorAbiFault("V33 private bank index overflows"))?;
                    let bank = private_bank(&mut banks, index)?;
                    code = invoke(trnm_g32_fold_step, &3u64.to_le_bytes(), &mut state, bank)?;
                    need(
                        code != 198,
                        "V33 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            33 => {
                need(
                    prior_commit && committed.is_none(),
                    "V33 commit observation does not follow its one real COMMIT",
                )?;
                need(raw.len() == 40, "V33 commit observation extent differs")?;
                *committed = Some(InvocationHead {
                    event_count: word(raw, 0)?,
                    event_root: raw[8..40]
                        .try_into()
                        .map_err(|_| ErrorAbiFault("V33 commit observation root extent differs"))?,
                });
                0u64.to_le_bytes().to_vec()
            }
            34 => {
                need(raw.len() == 24, "V33 private bank read extent differs")?;
                let index = usize::try_from(word(raw, 0)?)
                    .map_err(|_| ErrorAbiFault("V33 private bank read index overflows"))?;
                let offset = usize::try_from(word(raw, 8)?)
                    .map_err(|_| ErrorAbiFault("V33 private bank read offset overflows"))?;
                let count = usize::try_from(word(raw, 16)?)
                    .map_err(|_| ErrorAbiFault("V33 private bank read length overflows"))?;
                need(
                    count <= ARENA_BYTES - 8,
                    "V33 private bank read exceeds the admitted response span",
                )?;
                let end = offset
                    .checked_add(count)
                    .ok_or(ErrorAbiFault("V33 private bank read range overflows"))?;
                let bank = banks
                    .get(index)
                    .and_then(Option::as_ref)
                    .ok_or(ErrorAbiFault(
                        "V33 private bank read selected an unallocated span",
                    ))?;
                let selected = bank.0.get(offset..end).ok_or(ErrorAbiFault(
                    "V33 private bank read exceeds its allocation",
                ))?;
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(selected);
                out
            }
            _ => {
                return Err(
                    ErrorAbiFault("V33 native program requested an unknown operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            just_committed = true;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V33 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean(),
            "V33 native success abandoned its transaction or cleanup failed",
        )?;
        need(
            !finished.cleanup_started,
            "V33 native success previously selected a failure cleanup",
        )?;
        need(
            finished.retained.is_none(),
            "V33 success would discard an original physical error",
        )?;
        need(word(&coordinate.0, 24)? == 72, "V33 success extent differs")?;
        let raw = &coordinate.0[4096..4168];
        need(
            raw[..32] == request.record,
            "V33 result changed the requested record",
        )?;
        let observed = committed.ok_or(ErrorAbiFault(
            "V33 success omitted its real COMMIT observation",
        ))?;
        need(
            word(raw, 32)? == observed.event_count && raw[40..72] == observed.event_root,
            "V33 success changed the independently observed invocation head",
        )?;
        return Ok(Committed {
            id: raw[..32]
                .try_into()
                .map_err(|_| ErrorAbiFault("V33 record ID extent differs"))?,
            event_count: word(raw, 32)?,
            event_root: raw[40..72]
                .try_into()
                .map_err(|_| ErrorAbiFault("V33 invocation root extent differs"))?,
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
        "V33 error commit phase differs from the actual COMMIT observations",
    )?;
    let failure = decode_error(packet, &mut finished.retained)?;
    Err(Failure::Original(failure))
}
