// Frozen original Auth module test only. Native host consumes these actual bytes.
#[test]
fn private_original_auth_delta_frontier_stream_oracle() {
    let row = |i: usize| -> Delta {
        (format!("key:{i:06}"), (i % 3 == 0).then(|| b"null".to_vec()),
         Some((i as u64).to_string().into_bytes()))
    };
    let selected = [0,1,2,3,5,7,8,9,13,127,255,256,257,511,512,513,65535,65536,65537,131071,131072];
    let mut old = DeltaRootBuilder::default();
    println!("HIA_ADF_EXPECT 0 {}",hex::encode(DeltaRootBuilder::default().finish()));
    for i in 0..131_072 {
        let row = row(i);
        let exact = canonical(&row).unwrap();
        println!("HIA_ADF_ROW {i} {}",hex::encode(&exact));
        old.push(&row).unwrap();
        let n = i + 1;
        if selected.contains(&n) {
            let snapshot = DeltaRootBuilder { frontier: old.frontier.clone(), count: old.count };
            let expected = snapshot.finish();
            if n <= 513 {
                let rows: Vec<Delta> = (0..n).map(|j| {
                    (format!("key:{j:06}"), (j % 3 == 0).then(|| b"null".to_vec()),
                     Some((j as u64).to_string().into_bytes()))
                }).collect();
                let mut callbacks = 0;
                let observed = delta_root_with_progress(&rows,&mut || { callbacks += 1; Ok(()) }).unwrap();
                assert_eq!((observed,callbacks),(expected,2+n/256));
            }
            println!("HIA_ADF_EXPECT {n} {}",hex::encode(expected));
        }
    }
    let wide: Delta=("snow:雪".into(),Some(vec![b'9';4096]),Some(vec![b'0';4096]));
    let whole=canonical(&wide).unwrap();
    assert!((4097..=33736).contains(&whole.len()));
    let expected=delta_root_with_progress(&[row(0),wide,row(2)],&mut ||Ok(())).unwrap();
    println!("HIA_ADF_WIDE {} {}",hex::encode(expected),hex::encode(whole));
}
