//! Feed only the verified development fixture to a disposable local receipt store.
use crate::common::Cells;
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
use std::path::Path;
use std::process::{Command, Stdio};
use trnm_data_availability::cell::CellVersionContentV2;
use trnm_hepta_selected_cell_source_v1::VerifiedSelectedCellSealedV1;

pub struct Meter {
    dir: tempfile::TempDir,
    prior: Vec<[u8; 64]>,
    contexts: Vec<[u8; 32]>,
    resident: BTreeSet<[u8; 32]>,
}

fn frame(buf: &mut Vec<u8>, payload: &[u8]) {
    buf.extend_from_slice(&u32::try_from(payload.len()).unwrap().to_be_bytes());
    buf.extend_from_slice(payload);
}

impl Meter {
    pub fn new() -> Self {
        Self {
            dir: tempfile::tempdir().unwrap(),
            prior: Vec::new(),
            contexts: Vec::new(),
            resident: BTreeSet::new(),
        }
    }

    fn run(&self, mode: &str, input: &[u8]) -> (String, String) {
        let program = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../hepta-selected-cell-source-v1/tests/pen_replay/meter.py");
        let mut child = Command::new("python3")
            .args(["-ISB"])
            .arg(program)
            .arg(self.dir.path().join("reads.sqlite"))
            .arg(mode)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .env_clear()
            .spawn()
            .unwrap();
        child.stdin.take().unwrap().write_all(input).unwrap();
        let result = child.wait_with_output().unwrap();
        assert!(
            result.status.success(),
            "meter failed: {}",
            String::from_utf8_lossy(&result.stderr)
        );
        let out = String::from_utf8(result.stdout).unwrap();
        let mut lines = out.lines();
        let receipts = lines.next().unwrap().to_owned();
        let charges = lines.next().unwrap().to_owned();
        assert!(lines.next().is_none());
        (receipts, charges)
    }

    pub fn record(
        &mut self,
        cells: &Cells,
        verified: &VerifiedSelectedCellSealedV1<'_, '_, '_>,
        op: u8,
        context: [u8; 32],
    ) {
        let pin = cells.plan.content().commitment();
        let wire = cells.plan.content().encode();
        let content = CellVersionContentV2::decode(&wire).unwrap();
        content.pin_for_owner(&cells.expected(), pin).unwrap();
        let revision = if op == 12 { 3 } else { usize::from(op) };
        if op == 12 {
            assert_eq!(self.prior.len(), 3);
            assert_eq!(self.prior[2], pin);
            assert_eq!(self.contexts[2], context);
        } else {
            assert_eq!(self.prior.len() + 1, revision);
            assert!(!self.contexts.contains(&context));
            if op == 4 {
                assert_eq!(self.prior[0], pin);
            }
        }
        let mut files = BTreeMap::new();
        for bundle in [
            verified.sealed_version().model().bundle(),
            verified.sealed_version().environment().bundle(),
        ] {
            for declared in bundle.closure().files() {
                let mut file = bundle.file(&declared.path, declared.role).unwrap();
                let mut body = Vec::new();
                file.read_to_end(&mut body).unwrap();
                assert!(files.insert(declared.manifest, body).is_none());
            }
        }
        assert_eq!(files.len(), 10);
        // Match TRC1's iteration order without using the receipt as the expected value.
        let mut hash = Sha256::new();
        hash.update(b"TRC1/checked-view");
        hash.update(pin);
        hash.update(u64::try_from(revision).unwrap().to_be_bytes());
        let mut missing = Vec::new();
        let mut total = 0;
        for (key, body) in &files {
            total += body.len();
            hash.update(key);
            hash.update(u64::try_from(body.len()).unwrap().to_be_bytes());
            hash.update(body);
            if !self.resident.contains(key) {
                missing.push((key, body));
            }
        }
        assert_eq!(total, 11031);
        let mut check = b"PNM2".to_vec();
        check.push(op);
        check.extend_from_slice(&pin);
        check.extend_from_slice(&context);
        check.extend_from_slice(&hash.finalize());
        let mut retry = check.clone();
        if op != 12 {
            for entry in &self.prior[..revision - 1] {
                retry.extend_from_slice(entry);
            }
            frame(&mut retry, &wire);
        }
        let mut submit = retry.clone();
        if op != 12 {
            submit.push(u8::try_from(missing.len()).unwrap());
            for (key, body) in missing {
                submit.extend_from_slice(key);
                frame(&mut submit, body);
            }
        } else {
            assert!(missing.is_empty());
        }
        let (issued, counts) = self.run("submit", &submit);
        let expected = match op {
            1 => "2 1 11031 10",
            2 | 3 => "2 1 2144 1",
            12 => "1 0 0 0",
            4 => "2 1 0 0",
            _ => panic!("fixture order"),
        };
        assert_eq!(counts, expected);
        for (mode, packet) in [("retry", &retry), ("check", &check)] {
            let (again, extra) = self.run(mode, packet);
            assert_eq!(again, issued);
            assert_eq!(extra, "0 0 0 0");
        }
        if op != 12 {
            self.resident.extend(files.into_keys());
            self.prior.push(pin);
            self.contexts.push(context);
        }
        println!(
            "METER op={op} request_publish_bytes_parts={counts} wire={} local_submit={} local_retry={} local_check={} receipts={issued}",
            wire.len(),
            submit.len(),
            retry.len(),
            check.len()
        );
    }
}
