// Disposable original worker test transport only: never a service or file API.
#[cfg(test)]
fn hia_ack_live_request(kind: &str, input: &[u8]) -> Vec<u8> {
    use std::io::{BufRead, Read, Write};
    use std::sync::atomic::{AtomicU8, Ordering};
    static NEXT: AtomicU8 = AtomicU8::new(0);
    let size = match kind {
        "S" => { assert!(input.len() <= 8192); 5 },
        "L" => { assert_eq!(input.len(), 3); 3 },
        "H" => { assert!((1..=4096).contains(&input.len())); 32 },
        "I" => { assert!((16..=80).contains(&input.len())); 0 },
        "V" => { assert_eq!(input.len(), 6); 5 },
        "P" => { assert!(input.len() <= 8193); 5 },
        "F" => { assert!(input.len() <= 8192); 0 },
        "T" => { assert!(input.len() <= 2048); 0 },
        _ => panic!("unknown bounded original ACK request"),
    };
    let id = NEXT.fetch_add(1,Ordering::Relaxed);
    assert!(id < 16);
    let digest = hex::encode(Sha256::digest(input));
    {
        let mut output = std::io::stdout().lock();
        writeln!(output,"HIA_ACK_LIVE_REQ {id}:{kind}:{}:{digest}:{}",input.len(),
                 hex::encode(input)).unwrap();
        output.flush().unwrap();
    }
    let mut line = String::new();
    std::io::stdin().lock().take(match kind { "H" => 180, "I" => 620, "F" => 1650, "T" => 4300, _ => 100 }).read_line(&mut line).unwrap();
    let prefix = format!("{id}:{kind}:{digest}:");
    let raw = line.strip_suffix('\n').unwrap().strip_prefix(&prefix).unwrap();
    let result = hex::decode(raw).unwrap();
    if kind == "I" { assert!((64..=256).contains(&result.len())); }
    else if kind == "F" { assert!((1..=777).contains(&result.len())); }
    else if kind == "T" { assert!((1..=2084).contains(&result.len())); }
    else { assert_eq!(result.len(),size); }
    assert_eq!(hex::encode(&result),raw);
    result
}
