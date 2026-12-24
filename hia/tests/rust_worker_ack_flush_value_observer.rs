// Standard-library transport around the source-extracted original value core.
// The generated `original` function is prepended by the Python qualification.
use std::io::{self, Read, Write};

fn main() -> io::Result<()> {
    let mut request = Vec::new();
    io::stdin().read_to_end(&mut request)?;
    assert_eq!(request.len() % 14, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in request.chunks_exact(14) {
        assert!(frame[..6].iter().all(|byte| *byte <= 1));
        let facts = std::array::from_fn(|index| frame[index] != 0);
        let commit_rc = i32::from_le_bytes(frame[6..10].try_into().unwrap());
        let reveal_rc = i32::from_le_bytes(frame[10..14].try_into().unwrap());
        let (status, reason, detail) = original(facts, commit_rc, reveal_rc).unwrap();
        writeln!(output, "{status}\t{reason}\t{detail}")?;
    }
    output.flush()
}
