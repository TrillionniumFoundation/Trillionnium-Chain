//! Feed only the verified development fixture to a disposable local receipt store.
use crate::common::Cells;
use std::io::{Read, Write};
use std::path::Path;
use std::process::{Command, Stdio};
use trnm_data_availability::cell::CellVersionContentV2;
use trnm_hepta_selected_cell_source_v1::VerifiedSelectedCellSealedV1;

pub struct Meter {
    dir: tempfile::TempDir,
    prior: Vec<[u8; 64]>,
    contexts: Vec<[u8; 32]>,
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
        let mut packet = b"PNM1".to_vec();
        packet.push(op);
        packet.extend_from_slice(&pin);
        packet.extend_from_slice(&context);
        for entry in &self.prior[..revision - 1] {
            packet.extend_from_slice(entry);
        }
        frame(&mut packet, &wire);
        for bundle in [
            verified.sealed_version().model().bundle(),
            verified.sealed_version().environment().bundle(),
        ] {
            for declared in bundle.closure().files() {
                let mut file = bundle.file(&declared.path, declared.role).unwrap();
                let mut body = Vec::new();
                file.read_to_end(&mut body).unwrap();
                packet.extend_from_slice(&declared.manifest);
                frame(&mut packet, &body);
            }
        }
        let (issued, counts) = self.run("submit", &packet);
        let expected = match op {
            1 => "2 1 11031 10",
            2 | 3 => "2 1 2144 1",
            12 => "1 0 0 0",
            4 => "2 1 0 0",
            _ => panic!("fixture order"),
        };
        assert_eq!(counts, expected);
        for mode in ["retry", "check"] {
            let (again, extra) = self.run(mode, &packet);
            assert_eq!(again, issued);
            assert_eq!(extra, "0 0 0 0");
        }
        if op != 12 {
            self.prior.push(pin);
            self.contexts.push(context);
        }
        println!(
            "METER op={op} request_publish_bytes_parts={counts} wire={} local_packet={} receipts={issued}",
            wire.len(),
            packet.len()
        );
    }
}
