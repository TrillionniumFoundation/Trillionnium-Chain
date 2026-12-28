//! Explicit bounded Unix wait over the original owned nonblocking sockets.
//! Notifications are hints. Original steps retain byte and frame accounting,
//! request/choke deadlines, validation and publication responsibility.

use super::*;
use rustix::{
    event::{poll, PollFd, PollFlags, Timespec},
    io::Errno,
};
use std::io;

const MAX_WAIT: Duration = Duration::from_millis(1);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellBep52StorageWaitKindV1 {
    BoundedSleep1ms,
    SocketReadiness1ms,
}

impl CellBep52StorageWaitKindV1 {
    pub fn name(self) -> &'static str {
        match self {
            Self::BoundedSleep1ms => "bounded-sleep-1ms-v1",
            Self::SocketReadiness1ms => "socket-readiness-1ms-with-cooldown-v1",
        }
    }
}

/// These names belong to a fresh R9 observation schema, not the R8 phase bank.
pub const CELL_BEP52_IDLE_WAIT_COUNT_NAMES_V1: [&str; 15] = [
    "idle_wait_calls",
    "sleep_calls",
    "guard_sleep_calls",
    "poll_calls",
    "poll_ready_returns",
    "poll_early_ready_returns",
    "poll_timeout_returns",
    "poll_interrupted_returns",
    "poll_other_errors",
    "peer_deadline_due_skips",
    "ready_fd_events",
    "error_fd_events",
    "hangup_fd_events",
    "invalid_fd_events",
    "cpu_clock_failures",
];

#[derive(Clone, Copy)]
enum Count {
    Calls,
    Sleep,
    GuardSleep,
    Poll,
    Ready,
    EarlyReady,
    Timeout,
    Interrupted,
    Error,
    PeerDeadlineDue,
    ReadyFds,
    ErrorFds,
    HangupFds,
    InvalidFds,
    CpuClockFailure,
}

pub struct CellBep52StorageWaitReportV1 {
    pub(super) kind: CellBep52StorageWaitKindV1,
    pub(super) counts: [Option<u64>; 15],
    /// Whole helper scope, including descriptor projection and owner checks.
    /// This is not an exclusive kernel-sleep or exclusive syscall measurement.
    pub(super) wall_ns: Option<u64>,
    pub(super) thread_cpu_ns: Option<u64>,
    pub(super) maximum_fds: usize,
}

impl CellBep52StorageWaitReportV1 {
    fn add(&mut self, count: Count, value: u64) {
        let slot = &mut self.counts[count as usize];
        *slot = slot.and_then(|old| old.checked_add(value));
    }

    pub fn json(&self) -> serde_json::Value {
        let counts: serde_json::Map<String, serde_json::Value> =
            CELL_BEP52_IDLE_WAIT_COUNT_NAMES_V1
                .iter()
                .zip(self.counts)
                .map(|(name, count)| ((*name).to_owned(), serde_json::json!(count)))
                .collect();
        serde_json::json!({
            "schema": "trnm-bep52-idle-wait-observation-v1",
            "wait_kind": self.kind.name(),
            "counts": counts,
            "wall_ns": self.wall_ns,
            "thread_cpu_ns": self.thread_cpu_ns,
            "maximum_fds": self.maximum_fds,
            "maximum_requested_wait_ns": 1_000_000,
            "legacy_no_progress_sleep_applicable": false,
            "scope": "whole idle helper; projection and owner checks included; current thread",
            "measurement_cost_subtracted": false,
            "complete": self.complete(),
        })
    }

    pub fn complete(&self) -> bool {
        self.counts.iter().all(Option::is_some)
            && self.counts[Count::CpuClockFailure as usize] == Some(0)
            && self.wall_ns.is_some()
            && self.thread_cpu_ns.is_some()
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Outcome {
    PeerDeadlineDue,
    Slept,
    GuardSlept,
    Ready,
    TimedOut,
    Interrupted,
}

pub struct CellBep52StorageWaitV1 {
    observation: CellBep52StorageWaitReportV1,
    schedule: CellBep52StorageServiceScheduleV1,
    /// A fast notification followed by another entirely unproductive round
    /// earns no second immediate poll before this original slice boundary.
    retry_not_before: Option<Instant>,
}

impl CellBep52StorageWaitV1 {
    pub fn new(
        schedule: CellBep52StorageServiceScheduleV1,
        kind: CellBep52StorageWaitKindV1,
    ) -> Self {
        Self {
            observation: CellBep52StorageWaitReportV1 {
                kind,
                counts: [Some(0); 15],
                wall_ns: Some(0),
                thread_cpu_ns: Some(0),
                maximum_fds: 0,
            },
            schedule,
            retry_not_before: None,
        }
    }

    pub fn report(&self) -> &CellBep52StorageWaitReportV1 {
        &self.observation
    }

    pub fn schedule(&self) -> CellBep52StorageServiceScheduleV1 {
        self.schedule
    }

    /// Call only for progress reported by original setup/data/publication.
    /// A readiness notification itself must never call this method.
    pub(super) fn original_progress(&mut self) {
        self.retry_not_before = None;
    }

    pub(super) fn wait(
        &mut self,
        active: &[ActivePeer],
        pending: &[setup::PendingPeer],
        session: &mut CellBep52PeerSessionV1,
    ) -> CellResultV1<Outcome> {
        self.wait_with_poll(active, pending, session, |fds, timeout| {
            poll(fds, Some(timeout))
        })
    }

    fn wait_with_poll<'fd>(
        &mut self,
        active: &'fd [ActivePeer],
        pending: &'fd [setup::PendingPeer],
        session: &mut CellBep52PeerSessionV1,
        poll_call: impl FnOnce(&mut [PollFd<'fd>], &Timespec) -> rustix::io::Result<usize>,
    ) -> CellResultV1<Outcome> {
        let wall_start = Instant::now();
        let cpu_start = cpu_ns();
        self.observation.add(Count::Calls, 1);
        let result = self.wait_inner(active, pending, session, poll_call);
        let cpu_end = cpu_ns();
        let wall_end = Instant::now();
        if matches!(&result, Ok((Outcome::Ready, until)) if wall_end < *until) {
            self.observation.add(Count::EarlyReady, 1);
        }
        let elapsed = wall_end
            .checked_duration_since(wall_start)
            .and_then(|value| u64::try_from(value.as_nanos()).ok());
        self.observation.wall_ns = self
            .observation
            .wall_ns
            .zip(elapsed)
            .and_then(|(old, value)| old.checked_add(value));
        let cpu = cpu_start
            .zip(cpu_end)
            .and_then(|(start, end)| end.checked_sub(start));
        if cpu.is_none() {
            self.observation.add(Count::CpuClockFailure, 1);
        }
        self.observation.thread_cpu_ns = self
            .observation
            .thread_cpu_ns
            .zip(cpu)
            .and_then(|(old, value)| old.checked_add(value));
        result.map(|(outcome, _)| outcome)
    }

    fn wait_inner<'fd>(
        &mut self,
        active: &'fd [ActivePeer],
        pending: &'fd [setup::PendingPeer],
        session: &mut CellBep52PeerSessionV1,
        poll_call: impl FnOnce(&mut [PollFd<'fd>], &Timespec) -> rustix::io::Result<usize>,
    ) -> CellResultV1<(Outcome, Instant)> {
        session.check(session.deadline())?;
        let mut targets: [Option<Target<'fd>>; MAX_CELL_BEP52_PARALLEL_PEERS_V1] =
            [None; MAX_CELL_BEP52_PARALLEL_PEERS_V1];
        let mut count = 0;
        let mut earliest = session.deadline();
        {
            let mut push = |target: Target<'fd>| -> CellResultV1<()> {
                require(count < targets.len(), "BEP52 idle descriptor bound")?;
                earliest = earliest.min(target.deadline);
                targets[count] = Some(target);
                count += 1;
                Ok(())
            };
            for peer in active {
                let mut deadline = session.deadline();
                if let Some(value) = peer.choke_deadline {
                    deadline = deadline.min(value);
                }
                if let Some(value) = peer
                    .chunk
                    .as_ref()
                    .and_then(ChunkStaging::existing_deadline)
                {
                    deadline = deadline.min(value);
                }
                let interest = if peer.outgoing.is_empty() {
                    PollFlags::IN
                } else {
                    PollFlags::IN | PollFlags::OUT
                };
                push(Target {
                    stream: &peer.stream,
                    interest,
                    deadline,
                })?;
            }
            for peer in pending {
                let (stream, interest, deadline) = peer
                    .wait_target()
                    .ok_or(CellErrorV1::Invalid("BEP52 unadvanced ready setup peer"))?;
                push(Target {
                    stream,
                    interest,
                    deadline,
                })?;
            }
        }
        require(count > 0, "BEP52 idle wait without retained sockets")?;
        self.observation.maximum_fds = self.observation.maximum_fds.max(count);
        let first = targets[0].as_ref().unwrap();
        let mut descriptors: [PollFd<'_>; MAX_CELL_BEP52_PARALLEL_PEERS_V1] =
            std::array::from_fn(|_| PollFd::new(first.stream, PollFlags::empty()));
        for (slot, target) in descriptors
            .iter_mut()
            .zip(targets[..count].iter().flatten())
        {
            *slot = PollFd::new(target.stream, target.interest);
        }
        // Read only already-established deadlines. Never call request_deadline
        // or the mutable ChunkStaging::deadline merely to prepare this wait.
        let now = Instant::now();
        if earliest <= now {
            self.retry_not_before = None;
            self.observation.add(Count::PeerDeadlineDue, 1);
            session.check(session.deadline())?;
            // A peer-local expiry returns to its existing refusal path.
            return Ok((Outcome::PeerDeadlineDue, now));
        }
        let (until, guard) = self.wait_limit(now, earliest.min(now + MAX_WAIT));
        let duration = until.saturating_duration_since(now);
        if self.observation.kind == CellBep52StorageWaitKindV1::BoundedSleep1ms || guard {
            self.observation.add(Count::Sleep, 1);
            if guard {
                self.observation.add(Count::GuardSleep, 1);
            }
            std::thread::sleep(duration);
            session.check(session.deadline())?;
            return Ok((
                if guard {
                    Outcome::GuardSlept
                } else {
                    Outcome::Slept
                },
                until,
            ));
        }
        let timeout = Timespec {
            tv_sec: 0,
            tv_nsec: duration.subsec_nanos().into(),
        };
        self.observation.add(Count::Poll, 1);
        let result = poll_call(&mut descriptors[..count], &timeout);
        let outcome = match result {
            Ok(0) => {
                self.observation.add(Count::Timeout, 1);
                Ok(Outcome::TimedOut)
            }
            Ok(_) => {
                self.observation.add(Count::Ready, 1);
                self.retry_not_before = Some(until);
                for fd in &descriptors[..count] {
                    let events = fd.revents();
                    self.observation
                        .add(Count::ReadyFds, u64::from(!events.is_empty()));
                    self.observation
                        .add(Count::ErrorFds, u64::from(events.contains(PollFlags::ERR)));
                    self.observation
                        .add(Count::HangupFds, u64::from(events.contains(PollFlags::HUP)));
                    self.observation.add(
                        Count::InvalidFds,
                        u64::from(events.contains(PollFlags::NVAL)),
                    );
                }
                Ok(Outcome::Ready)
            }
            Err(Errno::INTR) => {
                self.observation.add(Count::Interrupted, 1);
                self.retry_not_before = Some(until);
                Ok(Outcome::Interrupted)
            }
            Err(error) => {
                self.observation.add(Count::Error, 1);
                Err(io::Error::from(error).into())
            }
        };
        // Cancellation/global expiration stay global. Error/HUP/NVAL are only
        // hints; original setup/data steps still perform all admission and I/O.
        session.check(session.deadline())?;
        outcome.map(|value| (value, until))
    }

    fn wait_limit(&mut self, now: Instant, upper: Instant) -> (Instant, bool) {
        if self.observation.kind == CellBep52StorageWaitKindV1::SocketReadiness1ms {
            if let Some(original) = self.retry_not_before.take().filter(|value| *value > now) {
                return (upper.min(original), true);
            }
        }
        (upper, false)
    }
}

#[derive(Clone, Copy)]
struct Target<'a> {
    stream: &'a TcpStream,
    interest: PollFlags,
    deadline: Instant,
}

#[cfg(not(any(
    target_os = "illumos",
    target_os = "solaris",
    target_os = "horizon",
    target_os = "netbsd",
    target_os = "redox",
    target_os = "vita"
)))]
fn cpu_ns() -> Option<u64> {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let stamp = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ThreadCPUTime)).ok()?;
    let seconds = u64::try_from(stamp.tv_sec).ok()?;
    let nanos = u64::try_from(stamp.tv_nsec).ok()?;
    if nanos >= 1_000_000_000 {
        return None;
    }
    seconds.checked_mul(1_000_000_000)?.checked_add(nanos)
}

#[cfg(any(
    target_os = "illumos",
    target_os = "solaris",
    target_os = "horizon",
    target_os = "netbsd",
    target_os = "redox",
    target_os = "vita"
))]
fn cpu_ns() -> Option<u64> {
    None
}

#[cfg(test)]
mod tests;
