// Prerequisite only: actual frozen Rust Delta serializer and fold are the oracle.
#[test]
fn private_original_auth_delta_root_canonical_row_oracle() {
    let mut cases: Vec<Vec<Delta>> = (0..=8).map(|n| {
        (0..n).map(|i| {
            let before = match i % 3 { 0 => None, 1 => Some(b"null".to_vec()), _ => Some(b"-9".to_vec()) };
            let after = match i % 4 {
                0 => Some(br#"{"balance":18446744073709551615,"nonce":0}"#.to_vec()),
                1 => None,
                2 => Some(br#""quote\n""#.to_vec()),
                _ => Some(b"[]".to_vec()),
            };
            (format!("key-{i:02}"), before, after)
        }).collect()
    }).collect();
    let mut reordered = cases[5].clone();
    reordered.swap(0, 4);
    cases.push(reordered);
    cases.push(vec![("雪".into(), Some(Vec::new()), Some(b"null".to_vec()))]);
    let boundary = |target: usize| {
        for n in 1900..2100 {
            for last in [0,10,100] {
                let mut value = vec![0; n];
                *value.last_mut().unwrap() = last;
                let row: Delta = ("boundary".into(), None, Some(value));
                if canonical(&row).unwrap().len() == target { return row; }
            }
        }
        panic!("missing exact original encoded extent");
    };
    cases.push(vec![boundary(4096)]);
    cases.push(vec![boundary(4097)]);
    cases.push((0..9).map(|i| (format!("{i}"), None, Some(b"1".to_vec()))).collect());

    for (i, rows) in cases.iter().enumerate() {
        let root = delta_root_with_progress(rows, &mut || Ok(())).unwrap();
        // Use a separate already published original reference all-leaf algorithm,
        // without the incremental frontier helper under test.
        let mut leaves: Vec<Hash> = rows.iter().enumerate().map(|(j,row)| {
            hash(b"native-authenticated-deltas-v1-leaf", &[&(j as u64).to_le_bytes(), &canonical(row).unwrap()])
        }).collect();
        if leaves.is_empty() {
            assert_eq!(root,hash(b"native-authenticated-deltas-v1-empty",&[]));
        } else {
            while leaves.len()>1 {
                leaves=leaves.chunks(2).map(|pair| {
                    hash(b"native-authenticated-deltas-v1-node",&[&pair[0],pair.get(1).unwrap_or(&pair[0])])
                }).collect();
            }
            assert_eq!(root,leaves[0]);
        }
        let mut frame = b"ADR1".to_vec();
        frame.extend((rows.len() as u32).to_le_bytes());
        let mut supported=rows.len()<=8;
        for row in rows {
            let bytes=canonical(row).unwrap();
            supported &= bytes.len() <=4096;
            frame.extend((bytes.len() as u32).to_le_bytes());
            frame.extend(bytes);
        }
        println!("HIA_AUTH_DELTA_ROOT_ORIGINAL {i} {} {} {}",usize::from(supported),hex::encode(root),hex::encode(frame));
    }
    let rows = &cases[3];
    for cut in [1,2] {
        let mut visits=0;
        let err=delta_root_with_progress(rows,&mut || {
            visits+=1;
            if visits==cut { Err(Error::from("PUBLIC_REQUEST_CANCELLED")) } else { Ok(()) }
        }).unwrap_err();
        assert_eq!(err.to_string(),"PUBLIC_REQUEST_CANCELLED");
        assert_eq!(visits,cut);
    }
}
