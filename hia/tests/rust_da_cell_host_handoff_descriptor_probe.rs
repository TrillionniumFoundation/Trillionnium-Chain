
fn hia_observe_chb1(wire: &[u8], expected: CellContentDigestV2) {
    let outcome = CellHostHandoffDescriptorV1::decode_pinned(wire, expected);
    let (status, canonical) = match outcome {
        Ok(desc) => (0, hex::encode(desc.encode().unwrap())),
        Err(CellErrorV1::Io(error)) if error.kind() == std::io::ErrorKind::UnexpectedEof =>
            (4, String::new()),
        Err(CellErrorV1::Invalid(detail)) => (
            match detail {
                "host handoff descriptor size" => 1,
                "host handoff descriptor pin" => 2,
                "host handoff descriptor version" => 3,
                "host handoff family size" => 5,
                "host handoff UTF-8" => 6,
                "host handoff path size" => 7,
                "host handoff trailing bytes" => 8,
                "model family" => 9,
                "host handoff owner identities" => 10,
                "host handoff portable path" => 11,
                "host handoff distinct runtime inputs" => 12,
                other => panic!("unmapped immutable CHB1 result: {other}"),
            },
            String::new(),
        ),
        Err(other) => panic!("unexpected immutable CHB1 result: {other:?}"),
    };
    println!("HIA_CHB1 {status} {} {} {}", hex::encode(expected),
             hex::encode(wire),canonical);
}

#[test]
fn hia_chb1_old_strict_decode_reference() {
    let (_dir, _store, content) = captured();
    let value = descriptor(&content);
    let wire = value.encode().unwrap();
    let pinned = |raw: &[u8]| hia_observe_chb1(raw, descriptor_id(raw));
    pinned(&wire);
    hia_observe_chb1(&wire,[0;64]);
    hia_observe_chb1(&wire,[0xa5;64]);
    hia_observe_chb1(&vec![0;2049],[0;64]);
    pinned(&vec![0;2048]);
    let family_at = 253;
    let family_len = wire[252] as usize;
    let worker_prefix = family_at + family_len + 160;
    let worker_len = value.worker_path.len();
    let worker_at = worker_prefix+2;
    let snapshot_prefix = worker_at+worker_len;
    let snapshot_len = value.runtime_snapshot_path.len();
    let snapshot_at = snapshot_prefix+2;
    for n in [0,1,3,4,36,167,252,253,worker_prefix,worker_prefix+1,worker_at,
              snapshot_prefix,snapshot_prefix+1,snapshot_at,wire.len()-1] {
        pinned(&wire[..n]);
    }
    for old in [b"TCV1",b"TCV2",b"CPV4",b"TCR1"] {
        let mut bad = wire.clone();
        bad[..4].copy_from_slice(old);
        pinned(&bad);
        hia_observe_chb1(&bad,[0;64]);
    }
    for change in [0u8,65u8,255u8] {
        let mut bad = wire.clone();
        bad[252] = change;
        pinned(&bad);
    }
    for at in [family_at,worker_at,snapshot_at] {
        for bytes in [&b"\xff"[..], &b"\xc0\xaf"[..], "é".as_bytes(), b"?" ] {
            let mut bad = wire.clone();
            bad[at..at+bytes.len()].copy_from_slice(bytes);
            pinned(&bad);
            bad.push(0);
            pinned(&bad);
        }
    }
    for at in [worker_prefix,snapshot_prefix] {
        for n in [0u16,256,65535] {
            let mut bad = wire.clone();
            bad[at..at+2].copy_from_slice(&n.to_be_bytes());
            pinned(&bad);
        }
    }
    for (begin,n) in [(4,32),(36,8),(44,64),(108,64),(172,32),(204,32),(236,8),(244,8),
                      (family_at+family_len+128,32),(wire.len()-32,32)] {
        let mut bad = wire.clone();
        bad[begin..begin+n].fill(0);
        pinned(&bad);
        bad.push(0);
        pinned(&bad);
    }
    for p in [b".".as_slice(),b"..",b"/a",b"a/",b"a//b",b"a/./b",b"a/../b",
              b"a/a...b",b"a/.../b", b"a/a..", b"alpha-._/Z9"] {
        let mut bad = wire.clone();
        bad.splice(worker_prefix..worker_at+worker_len,
                   (p.len() as u16).to_be_bytes().into_iter().chain(p.iter().copied()));
        pinned(&bad);
    }
    let mut same = wire.clone();
    same.splice(snapshot_prefix..snapshot_at+snapshot_len,
                (worker_len as u16).to_be_bytes().into_iter()
                    .chain(value.worker_path.as_bytes().iter().copied()));
    pinned(&same);
    let mut wide = value.clone();
    wide.worker_context.family = "A".repeat(64);
    wide.worker_path = "x".repeat(255);
    wide.runtime_snapshot_path = "y".repeat(255);
    pinned(&wide.encode().unwrap());
    let mut short = wide;
    short.worker_context.family = "A".into();
    short.worker_path = "x".into();
    short.runtime_snapshot_path = "y".into();
    pinned(&short.encode().unwrap());
}
