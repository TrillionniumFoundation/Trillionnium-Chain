// Original typed Delta oracle, compiled in an isolated frozen Auth module.
#[test]
fn private_original_auth_delta_tuple_wide() {
    let json_string=|ch:u8| {
        let mut data=vec![ch;4096];data[0]=b'"';data[4095]=b'"';data
    };
    let key="\0".repeat(160);
    let legal_before=json_string(b'd');let legal_after=json_string(b'e');
    for raw in [&legal_before,&legal_after] {
        let typed:serde_json::Value=serde_json::from_slice(raw).unwrap();
        assert_eq!(canonical(&typed).unwrap().as_slice(),raw.as_slice());
    }
    let rows:[(Delta,usize);3]=[
        ((key.clone(),Some(vec![255;4096]),Some(vec![254;4096])),33736),
        ((key.clone(),Some(legal_before),Some(legal_after)),33732),
        ((key,None,Some(vec![])),972),
    ];
    for (index,(row,len)) in rows.iter().enumerate() {
        let actual=canonical(row).unwrap();assert_eq!(actual.len(),*len);
        let mut frame=b"ABR1".to_vec();frame.extend(1_u32.to_le_bytes());
        frame.extend((row.0.len() as u32).to_le_bytes());
        for item in [&row.1,&row.2] {
            frame.extend(item.as_ref().map_or(u32::MAX,|b|b.len() as u32).to_le_bytes());
        }
        frame.extend(row.0.as_bytes());
        for b in [&row.1,&row.2].into_iter().flatten(){frame.extend(b);}
        println!("HIA_DTR2_ORIGINAL {index} {} {}",hex::encode(frame),hex::encode(actual));
    }
}
