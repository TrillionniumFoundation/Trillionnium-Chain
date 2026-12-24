//! Read-only borrowed-connection carrier for the complete V44 public value.
//! HIA selects the snapshot, recovery fence, record and all nine result fields.
use super::{
    decode_error, invoke, io, need, private_bank, word, Arena, Connection, ErrorAbiFault, Failure,
    Fence, Provider, ARENA_BYTES, FOLD_STEP, REQUEST_AT,
};

extern "C" {
    fn trnm_g44_readback_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

pub struct ReadbackRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
    pub record: [u8; 32],
    pub fence: Option<Fence>,
}

pub struct ReadbackExecution<E> {
    /// The exact concatenated Borsh bytes of the nine public fields.
    pub result: Result<Vec<u8>, Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

fn packet(request: &ReadbackRequest<'_>) -> Result<Vec<u8>, ErrorAbiFault> {
    let mut out = Vec::new();
    out.try_reserve_exact(260)
        .map_err(|_| ErrorAbiFault("V44 private request allocation failed"))?;
    out.extend(b"GQ44\x01\0\0\0");
    out.extend(request.journal);
    out.extend(request.configuration);
    out.extend(9u64.to_le_bytes());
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

/// Borrow the original shared connection without an owner callback capability.
pub fn execute_readback<E>(
    connection: &Connection,
    request: ReadbackRequest<'_>,
) -> ReadbackExecution<E> {
    let mut lifecycle = None;
    let result = execute_inner(connection, request, &mut lifecycle);
    ReadbackExecution { result, lifecycle }
}

fn execute_inner<E>(
    connection: &Connection,
    request: ReadbackRequest<'_>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<Vec<u8>, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V44 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new_readonly(connection);
    let mut completed_reads = 0usize;
    let mut response = packet(&request)?;
    let terminal = loop {
        let code = invoke(
            trnm_g44_readback_step,
            &response,
            &mut coordinate,
            &mut state,
        )?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V44 native readback reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V44 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V44 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V44 native request exceeds its private arena",
        ))?;
        response = match action {
            1..=13 => provider.invoke_readonly(action, raw)?,
            32 => {
                let mut code = invoke(FOLD_STEP, raw, &mut state, private_bank(&mut banks, 0)?)?;
                if code == 198 {
                    let index = usize::try_from(word(&state.0, 456)?)
                        .map_err(|_| ErrorAbiFault("V44 private bank index overflows"))?;
                    code = invoke(
                        FOLD_STEP,
                        &3u64.to_le_bytes(),
                        &mut state,
                        private_bank(&mut banks, index)?,
                    )?;
                    need(
                        code != 198,
                        "V44 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            34 => {
                need(raw.len() == 24, "V44 private bank read extent differs")?;
                let index = usize::try_from(word(raw, 0)?)
                    .map_err(|_| ErrorAbiFault("V44 private bank read index overflows"))?;
                let offset = usize::try_from(word(raw, 8)?)
                    .map_err(|_| ErrorAbiFault("V44 private bank read offset overflows"))?;
                let count = usize::try_from(word(raw, 16)?)
                    .map_err(|_| ErrorAbiFault("V44 private bank read length overflows"))?;
                need(
                    count <= ARENA_BYTES - 8,
                    "V44 private bank read exceeds its response span",
                )?;
                let end = offset
                    .checked_add(count)
                    .ok_or(ErrorAbiFault("V44 private bank read range overflows"))?;
                let bank = banks
                    .get(index)
                    .and_then(Option::as_ref)
                    .ok_or(ErrorAbiFault(
                        "V44 private bank read selected an unallocated span",
                    ))?;
                let selected = bank.0.get(offset..end).ok_or(ErrorAbiFault(
                    "V44 private bank read exceeds its allocation",
                ))?;
                let mut out = 0u64.to_le_bytes().to_vec();
                out.extend(selected);
                out
            }
            _ => {
                return Err(
                    ErrorAbiFault("V44 native program requested a non-read operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            completed_reads += 1;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V44 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean() && !finished.cleanup_started,
            "V44 native success abandoned its read transaction or cleanup failed",
        )?;
        need(
            finished.retained.is_none(),
            "V44 success would discard an original physical error",
        )?;
        need(
            completed_reads == 1,
            "V44 success omitted its one complete read snapshot",
        )?;
        let extent = usize::try_from(word(&coordinate.0, 24)?)
            .map_err(|_| ErrorAbiFault("V44 public extent overflows the host"))?;
        need((720..=6221).contains(&extent), "V44 public extent differs")?;
        let raw = &coordinate.0[4096..4096 + extent];
        let body_bytes = u32::from_le_bytes(
            raw[4..8]
                .try_into()
                .map_err(|_| ErrorAbiFault("V44 public body extent differs"))?,
        );
        need(
            &raw[..4] == b"GB44" && body_bytes as usize == extent - 112,
            "V44 public magic or body extent differs",
        )?;
        need(
            &raw[8..40] == request.journal
                && raw[80..112] == request.record
                && word(raw, 40)? == word(&state.0, 40)?
                && raw[48..80] == state.0[64..96],
            "V44 public value does not bind its admitted snapshot and requested record",
        )?;
        let mut body = Vec::new();
        body.try_reserve_exact(extent - 112)
            .map_err(|_| ErrorAbiFault("V44 public body allocation failed"))?;
        body.extend(&raw[112..]);
        return Ok(body);
    }
    let packet = &coordinate.0[4200..4264];
    need(
        word(packet, 48)? == 0,
        "V44 read-only failure claimed a durable commit phase",
    )?;
    Err(Failure::Original(decode_error(
        packet,
        &mut finished.retained,
    )?))
}
