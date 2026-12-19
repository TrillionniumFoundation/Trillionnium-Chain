//! Shared read-only carrier for GR43. HIA selects both complete snapshots,
//! the historical payment query and the comparison with the second head.
//! Read COMMITs never become durable write/checkpoint observations.
use super::{
    callback_failure, decode_error, invoke, io, need, payment_v41::PaymentOwner, private_bank,
    word, Arena, Connection, ErrorAbiFault, Failure, Fence, Provider, ARENA_BYTES, FOLD_STEP,
    REQUEST_AT,
};

extern "C" {
    fn trnm_g43_reobserve_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

pub struct ReobserveRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub record: [u8; 32],
    pub fence: Option<Fence>,
}

pub struct ReobserveExecution<E> {
    pub result: Result<[u8; 321], Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

fn packet(request: &ReobserveRequest<'_>) -> Result<Vec<u8>, ErrorAbiFault> {
    let mut out = Vec::new();
    out.try_reserve_exact(260)
        .map_err(|_| ErrorAbiFault("V43 private request allocation failed"))?;
    out.extend(b"GR43\x01\0\0\0");
    out.extend(request.journal);
    out.extend(request.configuration);
    out.extend(8u64.to_le_bytes());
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

/// Borrow the actual connection through the original shared read interface.
/// The owner is called between two ended snapshots, with no write capability.
pub fn execute_reobserve<E>(
    connection: &Connection,
    owner: &mut impl PaymentOwner<E>,
    request: ReobserveRequest<'_>,
) -> ReobserveExecution<E> {
    let mut lifecycle = None;
    let result = execute_inner(connection, owner, request, &mut lifecycle);
    ReobserveExecution { result, lifecycle }
}

fn execute_inner<E>(
    connection: &Connection,
    owner: &mut impl PaymentOwner<E>,
    request: ReobserveRequest<'_>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<[u8; 321], Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V43 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new_readonly(connection);
    let mut completed_reads = 0usize;
    let mut owner_calls = 0usize;
    let mut response = packet(&request)?;
    let terminal = loop {
        let code = invoke(
            trnm_g43_reobserve_step,
            &response,
            &mut coordinate,
            &mut state,
        )?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V43 native reobserve reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V43 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V43 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V43 native request exceeds its private arena",
        ))?;
        response = match action {
            1..=13 => provider.invoke_readonly(action, raw)?,
            18 => {
                need(
                    completed_reads == 1 && owner_calls == 0 && provider.read_snapshot_complete(),
                    "V43 owner call does not follow exactly one ended read snapshot",
                )?;
                let query = raw
                    .try_into()
                    .map_err(|_| ErrorAbiFault("V43 payment query extent differs"))?;
                owner_calls += 1;
                match owner.payment(query) {
                    Ok(observed) => {
                        let mut out = 0u64.to_le_bytes().to_vec();
                        out.extend(observed);
                        out
                    }
                    Err(original) => callback_failure(&mut provider, original)?,
                }
            }
            32 => {
                let mut code = invoke(FOLD_STEP, raw, &mut state, private_bank(&mut banks, 0)?)?;
                if code == 198 {
                    let index = usize::try_from(word(&state.0, 456)?)
                        .map_err(|_| ErrorAbiFault("V43 private bank index overflows"))?;
                    code = invoke(
                        FOLD_STEP,
                        &3u64.to_le_bytes(),
                        &mut state,
                        private_bank(&mut banks, index)?,
                    )?;
                    need(
                        code != 198,
                        "V43 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            34 => {
                need(raw.len() == 24, "V43 private bank read extent differs")?;
                let index = usize::try_from(word(raw, 0)?)
                    .map_err(|_| ErrorAbiFault("V43 private bank read index overflows"))?;
                let offset = usize::try_from(word(raw, 8)?)
                    .map_err(|_| ErrorAbiFault("V43 private bank read offset overflows"))?;
                let count = usize::try_from(word(raw, 16)?)
                    .map_err(|_| ErrorAbiFault("V43 private bank read length overflows"))?;
                need(
                    count <= ARENA_BYTES - 8,
                    "V43 private bank read exceeds its response span",
                )?;
                let end = offset
                    .checked_add(count)
                    .ok_or(ErrorAbiFault("V43 private bank read range overflows"))?;
                let bank = banks
                    .get(index)
                    .and_then(Option::as_ref)
                    .ok_or(ErrorAbiFault(
                        "V43 private bank read selected an unallocated span",
                    ))?;
                let selected = bank.0.get(offset..end).ok_or(ErrorAbiFault(
                    "V43 private bank read exceeds its allocation",
                ))?;
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(selected);
                out
            }
            _ => {
                return Err(
                    ErrorAbiFault("V43 native program requested a non-read operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            completed_reads += 1;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V43 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean() && !finished.cleanup_started,
            "V43 native success abandoned its read transaction or cleanup failed",
        )?;
        need(
            finished.retained.is_none(),
            "V43 success would discard an original physical error",
        )?;
        need(
            completed_reads == 2 && owner_calls == 1,
            "V43 success omitted its two read snapshots",
        )?;
        need(
            word(&coordinate.0, 24)? == 321,
            "V43 success extent differs",
        )?;
        return coordinate.0[4096..4417]
            .try_into()
            .map_err(|_| ErrorAbiFault("V43 result extent differs").into());
    }
    let packet = &coordinate.0[4200..4264];
    need(
        word(packet, 48)? == 0,
        "V43 read-only failure claimed a durable commit phase",
    )?;
    Err(Failure::Original(decode_error(
        packet,
        &mut finished.retained,
    )?))
}
