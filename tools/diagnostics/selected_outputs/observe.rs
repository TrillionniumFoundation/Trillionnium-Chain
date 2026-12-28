//! Local, unsigned service observation for the four installed releases.
use sha2::{Digest, Sha256};
use std::io::Write;
use std::path::Path;
use std::process::{Command, Stdio};

fn call(mode: &str, input: &[u8]) -> Vec<u8> {
    let program = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../hepta-selected-cell-source-v1/tests/pen_replay/observe.py");
    let mut child = Command::new("python3")
        .args(["-ISB"])
        .arg(program)
        .arg(mode)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .unwrap();
    child.stdin.take().unwrap().write_all(input).unwrap();
    let result = child.wait_with_output().unwrap();
    assert!(
        result.status.success(),
        "observation failed: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    result.stdout
}

pub struct Release {
    pub generation: u8,
    pub pin: [u8; 64],
    pub head: [u8; 32],
}

impl Release {
    pub fn compare(&self, delivered: &[u8], reference: &[u8]) {
        assert_eq!(delivered.len(), 984);
        assert_eq!(delivered, reference);
        let mut message = b"PNO1".to_vec();
        message.push(self.generation);
        message.extend_from_slice(&self.pin);
        message.extend_from_slice(&self.head);
        let mut full = message.clone();
        for row in crate::examples()[12..].chunks_exact(61) {
            full.extend_from_slice(&row[2..18]);
        }
        full.extend_from_slice(delivered);
        let receipt = call("encode", &full);
        assert!(!receipt.is_empty() && receipt.len() <= 2048);
        // Derive the request input from the eight feature vectors alone.
        let mut features = Sha256::new();
        for i in 0..8 {
            let offset = 14 + 61 * i;
            features.update(&crate::examples()[offset..offset + 16]);
        }
        let input = features.finalize();
        let output = Sha256::digest(reference);
        message.extend_from_slice(&input);
        message.extend_from_slice(&output);
        message.extend_from_slice(&receipt);
        let checked = call("compare", &message);
        assert_eq!(checked.len(), 32);
        println!(
            "LOCAL_USE generation={} pin={} head={} input={:x} output={:x} encoded={} digest={} units=8",
            self.generation,
            hex(&self.pin),
            hex(&self.head),
            input,
            output,
            receipt.len(),
            hex(&checked)
        );
    }
}

fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut text = String::with_capacity(2 * bytes.len());
    for byte in bytes {
        write!(text, "{byte:02x}").unwrap();
    }
    text
}
