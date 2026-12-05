// Disposable original source test observer, never linked into the public owner.
#[cfg(test)]
fn observe_hia_sealed_copy<T: AsRef<[u8]>>(file: &File, declared: u64, chunks: &[T]) {
    let count: usize = chunks.iter().map(|chunk| chunk.as_ref().chunks(COPY_BYTES).count()).sum();
    assert!((1..=65_536).contains(&declared) && (1..=128).contains(&count));
    let mut frame = b"CSC1".to_vec();
    frame.extend((declared as u32).to_le_bytes());
    frame.push(count as u8);
    for chunk in chunks {
        for copy in chunk.as_ref().chunks(COPY_BYTES) {
            frame.extend((copy.len() as u32).to_le_bytes());
        }
    }
    for chunk in chunks {
        for copy in chunk.as_ref().chunks(COPY_BYTES) {
            frame.extend(copy);
        }
    }

    // Read a real immutable kernel object after the unchanged original
    // verification. Positional readback cannot advance its write cursor.
    assert!(fcntl_get_seals(file).unwrap().contains(required_seals()));
    let mut observed = vec![0; declared as usize];
    file.read_exact_at(&mut observed, 0).unwrap();
    let mut end = [0; 1];
    assert_eq!(file.read_at(&mut end, declared).unwrap(), 0);
    let raw = |b: &[u8]| -> String { b.iter().map(|x| format!("{x:02x}")).collect() };
    println!("HIA_CSC1 {} {}", raw(&frame), raw(&observed));
}
