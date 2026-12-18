//! Borrowed read-only transport for the complete V45 journal checkpoint.
//! HIA performs replay, context hashing and checkpoint hashing before COMMIT.
use super::{
    decode_error, invoke, io, need, private_bank, word, Arena, Connection, ErrorAbiFault, Failure,
    Provider, FOLD_STEP, REQUEST_AT,
};

extern "C" {
    fn trnm_g45_checkpoint_step(
        input: *const u8,
        input_bytes: u64,
        coordinate: *mut u8,
        coordinate_bytes: u64,
        state: *mut u8,
        state_bytes: u64,
    ) -> u64;
}

pub struct CheckpointRequest<'a> {
    pub journal: &'a [u8; 32],
    pub configuration: &'a [u8; 100],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CheckpointValue {
    pub sequence: u64,
    pub root: [u8; 64],
}

pub struct CheckpointExecution<E> {
    pub result: Result<CheckpointValue, Failure<E>>,
    pub lifecycle: Option<io::Finished<E>>,
}

fn packet(request: &CheckpointRequest<'_>) -> Result<Vec<u8>, ErrorAbiFault> {
    let mut out = Vec::new();
    out.try_reserve_exact(148)
        .map_err(|_| ErrorAbiFault("V45 private request allocation failed"))?;
    out.extend(b"GC45\x01\0\0\0");
    out.extend(request.journal);
    out.extend(request.configuration);
    out.extend(10u64.to_le_bytes());
    Ok(out)
}

/// Read one actual snapshot through the caller's existing shared connection.
/// No owner capability or expected/committed recovery fence is accepted.
pub fn execute_checkpoint<E>(
    connection: &Connection,
    request: CheckpointRequest<'_>,
) -> CheckpointExecution<E> {
    let mut lifecycle = None;
    let result = execute_inner(connection, request, &mut lifecycle);
    CheckpointExecution { result, lifecycle }
}

fn execute_inner<E>(
    connection: &Connection,
    request: CheckpointRequest<'_>,
    lifecycle: &mut Option<io::Finished<E>>,
) -> Result<CheckpointValue, Failure<E>> {
    let mut coordinate = Arena::new()?;
    let mut state = Arena::new()?;
    let mut banks = Vec::new();
    banks
        .try_reserve_exact(46)
        .map_err(|_| ErrorAbiFault("V45 private bank directory allocation failed"))?;
    banks.resize_with(46, || None);
    let mut provider = Provider::new_readonly(connection);
    let mut completed_reads = 0usize;
    let mut response = packet(&request)?;
    let terminal = loop {
        let code = invoke(
            trnm_g45_checkpoint_step,
            &response,
            &mut coordinate,
            &mut state,
        )?;
        if code == 0 || code == 1 {
            break code;
        }
        need(
            code == 198,
            "V45 native checkpoint reported a private protocol fault",
        )?;
        let action = word(&coordinate.0, 8)?;
        let extent = usize::try_from(word(&coordinate.0, 16)?)
            .map_err(|_| ErrorAbiFault("V45 native request extent overflows the host"))?;
        let end = REQUEST_AT
            .checked_add(extent)
            .ok_or(ErrorAbiFault("V45 native request extent overflow"))?;
        let raw = coordinate.0.get(REQUEST_AT..end).ok_or(ErrorAbiFault(
            "V45 native request exceeds its private arena",
        ))?;
        response = match action {
            1..=5 | 7..=13 => provider.invoke_readonly(action, raw)?,
            32 => {
                let mut code = invoke(FOLD_STEP, raw, &mut state, private_bank(&mut banks, 0)?)?;
                if code == 198 {
                    let index = usize::try_from(word(&state.0, 456)?)
                        .map_err(|_| ErrorAbiFault("V45 private bank index overflows"))?;
                    code = invoke(
                        FOLD_STEP,
                        &3u64.to_le_bytes(),
                        &mut state,
                        private_bank(&mut banks, index)?,
                    )?;
                    need(
                        code != 198,
                        "V45 fold requested an unexpected second bank borrow",
                    )?;
                }
                u64::from(code).to_le_bytes().to_vec()
            }
            _ => {
                return Err(
                    ErrorAbiFault("V45 native program requested a non-read operation").into(),
                )
            }
        };
        if action == 7 && raw == b"COMMIT" && word(&response, 0)? == 0 {
            completed_reads += 1;
        }
    };
    *lifecycle = Some(provider.finish());
    let finished = lifecycle.as_mut().ok_or(ErrorAbiFault(
        "V45 provider completion observation disappeared",
    ))?;
    if terminal == 0 {
        need(
            finished.lifecycle_clean() && !finished.cleanup_started,
            "V45 native success abandoned its read transaction or cleanup failed",
        )?;
        need(
            finished.retained.is_none(),
            "V45 success would discard an original physical error",
        )?;
        need(
            completed_reads == 1,
            "V45 success omitted its one complete read snapshot",
        )?;
        need(
            word(&coordinate.0, 0)? == 997 && word(&coordinate.0, 24)? == 72,
            "V45 checkpoint completion phase or output extent differs",
        )?;
        let raw = &coordinate.0[4096..4168];
        let root = raw[8..72]
            .try_into()
            .map_err(|_| ErrorAbiFault("V45 checkpoint root extent differs"))?;
        return Ok(CheckpointValue {
            sequence: word(raw, 0)?,
            root,
        });
    }
    let packet = &coordinate.0[4200..4264];
    need(
        word(packet, 48)? == 0,
        "V45 read-only failure claimed a durable commit phase",
    )?;
    Err(Failure::Original(decode_error(
        packet,
        &mut finished.retained,
    )?))
}
