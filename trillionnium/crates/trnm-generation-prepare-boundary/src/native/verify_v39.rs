//! Mechanical carrier for the native verify coordinator.
//! The HIA coordinator owns all
//! generation predicates, event creation and transaction/callback ordering.
use super::{
    callback_failure, decode_error, field, invoke, io, need, private_bank, word, Arena, Connection,
    ErrorAbiFault, Failure, Fence, Funding, InvocationHead, Owner, Provider, ARENA_BYTES,
    FOLD_STEP, REQUEST_AT,
};

extern "C" {
    fn trnm_g39_verify_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

#[derive(Clone, Copy)]
pub struct Evidence<'a> {
    pub receipt: &'a [u8],
    pub header: &'a [u8],
    pub expected_artifacts: &'a [u8],
    pub owned_execution_evidence: [u8; 32],
}

pub struct VerifyRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub record: [u8; 32],
    pub snapshot_fence: Option<Fence>,
    pub update_fence: Option<Fence>,
    pub evidence: Evidence<'a>,
}

/// The original callback's typed result. Strings remain complete and owned;
/// they are never serialized or truncated before native semantic selection.
pub struct Verdict {
    pub receipt_sha256: [u8; 32],
    pub header_sha256: [u8; 32],
    pub expected_artifacts_sha256: [u8; 32],
    pub journal_sha256: [u8; 32],
    pub work_id: [u8; 32],
    pub image_id: [u32; 8],
    pub profile_id: String,
    pub sdk: String,
    pub verifier_binary_sha256: [u8; 32],
    pub owned_execution_evidence: [u8; 32],
    pub consumed: [u64; 4],
}

pub trait VerifyOwner<E>: Owner<E> {
    fn verify(
        &mut self,
        statement: &[u8; 569],
        job_identity: &[u8; 96],
        job_id: &str,
        evidence: Evidence<'_>,
    ) -> Result<Verdict, E>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct VerifySucceeded {
    pub id: [u8; 32],
    pub event_count: u64,
    pub event_root: [u8; 32],
    pub write_committed: bool,
}

#[derive(Debug)]
pub struct VerifyExecution<E> {
    pub committed: Option<InvocationHead>,
    pub result: Result<VerifySucceeded, Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum TransactionKind {
    Read,
    Write,
}

fn append_fence(out: &mut Vec<u8>, fence: Option<Fence>) {
    if let Some(fence) = fence {
        out.extend(1u64.to_le_bytes());
        out.extend(fence.sequence.to_le_bytes());
        out.extend(fence.root);
    } else {
        out.extend(0u64.to_le_bytes());
        out.extend([0u8; 72]);
    }
}

fn page(source: &[u8], request: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
    need(
        request.len() == 24,
        "V39 borrowed page request extent differs",
    )?;
    let start = usize::try_from(word(request, 8)?)
        .map_err(|_| ErrorAbiFault("V39 borrowed page offset overflows"))?;
    let count = usize::try_from(word(request, 16)?)
        .map_err(|_| ErrorAbiFault("V39 borrowed page count overflows"))?;
    need(
        count <= 65536,
        "V39 private page exceeds its response frame",
    )?;
    let end = start
        .checked_add(count)
        .ok_or(ErrorAbiFault("V39 borrowed page range overflows"))?;
    let bytes = source.get(start..end).ok_or(ErrorAbiFault(
        "V39 borrowed page is outside its original slice",
    ))?;
    let mut response = Vec::new();
    response
        .try_reserve_exact(24 + bytes.len())
        .map_err(|_| ErrorAbiFault("V39 borrowed page allocation failed"))?;
    response.extend(0u64.to_le_bytes());
    response.extend((source.len() as u64).to_le_bytes());
    response.extend((bytes.len() as u64).to_le_bytes());
    response.extend(bytes);
    Ok(response)
}

fn verdict_metadata(value: &Verdict) -> Vec<u8> {
    let mut out = Vec::with_capacity(312);
    out.extend(0u64.to_le_bytes());
    out.extend(value.receipt_sha256);
    out.extend(value.header_sha256);
    out.extend(value.expected_artifacts_sha256);
    out.extend(value.journal_sha256);
    out.extend(value.work_id);
    for word in value.image_id {
        out.extend(word.to_le_bytes());
    }
    out.extend((value.profile_id.len() as u64).to_le_bytes());
    out.extend((value.sdk.len() as u64).to_le_bytes());
    out.extend(value.verifier_binary_sha256);
    out.extend(value.owned_execution_evidence);
    for word in value.consumed {
        out.extend(word.to_le_bytes());
    }
    out
}

pub fn execute_verify<E>(
    connection: &mut Connection,
    owner: &mut impl VerifyOwner<E>,
    request: VerifyRequest<'_>,
) -> VerifyExecution<E> {
    let mut committed = None;
    let mut lifecycle = None;
    let result = execute_verify_inner(connection, owner, request, &mut committed, &mut lifecycle);
    VerifyExecution {
        committed,
        result,
        lifecycle,
    }
}

fn execute_verify_inner<E>(
    connection: &mut Connection,
    owner: &mut impl VerifyOwner<E>,
    request: VerifyRequest<'_>,
    committed: &mut Option<InvocationHead>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<VerifySucceeded, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V39 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new(connection);
    let mut funding: Option<Funding> = None;
    let mut verdict: Option<Verdict> = None;
    let mut transaction = None;
    let mut write_begins = 0usize;
    let mut read_begins = 0usize;
    let mut read_commits = 0usize;
    let mut write_commit_attempted = false;
    let mut just_write_committed = false;
    let mut verify_calls = 0usize;
    let mut response = Vec::new();
    response
        .try_reserve_exact(396)
        .map_err(|_| ErrorAbiFault("V39 private request allocation failed"))?;
    response.extend(b"GV39\x01\0\0\0");
    response.extend(request.journal);
    response.extend(request.configuration);
    response.extend(1u64.to_le_bytes());
    response.extend(request.record);
    append_fence(&mut response, request.snapshot_fence);
    append_fence(&mut response, request.update_fence);
    response.extend((request.evidence.header.len() as u64).to_le_bytes());
    response.extend((request.evidence.expected_artifacts.len() as u64).to_le_bytes());
    response.extend((request.evidence.receipt.len() as u64).to_le_bytes());
    response.extend(request.evidence.owned_execution_evidence);

    // Finish the actual provider even when the private ABI is rejected.
    // Original semantic/physical errors are decoded only after native cleanup.
    let terminal = (|| -> Result<u32, ErrorAbiFault> {
        loop {
            let code = invoke(trnm_g39_verify_step, &response, &mut coordinate, &mut state)?;
            if code == 0 || code == 1 {
                return Ok(code);
            }
            need(
                code == 198,
                "V39 native verify reported a private protocol fault",
            )?;
            let action = word(&coordinate.0, 8)?;
            let count = usize::try_from(word(&coordinate.0, 16)?)
                .map_err(|_| ErrorAbiFault("V39 native request extent overflows"))?;
            let end = REQUEST_AT
                .checked_add(count)
                .ok_or(ErrorAbiFault("V39 native request range overflows"))?;
            let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
                "V39 native request exceeds its private arena",
            ))?;
            let prior_write_commit = just_write_committed;
            just_write_committed = false;
            let is_write_commit =
                action == 7 && raw == b"COMMIT" && transaction == Some(TransactionKind::Write);
            if is_write_commit {
                need(
                    !write_commit_attempted,
                    "V39 attempted another write COMMIT",
                )?;
                write_commit_attempted = true;
            }
            response = match action {
                1..=13 => provider.invoke(action, raw)?,
                16 => {
                    need(raw.is_empty(), "V39 clock request is not empty")?;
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
                        .map_err(|_| ErrorAbiFault("V39 funding source extent differs"))?;
                    match owner.funding(source) {
                        Ok(observed) => {
                            let mut out = 0u64.to_le_bytes().to_vec();
                            out.extend(observed.anchor);
                            out.extend(observed.source);
                            out.extend(u64::from(observed.row.is_some()).to_le_bytes());
                            funding = Some(observed);
                            out
                        }
                        Err(original) => callback_failure(&mut provider, original)?,
                    }
                }
                20 => field(&funding, raw)?,
                32 => {
                    let mut code =
                        invoke(FOLD_STEP, raw, &mut state, private_bank(&mut banks, 0)?)?;
                    if code == 198 {
                        let index = usize::try_from(word(&state.0, 456)?)
                            .map_err(|_| ErrorAbiFault("V39 native bank index overflows"))?;
                        code = invoke(
                            FOLD_STEP,
                            &3u64.to_le_bytes(),
                            &mut state,
                            private_bank(&mut banks, index)?,
                        )?;
                        need(code != 198, "V39 fold requested a second bank borrow")?;
                    }
                    u64::from(code).to_le_bytes().to_vec()
                }
                33 => {
                    need(
                        prior_write_commit && committed.is_none(),
                        "V39 commit observation is not its one actual write COMMIT",
                    )?;
                    need(raw.len() == 40, "V39 commit observation extent differs")?;
                    *committed = Some(InvocationHead {
                        event_count: word(raw, 0)?,
                        event_root: raw[8..40]
                            .try_into()
                            .map_err(|_| ErrorAbiFault("V39 observed event root extent differs"))?,
                    });
                    0u64.to_le_bytes().to_vec()
                }
                34 => {
                    need(raw.len() == 24, "V39 bank read request extent differs")?;
                    let index = usize::try_from(word(raw, 0)?)
                        .map_err(|_| ErrorAbiFault("V39 bank read index overflows"))?;
                    let offset = usize::try_from(word(raw, 8)?)
                        .map_err(|_| ErrorAbiFault("V39 bank read offset overflows"))?;
                    let count = usize::try_from(word(raw, 16)?)
                        .map_err(|_| ErrorAbiFault("V39 bank read length overflows"))?;
                    need(
                        count <= ARENA_BYTES - 8,
                        "V39 bank read exceeds its response span",
                    )?;
                    let end = offset
                        .checked_add(count)
                        .ok_or(ErrorAbiFault("V39 bank read range overflows"))?;
                    let bank = banks
                        .get(index)
                        .and_then(Option::as_ref)
                        .ok_or(ErrorAbiFault("V39 bank read selected an absent allocation"))?;
                    let selected = bank
                        .0
                        .get(offset..end)
                        .ok_or(ErrorAbiFault("V39 bank read exceeds its allocation"))?;
                    let mut out = 0u64.to_le_bytes().to_vec();
                    out.extend(selected);
                    out
                }
                35 => {
                    need(raw.len() == 24, "V39 evidence request extent differs")?;
                    let source = match word(raw, 0)? {
                        0 => request.evidence.header,
                        1 => request.evidence.expected_artifacts,
                        2 => request.evidence.receipt,
                        _ => return Err(ErrorAbiFault("V39 evidence selector is unknown")),
                    };
                    page(source, raw)?
                }
                36 => {
                    need(
                        transaction.is_none(),
                        "V39 verifier would run inside a transaction",
                    )?;
                    need(
                        read_begins == 1 && read_commits == 1 && write_begins == 0,
                        "V39 verifier does not follow the completed initial snapshot",
                    )?;
                    need(verify_calls == 0, "V39 requested another verifier call")?;
                    need(raw.len() >= 673, "V39 verifier request is truncated")?;
                    let job_bytes = usize::try_from(word(raw, 665)?)
                        .map_err(|_| ErrorAbiFault("V39 verifier job length overflows"))?;
                    need(
                        job_bytes <= 512 && raw.len() == 673 + job_bytes,
                        "V39 verifier job extent differs",
                    )?;
                    let statement = raw[..569]
                        .try_into()
                        .map_err(|_| ErrorAbiFault("V39 verifier statement extent differs"))?;
                    let job_identity = raw[569..665]
                        .try_into()
                        .map_err(|_| ErrorAbiFault("V39 verifier job identity extent differs"))?;
                    let job = std::str::from_utf8(&raw[673..])
                        .map_err(|_| ErrorAbiFault("V39 native job bytes are not UTF-8"))?;
                    verify_calls += 1;
                    match owner.verify(statement, job_identity, job, request.evidence) {
                        Ok(value) => {
                            let out = verdict_metadata(&value);
                            verdict = Some(value);
                            out
                        }
                        Err(original) => callback_failure(&mut provider, original)?,
                    }
                }
                37 => {
                    need(raw.len() == 24, "V39 verdict string request extent differs")?;
                    let retained = verdict.as_ref().ok_or(ErrorAbiFault(
                        "V39 verdict string requested before its callback",
                    ))?;
                    let text = match word(raw, 0)? {
                        0 => retained.profile_id.as_bytes(),
                        1 => retained.sdk.as_bytes(),
                        _ => return Err(ErrorAbiFault("V39 verdict string selector is unknown")),
                    };
                    page(text, raw)?
                }
                38 => {
                    need(raw.is_empty(), "V39 internal continuation is not empty")?;
                    0u64.to_le_bytes().to_vec()
                }
                _ => return Err(ErrorAbiFault("V39 requested an unknown operation")),
            };
            if action == 7 && word(&response, 0)? == 0 {
                match raw {
                    b"BEGIN DEFERRED" => {
                        need(
                            transaction.is_none(),
                            "V39 opened a nested read transaction",
                        )?;
                        read_begins += 1;
                        transaction = Some(TransactionKind::Read);
                    }
                    b"BEGIN IMMEDIATE" => {
                        need(
                            transaction.is_none(),
                            "V39 opened a nested write transaction",
                        )?;
                        write_begins += 1;
                        need(write_begins == 1, "V39 opened another write transaction")?;
                        transaction = Some(TransactionKind::Write);
                    }
                    b"COMMIT" => {
                        match transaction {
                            Some(TransactionKind::Read) => read_commits += 1,
                            Some(TransactionKind::Write) => just_write_committed = true,
                            None => {
                                return Err(ErrorAbiFault("V39 COMMIT has no tracked transaction"))
                            }
                        }
                        transaction = None;
                    }
                    b"ROLLBACK" => transaction = None,
                    _ => {}
                }
            }
        }
    })();
    *lifecycle = Some(provider.finish());
    let terminal = terminal?;
    let finished = lifecycle
        .as_mut()
        .ok_or(ErrorAbiFault("V39 provider completion disappeared"))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean(),
            "V39 success abandoned its connection state",
        )?;
        need(
            !finished.cleanup_started,
            "V39 success followed selected failure cleanup",
        )?;
        need(
            finished.retained.is_none(),
            "V39 success discarded an original error",
        )?;
        need(transaction.is_none(), "V39 success retained a transaction")?;
        need(word(&coordinate.0, 24)? == 80, "V39 success extent differs")?;
        let raw = &coordinate.0[4096..4176];
        need(
            raw[..32] == request.record,
            "V39 success changed its requested record",
        )?;
        let write_committed = match word(raw, 72)? {
            0 => {
                need(
                    committed.is_none()
                        && !write_commit_attempted
                        && write_begins == 0
                        && read_begins == 1
                        && read_commits == 1
                        && verify_calls == 0,
                    "V39 initial replay changed the original callback/transaction extent",
                )?;
                false
            }
            1 => {
                need(
                    write_commit_attempted
                        && write_begins == 1
                        && read_begins == 2
                        && read_commits == 2
                        && verify_calls == 1,
                    "V39 update omitted an original transaction/verifier boundary",
                )?;
                let observed = committed.as_ref().ok_or(ErrorAbiFault(
                    "V39 success omitted actual write COMMIT observation",
                ))?;
                need(
                    word(raw, 32)? == observed.event_count && raw[40..72] == observed.event_root,
                    "V39 success differs from the actual observed invocation head",
                )?;
                true
            }
            _ => {
                return Err(ErrorAbiFault("V39 success has an unknown commit discriminator").into())
            }
        };
        return Ok(VerifySucceeded {
            id: raw[..32]
                .try_into()
                .map_err(|_| ErrorAbiFault("V39 result record extent differs"))?,
            event_count: word(raw, 32)?,
            event_root: raw[40..72]
                .try_into()
                .map_err(|_| ErrorAbiFault("V39 result root extent differs"))?,
            write_committed,
        });
    }
    let packet = &coordinate.0[4200..4264];
    let phase = word(packet, 48)?;
    need(
        match phase {
            0 => !write_commit_attempted && committed.is_none(),
            1 => write_commit_attempted && committed.is_none(),
            2 => write_commit_attempted && committed.is_some(),
            _ => false,
        },
        "V39 failure commit phase differs from actual WRITE transaction observations",
    )?;
    let original = decode_error(packet, &mut finished.retained)?;
    Err(Failure::Original(original))
}
