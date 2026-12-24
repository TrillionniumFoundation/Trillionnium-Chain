//! Invoke the original locked Rust crate, never a copied DER/SHA implementation.
use std::io::{self, BufRead};
use trnm_protocol::pq_frame::{ml_dsa_65_key_id_from_spki, PqFrameError};

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        assert_eq!(line.len() % 2, 0);
        let bytes: Vec<u8> = (0..line.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&line[i..i + 2], 16).unwrap())
            .collect();
        match ml_dsa_65_key_id_from_spki(&bytes) {
            Ok(id) => {
                print!("OK ");
                for byte in id {
                    print!("{byte:02x}");
                }
                println!();
            }
            Err(PqFrameError::PublicKeyDer) => println!("ERR PublicKeyDer"),
            Err(other) => panic!("unexpected error: {other:?}"),
        }
    }
}
