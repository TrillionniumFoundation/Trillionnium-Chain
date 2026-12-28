//! Live HIA collection policy; the original Rust objects retain all resources.
use anyhow::{Context, Result};
use rustix::process::Pid;
use std::{
    process::Child,
    thread,
    time::{Duration, Instant},
};

extern "C" {
    fn trnm_worker_collector_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

struct Frame([u8; 88]);

impl Frame {
    fn new(timeout: Duration) -> Self {
        let mut frame = Self([0; 88]);
        frame.0[..8].copy_from_slice(b"WCOLL01\0");
        frame.word(1, 5);
        frame.word(2, timeout.as_secs());
        frame.word(3, u64::from(timeout.subsec_nanos()));
        frame
    }

    fn word(&mut self, index: usize, value: u64) {
        self.0[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }

    fn observed_clock(&mut self, phase: u64, elapsed: Duration) {
        self.word(1, phase);
        self.word(4, elapsed.as_secs());
        self.word(5, u64::from(elapsed.subsec_nanos()));
    }

    fn step(&self) -> [u64; 2] {
        let mut output = [0u8; 16];
        let mut scratch = [];
        // The three disjoint buffers remain live throughout this call. The
        // admitted native image reads only this frame and writes its action;
        // it receives no descriptor, process, Vec, clock or ownership handle.
        let code = unsafe {
            trnm_worker_collector_step_hia_v1(
                self.0.as_ptr(),
                self.0.len(),
                output.as_mut_ptr(),
                output.len(),
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        assert_eq!(code, 0, "verified Worker collector HIA frame refused");
        std::array::from_fn(|index| {
            u64::from_le_bytes(output[index * 8..index * 8 + 8].try_into().unwrap())
        })
    }
}

pub(super) fn collect(
    child: &mut Child,
    started: Instant,
    timeout: Duration,
    group: Pid,
) -> Result<(Vec<u8>, Vec<u8>)> {
    let mut stdout = child.stdout.take();
    let mut stderr = child.stderr.take();
    super::unix::nonblocking(stdout.as_ref().context("missing worker stdout pipe")?)?;
    super::unix::nonblocking(stderr.as_ref().context("missing worker stderr pipe")?)?;
    let (mut out, mut err) = (Vec::new(), Vec::new());
    let mut budget = super::MAX_OUTPUT_BYTES;
    let mut frame = Frame::new(timeout);
    frame.word(8, u64::from(stdout.is_some()));
    frame.word(9, u64::from(stderr.is_some()));
    loop {
        let [action, detail] = frame.step();
        match action {
            0 => frame.observed_clock(0, started.elapsed()),
            1 => anyhow::bail!("llm adapter timeout after {}ms", timeout.as_millis()),
            2 => {
                // A failed read or Vec append returns/unwinds before any next
                // action. The original drain retains its full eight-read bound.
                let progressed = super::unix::drain(&mut stdout, &mut out, &mut budget)?;
                frame.word(1, 1);
                frame.word(6, u64::from(progressed));
                frame.word(8, u64::from(stdout.is_some()));
            }
            3 => {
                let progressed = super::unix::drain(&mut stderr, &mut err, &mut budget)?;
                frame.word(1, 2);
                frame.word(7, u64::from(progressed));
                frame.word(9, u64::from(stderr.is_some()));
            }
            4 => {
                // NOWAIT still pins the leader. The native policy receives the
                // actual result of this one observation, including raw EINTR.
                let observed = match super::unix::observe_collector_leader(group) {
                    Ok(exited) => u64::from(exited),
                    Err(error) => (-i64::from(error.raw_os_error())) as u64,
                };
                frame.word(1, 3);
                frame.word(10, observed);
            }
            5 => return Ok((out, err)),
            6 => {
                assert!((1..=4095).contains(&detail));
                return Err(rustix::io::Errno::from_raw_os_error(detail as i32).into());
            }
            7 => frame.observed_clock(4, started.elapsed()),
            8 => {
                assert!(detail <= 1_000_000);
                thread::sleep(Duration::from_nanos(detail));
                frame.word(1, 5);
            }
            _ => panic!("verified Worker collector action differs"),
        }
    }
}
