//! Internal nonblocking frame cursors. All peers debit the same session.
//!
//! The caller must set the socket nonblocking before constructing a cursor.
//! Partial headers/bodies and partially written frames retain actual byte costs.

use super::*;

#[derive(Default)]
pub(in crate::cell) struct IncomingFrame {
    header: [u8; 4],
    header_bytes: usize,
    body: Option<Vec<u8>>,
    body_bytes: usize,
    admitted: bool,
}

impl IncomingFrame {
    /// One bounded socket read. A complete frame is returned with a fresh
    /// cursor; otherwise `progress` says whether actual bytes were received.
    pub(in crate::cell) fn step(
        &mut self,
        stream: &mut TcpStream,
        session: &mut CellBep52PeerSessionV1,
        deadline: Instant,
    ) -> CellResultV1<(Option<Vec<u8>>, bool)> {
        session.check(deadline)?;
        if !self.admitted {
            session.frame(false)?;
            self.admitted = true;
        }
        if self.header_bytes < self.header.len() {
            let count = read_available(
                stream,
                &mut self.header[self.header_bytes..],
                session,
                deadline,
            )?;
            self.header_bytes += count;
            if self.header_bytes < self.header.len() {
                return Ok((None, count > 0));
            }
            let length = u32::from_be_bytes(self.header) as usize;
            require(
                length <= MAX_CELL_BEP52_PEER_FRAME_BYTES_V1,
                "BEP52 frame size",
            )?;
            require(
                length as u64 <= session.limits.max_received_bytes - session.usage.received_bytes,
                "BEP52 receive byte budget",
            )?;
            self.body = Some(vec![0; length]);
            if length > 0 {
                return Ok((None, true));
            }
        }
        let body = self.body.as_mut().unwrap();
        let count = if self.body_bytes < body.len() {
            read_available(stream, &mut body[self.body_bytes..], session, deadline)?
        } else {
            0
        };
        self.body_bytes += count;
        if self.body_bytes == body.len() {
            let body = self.body.take().unwrap();
            *self = Self::default();
            return Ok((Some(body), true));
        }
        Ok((None, count > 0))
    }
}

pub(in crate::cell) struct OutgoingFrame {
    bytes: Vec<u8>,
    written: usize,
}

impl OutgoingFrame {
    /// The fixed protocol handshake is not a length-prefixed peer message.
    #[cfg(unix)]
    pub(in crate::cell) fn handshake(bytes: [u8; 68]) -> Self {
        Self {
            bytes: bytes.to_vec(),
            written: 0,
        }
    }

    pub(in crate::cell) fn new(
        body: &[u8],
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Self> {
        require(
            body.len() <= MAX_CELL_BEP52_PEER_FRAME_BYTES_V1,
            "BEP52 frame size",
        )?;
        session.frame(true)?;
        let mut bytes = Vec::with_capacity(4 + body.len());
        bytes.extend_from_slice(&(body.len() as u32).to_be_bytes());
        bytes.extend_from_slice(body);
        Ok(Self { bytes, written: 0 })
    }

    /// One bounded socket write, returning (complete, made byte progress).
    pub(in crate::cell) fn step(
        &mut self,
        stream: &mut TcpStream,
        session: &mut CellBep52PeerSessionV1,
        deadline: Instant,
    ) -> CellResultV1<(bool, bool)> {
        session.check(deadline)?;
        let allowance = (session.limits.max_sent_bytes - session.usage.sent_bytes)
            .min((self.bytes.len() - self.written) as u64) as usize;
        require(allowance > 0, "BEP52 send byte budget")?;
        match normal_phase_io!(
            SocketWrite,
            stream.write(&self.bytes[self.written..self.written + allowance])
        ) {
            Ok(0) => Err(io::Error::new(io::ErrorKind::WriteZero, "BEP52 write stopped").into()),
            Ok(count) => {
                session.usage.sent_bytes += count as u64;
                self.written += count;
                session.check(deadline)?;
                Ok((self.written == self.bytes.len(), true))
            }
            Err(error) if nonblocking_retry(&error) => Ok((false, false)),
            Err(error) => Err(error.into()),
        }
    }
}

pub(in crate::cell) fn read_available(
    stream: &mut TcpStream,
    bytes: &mut [u8],
    session: &mut CellBep52PeerSessionV1,
    deadline: Instant,
) -> CellResultV1<usize> {
    session.check(deadline)?;
    let allowance = (session.limits.max_received_bytes - session.usage.received_bytes)
        .min(bytes.len() as u64) as usize;
    require(allowance > 0, "BEP52 receive byte budget")?;
    match normal_phase_io!(SocketRead, stream.read(&mut bytes[..allowance])) {
        Ok(0) => Err(io::Error::new(io::ErrorKind::UnexpectedEof, "BEP52 partial frame").into()),
        Ok(count) => {
            session.usage.received_bytes += count as u64;
            session.check(deadline)?;
            Ok(count)
        }
        Err(error) if nonblocking_retry(&error) => Ok(0),
        Err(error) => Err(error.into()),
    }
}

fn nonblocking_retry(error: &io::Error) -> bool {
    matches!(
        error.kind(),
        io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
    )
}
