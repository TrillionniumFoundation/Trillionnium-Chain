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

pub struct Loaded {
    pub raw: HcsnPenPhaseV1,
    pub tail: crate::tail_v1::TailV1,
}

fn batch(model: &Loaded, midpoint: impl FnOnce()) -> Vec<u8> {
    let rows = &examples()[12..];
    let mut output = Vec::with_capacity(984);
    let mut half = |part: &[u8]| {
        for row in part.chunks_exact(61) {
            let y = model.raw.predict(&row[2..18]).unwrap();
            output.push(y.class());
            output.extend_from_slice(&y.spike_count.to_le_bytes());
            for z in y.logits {
                output.extend_from_slice(&z.to_le_bytes());
            }
            for z in model.tail.apply(y.logits).unwrap() {
                output.extend_from_slice(&z.to_le_bytes());
            }
        }
    };
    half(&rows[..244]);
    midpoint();
    half(&rows[244..]);
    assert_eq!(output.len(), 984);
    output
}

fn reference(native: &[u8; 10664]) -> Vec<u8> {
    let direct = HcsnPenPhaseV1::load(native, Digest32::of_bytes(native)).unwrap();
    // Independent formula. Select the third-largest value in descending order.
    let mut out = Vec::with_capacity(984);
    for row in examples()[12..].chunks_exact(61) {
        let y = direct.predict(&row[2..18]).unwrap();
        out.push(y.class());
        out.extend_from_slice(&y.spike_count.to_le_bytes());
        for score in y.logits {
            out.extend_from_slice(&score.to_le_bytes());
        }
        let mut sorted = y.logits;
        sorted.sort_by(|a, b| b.total_cmp(a));
        let third = f64::from(sorted[2]);
        for score in y.logits {
            let x = f64::from(score);
            let reduction = if x >= third {
                0.0
            } else if third - x >= 1.0 {
                1.0
            } else {
                third - x
            };
            out.extend_from_slice(&(x - reduction).to_le_bytes());
        }
    }
    out
}

pub struct Reader {
    slot: Selection<Loaded>,
    previous: Option<Vec<u8>>,
}

impl Reader {
    pub fn new() -> Self {
        Self {
            slot: Selection::new(2),
            previous: None,
        }
    }

    pub fn publish(
        &mut self,
        release: crate::observe::Release,
        loaded: Loaded,
        native: &[u8; 10664],
    ) {
        let generation = u64::from(release.generation);
        let expected = reference(native);
        let slot = &self.slot;
        let switch = || {
            slot.install(generation, loaded).unwrap();
            let new = slot.score(|model| batch(model, || {})).unwrap();
            assert_eq!(new.generation, generation);
            assert_eq!(new.value, expected);
            println!(
                "SELECT_NEW generation={generation} combined={:x}",
                Sha256::digest(&new.value)
            );
            new.value
        };
        let delivered = if let Some(old) = &self.previous {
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
                let delivered = switch();
                resume.send(()).unwrap();
                let held = earlier.join().unwrap();
                assert_eq!(held.generation + 1, generation);
                assert_eq!(&held.value, old);
                println!(
                    "SELECT_HELD generation={} after={generation} combined={:x}",
                    held.generation,
                    Sha256::digest(&held.value)
                );
                delivered
            })
        } else {
            switch()
        };
        release.compare(&delivered, &expected);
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
