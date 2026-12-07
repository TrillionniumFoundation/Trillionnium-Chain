//! Bounded native-wire request scheduling; no content or publication authority.
use std::collections::BTreeMap;

use super::*;

pub const MAX_CELL_BEP52_REQUEST_WINDOW_V1: usize = 64;

/// Explicit local scheduling policy. It changes neither wire/metainfo identity
/// nor the one-original-chunk staging and complete verification requirements.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellBep52StorageRequestWindowV1 {
    maximum: usize,
}

impl CellBep52StorageRequestWindowV1 {
    pub fn new(maximum: usize) -> CellResultV1<Self> {
        require(
            (1..=MAX_CELL_BEP52_REQUEST_WINDOW_V1).contains(&maximum),
            "BEP52 storage request window",
        )?;
        Ok(Self { maximum })
    }

    pub fn maximum(self) -> usize {
        self.maximum
    }
}

struct PendingRequest {
    length: u32,
    deadline: Instant,
}

/// One private buffer is retained for the original chunk. Every outstanding
/// coordinate and timeout is fixed before its response is processed. Rejection
/// closes this peer, so responses for an abandoned chunk cannot enter another.
pub(super) fn receive_chunk(
    stream: &mut TcpStream,
    index: u32,
    size: u32,
    state: &mut PeerState,
    window: CellBep52StorageRequestWindowV1,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<Vec<u8>> {
    session.check(session.deadline())?;
    let mut bytes = vec![0; size as usize];
    let mut pending = BTreeMap::<u32, PendingRequest>::new();
    let mut next_begin = 0;
    let mut received = 0;
    let mut choke_deadline = None;
    while received < size {
        session.check(session.deadline())?;
        if !state.choked {
            choke_deadline = None;
        }
        while !state.choked && pending.len() < window.maximum && next_begin < size {
            let length = (size - next_begin).min(CELL_BEP52_LEAF_BYTES_V2);
            let deadline = session.request_deadline()?;
            let write_deadline = pending
                .values()
                .map(|request| request.deadline)
                .min()
                .map_or(deadline, |oldest| oldest.min(deadline));
            session.send_frame(
                stream,
                &block_request(6, index, next_begin, length),
                write_deadline,
            )?;
            pending.insert(next_begin, PendingRequest { length, deadline });
            next_begin += length;
        }
        let deadline = match pending.values().map(|request| request.deadline).min() {
            Some(deadline) => deadline,
            None => match choke_deadline {
                Some(deadline) => deadline,
                None => {
                    let deadline = session.request_deadline()?;
                    choke_deadline = Some(deadline);
                    deadline
                }
            },
        };
        let body = session.read_frame(stream, deadline, false)?.unwrap();
        match body.first().copied() {
            Some(7) => {
                require(body.len() >= 9, "BEP52 storage window piece header")?;
                require(
                    read_u32(&body[1..5]) == index,
                    "BEP52 storage window piece index",
                )?;
                let begin = read_u32(&body[5..9]);
                let request = pending.get(&begin).ok_or(CellErrorV1::Invalid(
                    "BEP52 storage window unsolicited/duplicate piece",
                ))?;
                require(
                    body.len() == 9 + request.length as usize,
                    "BEP52 storage window piece length",
                )?;
                session.check(request.deadline)?;
                let end = begin + request.length;
                bytes[begin as usize..end as usize].copy_from_slice(&body[9..]);
                received += request.length;
                pending.remove(&begin);
            }
            Some(16) => {
                let (rejected_index, begin, length) = parse_block_request(&body)?;
                let request = pending.get(&begin).ok_or(CellErrorV1::Invalid(
                    "BEP52 storage window reject correlation",
                ))?;
                require(
                    rejected_index == index && length == request.length,
                    "BEP52 storage window reject correlation",
                )?;
                return Err(CellErrorV1::Invalid(
                    "BEP52 storage window request rejected",
                ));
            }
            _ => state.control(&body)?,
        }
    }
    require(
        pending.is_empty() && next_begin == size,
        "BEP52 storage window complete request set",
    )?;
    session.check(session.deadline())?;
    Ok(bytes)
}
