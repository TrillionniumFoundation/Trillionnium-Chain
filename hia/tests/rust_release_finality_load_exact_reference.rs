// Qualification-only raw transport appended to the unchanged retained reader.
// Calling the real private load isolates its original Size/Canonical contract.
fn main() -> std::io::Result<()> {
    use std::io::BufRead as _;
    for line in std::io::stdin().lock().lines() {
        let raw = hex::decode(line?).expect("Raw document bytes");
        match load(&raw) {
            Ok(_) => println!("0 {}", raw.len()),
            Err(VerificationError::Size) => println!("23"),
            Err(VerificationError::Canonical) => println!("24"),
            Err(other) => panic!("Unexpected load error: {other:?}"),
        }
    }
    Ok(())
}
