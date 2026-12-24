// Append only to disposable store::native_authenticated frozen Rust test module.
#[test]
fn private_original_auth_delta_tuple_canonical_json() {
    let make = |key: &str, before: Option<Vec<u8>>, after: Option<Vec<u8>>| -> Delta {
        (key.to_owned(), before, after)
    };
    let boundary = |last: [u8; 2]| {
        let mut bytes = vec![255_u8;1020];
        bytes.extend(last);
        make("k",Some(bytes),Some(vec![9]))
    };
    let all_controls: String = (0_u8..=31).map(char::from).collect();
    let wide = "😀".repeat(40);
    assert_eq!(wide.len(),160);
    let quote = "\\\"/\u{007f}\u{0080}\u{2028}\u{2029}e\u{0301}é雪😀";
    let mixed = [0,9,10,99,100,255].to_vec();
    let rows = [
        boundary([9,0]), boundary([9,10]), boundary([9,255]),
        make("",None,Some(vec![])), make("",Some(vec![]),None),
        make(&all_controls,None,Some(mixed.clone())),
        make(quote,Some(mixed),Some((0..=255_u8).collect())),
        make(&wide,Some(vec![]),Some(vec![0])),
        make(&"\0".repeat(160),None,None),
        make(&"z".repeat(161),None,Some(vec![])),
        make("ok",Some(vec![0;4096]),Some(vec![255;4096])),
        make("ok",Some(vec![0;4097]),None),
    ];
    for (index,row) in rows.iter().enumerate() {
        let original = canonical(row).unwrap();
        if index < 3 { assert_eq!(original.len(),4095+index); }
        let mut frame = Vec::from(*b"ABR1");
        frame.extend(1_u32.to_le_bytes());
        frame.extend((row.0.len() as u32).to_le_bytes());
        for item in [&row.1,&row.2] {
            frame.extend(item.as_ref().map_or(u32::MAX, |bytes| bytes.len() as u32).to_le_bytes());
        }
        frame.extend(row.0.as_bytes());
        for item in [&row.1,&row.2].into_iter().flatten() {
            frame.extend(item);
        }
        let structurally_bounded = row.0.len() <= 160
            && [&row.1,&row.2].into_iter().flatten().all(|b| b.len() <= 4096);
        let status = if !structurally_bounded {65001} else if original.len()>4096 {65002}
            else {original.len()};
        println!("HIA_AUTH_DELTA_TUPLE {index} {status} {} {}",hex::encode(frame),hex::encode(original));
    }
}
