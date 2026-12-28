//! Unix setup cursors. A slow connect, handshake or metadata reply cannot block
//! already metadata-verified suppliers. Every socket step uses the original owner.
//!
//! Apple targets configure close-on-exec after socket creation, before connect
//! or publication of the descriptor. This is not atomic with a concurrent
//! process-wide fork/exec; callers requiring that exclusion must serialize it.

use super::*;
use crate::cell::bep52_peer::read_available;
use rustix::{
    event::{poll, PollFd, PollFlags, Timespec},
    fd::OwnedFd,
    io::Errno,
    net::{connect, AddressFamily, SocketType},
};
use std::io;

#[cfg(not(target_vendor = "apple"))]
fn setup_socket(family: AddressFamily) -> rustix::io::Result<OwnedFd> {
    use rustix::net::{socket_with, SocketFlags};

    socket_with(
        family,
        SocketType::STREAM,
        SocketFlags::NONBLOCK | SocketFlags::CLOEXEC,
        None,
    )
}

#[cfg(target_vendor = "apple")]
fn setup_socket(family: AddressFamily) -> rustix::io::Result<OwnedFd> {
    use rustix::{
        fs::{fcntl_getfl, fcntl_setfl, OFlags},
        io::{fcntl_getfd, fcntl_setfd, FdFlags},
        net::socket,
    };

    // Apple has no SOCK_NONBLOCK/SOCK_CLOEXEC creation flags. Keep the sole
    // OwnedFd private until both settings succeed; any error drops it before
    // connect. Preserve all existing flags and introduce no raw descriptor.
    let socket = socket(family, SocketType::STREAM, None)?;
    fcntl_setfd(&socket, fcntl_getfd(&socket)? | FdFlags::CLOEXEC)?;
    fcntl_setfl(&socket, fcntl_getfl(&socket)? | OFlags::NONBLOCK)?;
    Ok(socket)
}

#[derive(Clone, Copy)]
enum Phase {
    Connecting,
    SendHandshake,
    ReceiveHandshake,
    SendExtension,
    ReceiveExtension,
    SendMetadata,
    ReceiveMetadata,
    SendInterested,
    Ready,
}

pub(super) struct PendingPeer {
    address: SocketAddr,
    stream: TcpStream,
    state: PeerState,
    incoming: IncomingFrame,
    outgoing: Option<OutgoingFrame>,
    phase: Phase,
    deadline: Instant,
    handshake: [u8; 68],
    handshake_received: [u8; 68],
    handshake_bytes: usize,
}

impl PendingPeer {
    pub(super) fn wait_target(&self) -> Option<(&TcpStream, PollFlags, Instant)> {
        let interest = match self.phase {
            Phase::Connecting => PollFlags::IN | PollFlags::OUT,
            Phase::SendHandshake
            | Phase::SendExtension
            | Phase::SendMetadata
            | Phase::SendInterested => PollFlags::OUT,
            Phase::ReceiveHandshake | Phase::ReceiveExtension | Phase::ReceiveMetadata => {
                PollFlags::IN
            }
            Phase::Ready => return None,
        };
        Some((&self.stream, interest, self.deadline))
    }

    fn start(
        binding: &CellBep52StorageBindingV2,
        address: SocketAddr,
        local_peer_id: [u8; 20],
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Self> {
        let deadline = session.request_deadline()?;
        let family = if address.is_ipv4() {
            AddressFamily::INET
        } else {
            AddressFamily::INET6
        };
        let socket = setup_socket(family).map_err(io::Error::from)?;
        match normal_phase_measure!(ConnectCall, connect(&socket, &address)) {
            Ok(()) | Err(Errno::INPROGRESS) => {}
            Err(error) => return Err(io::Error::from(error).into()),
        }
        // Safe ownership conversion: no raw descriptor reconstruction, clone,
        // background worker or second owner of this socket is introduced.
        let stream = TcpStream::from(socket);
        stream.set_nodelay(true)?;
        session.check(deadline)?;
        Ok(Self {
            address,
            stream,
            state: PeerState::new(binding.manifest().chunks().len()),
            incoming: IncomingFrame::default(),
            outgoing: None,
            phase: Phase::Connecting,
            deadline,
            handshake: handshake(binding, local_peer_id),
            handshake_received: [0; 68],
            handshake_bytes: 0,
        })
    }

    fn step(
        &mut self,
        binding: &CellBep52StorageBindingV2,
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<bool> {
        session.check(self.deadline)?;
        match self.phase {
            Phase::Connecting => {
                let mut descriptors = [PollFd::new(&self.stream, PollFlags::OUT)];
                let timeout = Timespec {
                    tv_sec: 0,
                    tv_nsec: 0,
                };
                match poll(&mut descriptors, Some(&timeout)) {
                    Ok(_) => {}
                    Err(Errno::INTR) => return Ok(false),
                    Err(error) => return Err(io::Error::from(error).into()),
                }
                session.check(self.deadline)?;
                let events = descriptors[0].revents();
                if events.is_empty() {
                    return Ok(false);
                }
                // Writability alone is not successful connection admission.
                // take_error reads SO_ERROR; peer_addr confirms a live endpoint.
                if let Some(error) = self.stream.take_error()? {
                    return Err(error.into());
                }
                require(
                    events.contains(PollFlags::OUT)
                        && !events.intersects(PollFlags::ERR | PollFlags::HUP | PollFlags::NVAL),
                    "BEP52 connect readiness failure",
                )?;
                require(
                    self.stream.peer_addr()? == self.address,
                    "BEP52 connected endpoint",
                )?;
                self.outgoing = Some(OutgoingFrame::handshake(self.handshake));
                self.phase = Phase::SendHandshake;
                Ok(true)
            }
            Phase::SendHandshake
            | Phase::SendExtension
            | Phase::SendMetadata
            | Phase::SendInterested => {
                let (complete, progress) = self.outgoing.as_mut().unwrap().step(
                    &mut self.stream,
                    session,
                    self.deadline,
                )?;
                if complete {
                    self.outgoing = None;
                    self.phase = match self.phase {
                        Phase::SendHandshake => Phase::ReceiveHandshake,
                        Phase::SendExtension => Phase::ReceiveExtension,
                        Phase::SendMetadata => Phase::ReceiveMetadata,
                        // Setup keeps its original phase deadline. Start the
                        // first choke episode only when this peer is serviced.
                        Phase::SendInterested => Phase::Ready,
                        _ => unreachable!(),
                    };
                }
                Ok(progress)
            }
            Phase::ReceiveHandshake => {
                let count = read_available(
                    &mut self.stream,
                    &mut self.handshake_received[self.handshake_bytes..],
                    session,
                    self.deadline,
                )?;
                self.handshake_bytes += count;
                if self.handshake_bytes == self.handshake_received.len() {
                    verify_storage_handshake(binding, &self.handshake_received)?;
                    self.outgoing = Some(OutgoingFrame::new(&extension_handshake(None), session)?);
                    self.phase = Phase::SendExtension;
                }
                Ok(count > 0)
            }
            Phase::ReceiveExtension | Phase::ReceiveMetadata => {
                let (body, progress) =
                    self.incoming
                        .step(&mut self.stream, session, self.deadline)?;
                if let Some(body) = body {
                    if matches!(self.phase, Phase::ReceiveExtension) && body.starts_with(&[20, 0]) {
                        let id = storage_metadata_extension(binding, &body[2..])?;
                        // This is the original metadata phase boundary. Partial
                        // frames and unrelated controls never renew the timer.
                        self.deadline = session.request_deadline()?;
                        self.outgoing = Some(OutgoingFrame::new(
                            &metadata_message(id, 0, 0, None, &[]),
                            session,
                        )?);
                        self.phase = Phase::SendMetadata;
                    } else if matches!(self.phase, Phase::ReceiveMetadata)
                        && body.starts_with(&[20, OUR_METADATA_ID])
                    {
                        if verify_storage_metadata(binding, &body[2..])? {
                            self.deadline = session.request_deadline()?;
                            self.outgoing = Some(OutgoingFrame::new(&[2], session)?);
                            self.phase = Phase::SendInterested;
                        }
                    } else {
                        self.state.control(&body)?;
                    }
                }
                Ok(progress)
            }
            Phase::Ready => Ok(false),
        }
    }

    fn into_active(self) -> ActivePeer {
        ActivePeer {
            address: self.address,
            stream: self.stream,
            state: self.state,
            incoming: self.incoming,
            outgoing: VecDeque::new(),
            chunk: None,
            choke_deadline: None,
        }
    }
}

pub(super) fn admit(
    binding: &CellBep52StorageBindingV2,
    peers: &[SocketAddr],
    local_peer_id: [u8; 20],
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<Vec<PendingPeer>> {
    let mut pending = Vec::new();
    for address in peers {
        if session.refused_peer(*address) {
            continue;
        }
        if !pending.is_empty() && !session.has_connection_allowance() {
            break;
        }
        session.connection()?;
        match PendingPeer::start(binding, *address, local_peer_id, session) {
            Ok(peer) => pending.push(peer),
            Err(error) => session.record_peer_refusal(*address, &error),
        }
        session.check(session.deadline())?;
    }
    Ok(pending)
}

pub(super) fn advance(
    pending: &mut Vec<PendingPeer>,
    active: &mut Vec<ActivePeer>,
    binding: &CellBep52StorageBindingV2,
    session: &mut CellBep52PeerSessionV1,
) -> CellResultV1<bool> {
    let mut progress = false;
    let mut position = 0;
    while position < pending.len() {
        let peer = &mut pending[position];
        match peer.step(binding, session) {
            Ok(made_progress) => {
                progress |= made_progress;
                if matches!(peer.phase, Phase::Ready) {
                    active.push(pending.remove(position).into_active());
                } else {
                    position += 1;
                }
            }
            Err(error) => {
                session.record_peer_refusal(peer.address, &error);
                pending.remove(position);
            }
        }
        session.check(session.deadline())?;
    }
    Ok(progress)
}

#[cfg(test)]
mod socket_configuration_tests {
    use super::*;
    use rustix::{
        fs::{fcntl_getfl, OFlags},
        io::{fcntl_getfd, FdFlags},
    };

    #[test]
    fn kernel_flags_are_nonblocking_and_cloexec_before_connect() {
        for family in [AddressFamily::INET, AddressFamily::INET6] {
            let socket = setup_socket(family).unwrap();
            assert!(fcntl_getfl(&socket).unwrap().contains(OFlags::NONBLOCK));
            assert!(fcntl_getfd(&socket).unwrap().contains(FdFlags::CLOEXEC));
        }
    }
}
