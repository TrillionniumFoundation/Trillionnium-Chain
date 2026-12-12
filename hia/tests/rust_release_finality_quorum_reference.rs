//! Test-only adapter to the retained default-feature release certificate reader.
use std::io::{self, BufRead};

use trnm_crypto_primitives::{public_key_hex, signing_key_from_hex};
use trnm_pon_node::release_finality::{verify_certificate, VerificationError};

fn main() -> io::Result<()> {
    if std::env::args().nth(1).as_deref() == Some("--keys") {
        for i in 1..=33 {
            let test_seed = format!("{i:064x}");
            let test_key = signing_key_from_hex(&test_seed).expect("fixed test key");
            println!("{}", public_key_hex(&test_key));
        }
        return Ok(());
    }

    for line in io::stdin().lock().lines() {
        let line = line?;
        let mut fields = line.split_whitespace();
        let f: u64 = fields.next().expect("fault bound").parse().expect("u64");
        let q: u64 = fields.next().expect("quorum").parse().expect("u64");
        let members: Vec<_> = fields
            .map(|key| {
                assert_eq!(key.len(), 64);
                assert!(key.bytes().all(|b| b.is_ascii_hexdigit()));
                format!("\"{key}\"")
            })
            .collect();
        let members = members.join(",");
        // Canonical sorted JSON key order, with a context that deliberately
        // ends at the first check after actual retained committee admission.
        let committee = format!(
            r#"{{"epoch":0,"fault_bound":{f},"genesis":"{:064x}","members":[{members}],"quorum":{q},"schema":"trnm-release-committee-v2"}}"#,
            1
        );
        let status = match verify_certificate(b"{}", committee.as_bytes(), b"{}") {
            Err(VerificationError::Shape) => 0,
            Err(VerificationError::Integer) => 16,
            Err(VerificationError::Committee) => 17,
            other => panic!("Unexpected retained release committee result: {other:?}"),
        };
        println!("{status}");
    }
    Ok(())
}
