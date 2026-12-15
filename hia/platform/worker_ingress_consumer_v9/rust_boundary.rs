//! Rust owns buffers and copies UTF-8 results; HIA measures and selects values.
use super::{records::RecordsView, BoundaryError};

unsafe extern "C" {
    fn trnm_worker_persisted_ack_measure_hia_v2(
        input: *const u8,
        input_bytes: u64,
        output: *mut u8,
        output_bytes: u64,
        workspace: *mut u8,
        workspace_bytes: u64,
    ) -> u64;
    fn trnm_worker_persisted_ack_select_hia_v2(
        input: *const u8,
        input_bytes: u64,
        output: *mut u8,
        output_bytes: u64,
        workspace: *mut u8,
        workspace_bytes: u64,
    ) -> u64;
}

#[derive(Debug, PartialEq, Eq)]
pub struct PersistedHashes {
    pub commit_tx_hash: Option<String>,
    pub reveal_tx_hash: Option<String>,
}

fn require(condition: bool, message: &'static str) -> Result<(), BoundaryError> {
    if condition {
        Ok(())
    } else {
        Err(BoundaryError::Protocol(message))
    }
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, BoundaryError> {
    let end = offset.checked_add(8).ok_or(BoundaryError::Protocol(
        "Persisted Ack word offset overflow",
    ))?;
    let slice = bytes.get(offset..end).ok_or(BoundaryError::Protocol(
        "Persisted Ack word exceeds its output",
    ))?;
    Ok(u64::from_le_bytes(slice.try_into().map_err(|_| {
        BoundaryError::Protocol("Persisted Ack word width differs")
    })?))
}

fn completed(status: u64) -> Result<(), BoundaryError> {
    require(status >> 32 == 0, "Persisted Ack HIA buffer ABI refused")?;
    match status as u32 {
        0 => Ok(()),
        0xffff_fffa => Err(BoundaryError::Protocol(
            "Persisted Ack original error behavior remains unqualified",
        )),
        0xffff_fffb => Err(BoundaryError::Protocol(
            "Persisted Ack HIA workspace measurement differs",
        )),
        0xffff_fffe => Err(BoundaryError::Protocol(
            "Persisted Ack HIA fixed output capacity differs",
        )),
        _ => Err(BoundaryError::Protocol(
            "Persisted Ack HIA complete view admission refused",
        )),
    }
}

fn owned_text(bytes: &[u8]) -> Result<String, BoundaryError> {
    let text = std::str::from_utf8(bytes)
        .map_err(|_| BoundaryError::Protocol("Persisted Ack HIA result contains invalid UTF-8"))?;
    let mut result = String::new();
    result
        .try_reserve_exact(text.len())
        .map_err(|_| BoundaryError::Protocol("Persisted Ack result allocation failed"))?;
    result.push_str(text);
    Ok(result)
}

fn value(input: &[u8], descriptor: &[u8]) -> Result<Option<String>, BoundaryError> {
    require(
        descriptor.len() == 160,
        "Persisted Ack descriptor width differs",
    )?;
    require(
        word(descriptor, 24)? == 0,
        "Persisted Ack descriptor reserved word differs",
    )?;
    let tag = word(descriptor, 0)?;
    let offset = word(descriptor, 8)?;
    let length = word(descriptor, 16)?;
    match tag {
        0 => {
            require(
                descriptor.iter().all(|byte| *byte == 0),
                "Persisted Ack absent value has bytes",
            )?;
            Ok(None)
        }
        1 => {
            require(
                offset == 0 && (8..=128).contains(&length),
                "Persisted Ack inline extent differs",
            )?;
            let end = 32 + length as usize;
            require(
                descriptor[end..].iter().all(|byte| *byte == 0),
                "Persisted Ack inline padding differs",
            )?;
            Ok(Some(owned_text(&descriptor[32..end])?))
        }
        2 => {
            require(
                length != 0 && descriptor[32..].iter().all(|byte| *byte == 0),
                "Persisted Ack borrowed descriptor differs",
            )?;
            let start = usize::try_from(offset).map_err(|_| {
                BoundaryError::Protocol("Persisted Ack borrowed offset exceeds address width")
            })?;
            let length = usize::try_from(length).map_err(|_| {
                BoundaryError::Protocol("Persisted Ack borrowed length exceeds address width")
            })?;
            let end = start.checked_add(length).ok_or(BoundaryError::Protocol(
                "Persisted Ack borrowed extent overflows",
            ))?;
            let bytes = input.get(start..end).ok_or(BoundaryError::Protocol(
                "Persisted Ack borrowed extent exceeds its owner",
            ))?;
            Ok(Some(owned_text(bytes)?))
        }
        _ => Err(BoundaryError::Protocol(
            "Persisted Ack descriptor tag differs",
        )),
    }
}

/// Both native calls borrow the same complete, immutable typed owner. HIA alone
/// measures matching values, resolves reverse record order and normalizes text.
/// Owned results are copied before this function releases its view borrow.
pub fn for_task(view: &RecordsView<'_>, task_id: u64) -> Result<PersistedHashes, BoundaryError> {
    let input = view.as_wire();
    let mut measured = [0u8; 32];
    measured[..8].copy_from_slice(&task_id.to_le_bytes());
    let mut unused = [0u8; 1];
    // SAFETY: the live owner's immutable view, fixed output and unused workspace
    // are disjoint. The measurement kernel receives a zero workspace length.
    completed(unsafe {
        trnm_worker_persisted_ack_measure_hia_v2(
            input.as_ptr(),
            input.len() as u64,
            measured.as_mut_ptr(),
            measured.len() as u64,
            unused.as_mut_ptr(),
            0,
        )
    })?;
    require(
        word(&measured, 0)? == task_id && &measured[8..16] == b"WJPAM02\0",
        "Persisted Ack measurement response differs",
    )?;
    let capacity = word(&measured, 24)?;
    let expected = word(&measured, 16)?
        .checked_mul(4)
        .and_then(|bytes| bytes.checked_add(2440));
    require(
        expected == Some(capacity),
        "Persisted Ack measured workspace arithmetic differs",
    )?;
    let capacity = usize::try_from(capacity)
        .map_err(|_| BoundaryError::Protocol("Persisted Ack workspace exceeds address width"))?;
    let mut workspace = Vec::new();
    workspace
        .try_reserve_exact(capacity)
        .map_err(|_| BoundaryError::Protocol("Persisted Ack workspace allocation failed"))?;
    workspace.resize(capacity, 0u8);
    let mut selected = [0u8; 336];
    selected[..8].copy_from_slice(&task_id.to_le_bytes());
    // SAFETY: the same immutable view remains borrowed, and fixed output and
    // measured workspace are disjoint live allocations of their stated sizes.
    completed(unsafe {
        trnm_worker_persisted_ack_select_hia_v2(
            input.as_ptr(),
            input.len() as u64,
            selected.as_mut_ptr(),
            selected.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    })?;
    require(
        word(&selected, 0)? == task_id && &selected[8..16] == b"WJPAK02\0",
        "Persisted Ack selection response differs",
    )?;
    Ok(PersistedHashes {
        commit_tx_hash: value(input, &selected[16..176])?,
        reveal_tx_hash: value(input, &selected[176..336])?,
    })
}
