//! Deterministic overlap at the midpoint of a real eight-row inference.
use crate::examples;
use crate::frozen::HcsnPenPhaseV1;
use crate::selection::{Error, Selection};
use codex_hepta_types::Digest32;
use sha2::{Digest, Sha256};
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

const LIMIT: Duration = Duration::from_secs(30);

fn batch(model: &HcsnPenPhaseV1, midpoint: impl FnOnce()) -> Vec<u8> {
    let rows = &examples()[12..];
    let mut output = Vec::with_capacity(344);
    let mut half = |part: &[u8]| {
        for row in part.chunks_exact(61) {
            let y = model.predict(&row[2..18]).unwrap();
            output.push(y.class());
            output.extend_from_slice(&y.spike_count.to_le_bytes());
            for z in y.logits {
                output.extend_from_slice(&z.to_le_bytes());
            }
        }
    };
    half(&rows[..244]);
    midpoint();
    half(&rows[244..]);
    assert_eq!(output.len(), 344);
    output
}

fn reference(native: &[u8; 10664]) -> Vec<u8> {
    let direct = HcsnPenPhaseV1::load(native, Digest32::of_bytes(native)).unwrap();
    batch(&direct, || {})
}

pub struct Reader {
    slot: Selection<HcsnPenPhaseV1>,
    previous: Option<Vec<u8>>,
}

impl Reader {
    pub fn new() -> Self {
        Self {
            slot: Selection::new(2),
            previous: None,
        }
    }

    pub fn publish(&mut self, generation: u64, loaded: HcsnPenPhaseV1, native: &[u8; 10664]) {
        let expected = reference(native);
        let slot = &self.slot;
        let switch = || {
            slot.install(generation, loaded).unwrap();
            let new = slot.score(|model| batch(model, || {})).unwrap();
            assert_eq!(new.generation, generation);
            assert_eq!(new.value, expected);
            println!(
                "SELECT_NEW generation={generation} bare={:x}",
                Sha256::digest(&new.value)
            );
        };
        if let Some(old) = &self.previous {
            thread::scope(|scope| {
                let (paused, ready) = mpsc::sync_channel(1);
                let (resume, wait) = mpsc::sync_channel(1);
                let earlier = scope.spawn(move || {
                    slot.score(|model| {
                        batch(model, || {
                            paused.send(()).unwrap();
                            wait.recv_timeout(LIMIT).unwrap();
                        })
                    })
                    .unwrap()
                });
                ready.recv_timeout(LIMIT).unwrap();
                switch();
                resume.send(()).unwrap();
                let held = earlier.join().unwrap();
                assert_eq!(held.generation + 1, generation);
                assert_eq!(&held.value, old);
                println!(
                    "SELECT_HELD generation={} after={generation} bare={:x}",
                    held.generation,
                    Sha256::digest(&held.value)
                );
            });
        } else {
            switch();
        }
        self.previous = Some(expected);
    }

    pub fn close(&self) {
        let slot = &self.slot;
        thread::scope(|scope| {
            let (paused, ready) = mpsc::sync_channel(1);
            let (resume, wait) = mpsc::sync_channel(1);
            let in_progress = scope.spawn(move || {
                slot.score(|model| {
                    batch(model, || {
                        paused.send(()).unwrap();
                        wait.recv_timeout(LIMIT).unwrap();
                    })
                })
            });
            ready.recv_timeout(LIMIT).unwrap();
            slot.close();
            self.check_closed();
            assert!(!slot.drain(Duration::ZERO));
            resume.send(()).unwrap();
            assert!(slot.drain(LIMIT));
            assert!(matches!(in_progress.join().unwrap(), Err(Error::Closed)));
        });
        println!("SELECT_CLOSE blocked=1 discarded=1 drained=1");
    }

    pub fn check_closed(&self) {
        assert!(matches!(self.slot.score(|_| ()), Err(Error::Closed)));
    }
}
