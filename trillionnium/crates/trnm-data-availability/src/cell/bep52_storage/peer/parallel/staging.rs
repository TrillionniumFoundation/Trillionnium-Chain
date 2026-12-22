//! One peer owns each unverified original chunk until completion or refusal.
//! Queued requests are distinguished from fully written requests; guessed,
//! duplicate or cross-peer responses never acquire publication authority.

use std::collections::BTreeMap;

use super::*;

struct PendingRequest {
    length: u32,
    deadline: Instant,
    issued: bool,
}

pub(super) struct ChunkStaging {
    pub(super) index: u32,
    pub(super) digest: CellDigestV1,
    pub(super) bytes: Vec<u8>,
    pending: BTreeMap<u32, PendingRequest>,
    next_begin: u32,
    received: u32,
    choke_deadline: Option<Instant>,
}

impl ChunkStaging {
    pub(super) fn new(
        index: u32,
        digest: CellDigestV1,
        size: u32,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Self> {
        require(
            size > 0 && size <= crate::cell::MAX_CHUNK_BYTES,
            "BEP52 parallel original chunk size",
        )?;
        Ok(Self {
            index,
            digest,
            bytes: vec![0; size as usize],
            pending: BTreeMap::new(),
            next_begin: 0,
            received: 0,
            choke_deadline: Some(session.request_deadline()?),
        })
    }

    pub(super) fn next_request(
        &mut self,
        state: &PeerState,
        window: CellBep52StorageRequestWindowV1,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Option<(u32, Vec<u8>)>> {
        if state.choked
            || self.pending.len() == window.maximum()
            || self.next_begin == self.bytes.len() as u32
        {
            return Ok(None);
        }
        self.choke_deadline = None;
        let begin = self.next_begin;
        let length = (self.bytes.len() as u32 - begin).min(CELL_BEP52_LEAF_BYTES_V2);
        let deadline = session.request_deadline()?;
        self.pending.insert(
            begin,
            PendingRequest {
                length,
                deadline,
                issued: false,
            },
        );
        self.next_begin += length;
        Ok(Some((begin, block_request(6, self.index, begin, length))))
    }

    pub(super) fn mark_issued(&mut self, begin: u32) -> CellResultV1<()> {
        let request = self
            .pending
            .get_mut(&begin)
            .ok_or(CellErrorV1::Invalid("BEP52 parallel issued coordinate"))?;
        require(!request.issued, "BEP52 parallel duplicate issue")?;
        request.issued = true;
        Ok(())
    }

    /// Read only existing timers; this never initializes a new choke episode.
    pub(super) fn existing_deadline(&self) -> Option<Instant> {
        self.pending
            .values()
            .map(|request| request.deadline)
            .min()
            .or(self.choke_deadline)
    }

    /// Every read/write is bounded by the earliest original outstanding
    /// deadline, including queued requests. Control traffic never renews it.
    pub(super) fn deadline(
        &mut self,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Instant> {
        if let Some(deadline) = self.pending.values().map(|request| request.deadline).min() {
            return Ok(deadline);
        }
        if let Some(deadline) = self.choke_deadline {
            return Ok(deadline);
        }
        let deadline = session.request_deadline()?;
        self.choke_deadline = Some(deadline);
        Ok(deadline)
    }

    pub(super) fn accept(
        &mut self,
        body: &[u8],
        state: &mut PeerState,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<()> {
        match body.first().copied() {
            Some(7) => {
                require(body.len() >= 9, "BEP52 parallel piece header")?;
                require(
                    read_u32(&body[1..5]) == self.index,
                    "BEP52 parallel piece index",
                )?;
                let begin = read_u32(&body[5..9]);
                let request = self.pending.get(&begin).ok_or(CellErrorV1::Invalid(
                    "BEP52 parallel unsolicited/duplicate piece",
                ))?;
                require(
                    request.issued,
                    "BEP52 parallel response before request issue",
                )?;
                require(
                    body.len() == 9 + request.length as usize,
                    "BEP52 parallel piece length",
                )?;
                session.check(request.deadline)?;
                let end = begin + request.length;
                self.bytes[begin as usize..end as usize].copy_from_slice(&body[9..]);
                self.received += request.length;
                self.pending.remove(&begin);
            }
            Some(16) => {
                let (index, begin, length) = parse_block_request(body)?;
                let request = self
                    .pending
                    .get(&begin)
                    .ok_or(CellErrorV1::Invalid("BEP52 parallel reject correlation"))?;
                require(
                    index == self.index && length == request.length && request.issued,
                    "BEP52 parallel reject correlation",
                )?;
                return Err(CellErrorV1::Invalid("BEP52 parallel request rejected"));
            }
            _ => state.control(body)?,
        }
        Ok(())
    }

    pub(super) fn complete(&self) -> bool {
        self.received == self.bytes.len() as u32
            && self.next_begin == self.received
            && self.pending.is_empty()
    }
}
