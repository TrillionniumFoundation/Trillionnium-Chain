//! Execute the real build hook against independent, source-bound test views.
use sha2::{Digest, Sha256};

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/shell_leaf_direct_build.rs"]
mod owner;

fn bind_bytes(raw: &[u8], len: usize, digest: &str, role: &str) {
    assert_eq!(raw.len(), len, "{role}: length differs");
    assert_eq!(
        hex::encode(Sha256::digest(raw)),
        digest,
        "{role}: digest differs"
    );
}

fn main() {
    let prepared = owner::prepare();
    if let Some(path) = std::env::var_os("LEAF_HARNESS_CHANGE_AFTER_PREPARE") {
        let mut bytes = std::fs::read(&path).expect("read private mutation input");
        assert!(!bytes.is_empty());
        let last = bytes.len() - 1;
        bytes[last] ^= 1;
        std::fs::write(path, bytes).expect("change private mutation input");
    }
    owner::configure(prepared);
}
