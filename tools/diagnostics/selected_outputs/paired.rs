//! In-memory shadow comparison for already authorized local test artifacts.
use crate::decision;
use crate::dual::{HcsnPenPhaseV1, HcsnPenReadoutPairV1};
use crate::frozen;
use crate::tail_v1::{DESCRIPTOR_LEN, TailV1};
use codex_hepta_types::Digest32;
use sha2::{Digest, Sha256};

pub struct Capture {
    bytes: Vec<u8>,
    pin: Digest32,
    descriptor: [u8; DESCRIPTOR_LEN],
}

impl Capture {
    pub fn new(bytes: Vec<u8>, pin: Digest32, descriptor: &[u8]) -> Self {
        Self {
            bytes,
            pin,
            descriptor: descriptor.try_into().unwrap(),
        }
    }

    fn tail(&self) -> TailV1 {
        TailV1::bind(&self.descriptor, self.bytes.len(), self.pin.into_array()).unwrap()
    }
}

#[derive(Default)]
pub struct Replay {
    parent: Option<Capture>,
    observations: Vec<(u8, [u8; 32])>,
}

impl Replay {
    pub fn compare(&mut self, op: u8, captured: Capture) {
        // Both arguments originate at the sealed receiver, including the
        // retained reference. The cold read has its own receiver and capture.
        let first = self.parent.as_ref().unwrap_or(&captured);
        let pair =
            HcsnPenReadoutPairV1::load(&first.bytes, first.pin, &captured.bytes, captured.pin)
                .unwrap();
        let source = [first, &captured];
        let tails = source.map(Capture::tail);
        let old = source.map(|m| frozen::HcsnPenPhaseV1::load(&m.bytes, m.pin).unwrap());
        let new = source.map(|m| HcsnPenPhaseV1::load(&m.bytes, m.pin).unwrap());
        let mut raw = Sha256::new();
        let mut joint = Sha256::new();
        let mut rows = 0;
        for row in crate::examples()[12..].chunks_exact(61) {
            let x = &row[2..18];
            let both = pair.predict(x).unwrap();
            for (i, pred) in both.iter().enumerate() {
                let direct = old[i].predict(x).unwrap();
                let current = new[i].predict(x).unwrap();
                assert_eq!(pred.class(), direct.class());
                assert_eq!(pred.spike_count, direct.spike_count);
                assert_eq!(
                    pred.logits.map(f32::to_bits),
                    direct.logits.map(f32::to_bits)
                );
                assert_eq!(current.class(), pred.class());
                assert_eq!(current.spike_count, pred.spike_count);
                assert_eq!(
                    current.logits.map(f32::to_bits),
                    pred.logits.map(f32::to_bits)
                );
                raw.update([pred.class()]);
                raw.update(pred.spike_count.to_le_bytes());
                for z in pred.logits {
                    raw.update(z.to_le_bytes());
                }
            }
            let a = tails[0].apply(both[0].logits).unwrap();
            let b = tails[1].apply(both[1].logits).unwrap();
            for value in [
                decision::agreement(a, b).unwrap(),
                decision::project(a, b).unwrap(),
            ] {
                let winner = u8::try_from(value.winner).unwrap();
                assert_eq!(winner, both[0].class());
                joint.update([winner]);
                for f in value.scores {
                    joint.update(f.to_le_bytes());
                }
            }
            rows += 1;
        }
        assert_eq!(rows, 8);
        let native = raw.finalize();
        let adjusted = joint.finalize();
        println!("PAIR_SHADOW op={op} rows={rows} native={native:x} adjusted={adjusted:x}");
        let mut all = Sha256::new();
        all.update(native);
        all.update(adjusted);
        self.observations.push((op, all.finalize().into()));
        if op == 1 {
            self.parent = Some(captured);
        }
    }

    pub fn finish(self) {
        let entries = self.observations;
        assert_eq!(
            entries.iter().map(|e| e.0).collect::<Vec<_>>(),
            [1, 2, 3, 12, 4]
        );
        assert_eq!(entries[0].1, entries[4].1);
        assert_eq!(entries[2].1, entries[3].1);
    }
}
