// Append to exact disposable store::native_authenticated test overlay.
// super::* of the original module already imports the actual store::canonical.
#[test]
fn private_original_delta_option_bytes_json() {
    let extent = |last| { let mut b = vec![255_u8; 1023]; b.push(last); Some(b) };
    let mut cases: Vec<Option<Vec<u8>>> = vec![None, Some(Vec::new()),
        Some(vec![0,9,10,99,100,255]),Some((0..=u8::MAX).collect()),
        extent(10),extent(255),Some(vec![0;2047]),Some(vec![0;2048]),
        Some(vec![0;4096]),Some(vec![0;4097])];
    cases.extend((0..=u8::MAX).map(|b| Some(vec![b])));
    for (id, item) in cases.iter().enumerate() {
        let raw = canonical(item).unwrap();
        let mut frame = vec![u8::from(item.is_some())];
        frame.extend(item.iter().flatten().copied());
        if id == 4 { assert_eq!(raw.len(),4096); }
        if id == 5 { assert_eq!(raw.len(),4097); }
        let bounded = frame.len() <= 4097 && raw.len() <= 4096;
        println!("HIA_DELTA_OPTION_BYTES {id} {} {} {}", usize::from(bounded),
                 hex::encode(frame), hex::encode(raw));
    }
}
