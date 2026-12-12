//! Transport for the unchanged public BindingV2 value methods.
//! This executable does not instantiate a journal, a Node or a target owner.
use std::io::{self, BufRead};
use trnm_service_settlement::native_budget::task_operation_v2::NativeTaskOperationBindingV2;

fn unhex(text: &str) -> Vec<u8> {
    assert!(text.len().is_multiple_of(2));
    text.as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let nibble = |byte: u8| match byte {
                b'0'..=b'9' => byte - b'0',
                b'a'..=b'f' => byte - b'a' + 10,
                _ => panic!("noncanonical test transport hex"),
            };
            (nibble(pair[0]) << 4) | nibble(pair[1])
        })
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        use std::fmt::Write;
        write!(&mut out, "{byte:02x}").unwrap();
    }
    out
}

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let (mode, encoded) = line.split_once(' ').expect("test transport");
        let bytes = unhex(encoded);
        match mode {
            "decode" => match NativeTaskOperationBindingV2::decode(&bytes) {
                Ok(value) => {
                    value.validate().unwrap();
                    let encoded = value.encode().unwrap();
                    let id = value.id().unwrap();
                    assert_eq!(
                        NativeTaskOperationBindingV2::decode(&encoded).unwrap(),
                        value
                    );
                    println!("OK\t{}\t{}", hex(&encoded), hex(&id));
                }
                Err(error) => println!("ERR\t{error:?}"),
            },
            "value" => {
                let value: NativeTaskOperationBindingV2 = match borsh::from_slice(&bytes) {
                    Ok(value) => value,
                    Err(error) => {
                        println!("SYNTAX\t{error:?}");
                        continue;
                    }
                };
                let validation = match value.validate() {
                    Ok(()) => "OK".to_owned(),
                    Err(error) => format!("ERR:{error:?}"),
                };
                let encoded = match value.encode() {
                    Ok(encoded) => format!("OK:{}", hex(&encoded)),
                    Err(error) => format!("ERR:{error:?}"),
                };
                let id = match value.id() {
                    Ok(id) => format!("OK:{}", hex(&id)),
                    Err(error) => format!("ERR:{error:?}"),
                };
                println!("VALUE\t{validation}\t{encoded}\t{id}");
            }
            _ => panic!("unknown test transport command"),
        }
    }
}
