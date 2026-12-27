fn main() {
    let req: Value = serde_json::from_reader(io::stdin().lock()).unwrap();
    let spec = &req["owner"];
    let r = Release::from(spec);
    if r.n == 3 {
        let parent = CellVersionManifestV1::decode(&wire(&req["parent"])).unwrap();
        assert_eq!(parent.commitment(), bytes(&req["parent_pin"]));
        parent.model().verify_parent_roots(&[]).unwrap();
        r.content.version().model().verify_parent_roots(std::slice::from_ref(parent.model())).unwrap();
    } else {
        r.content.version().model().verify_parent_roots(&[]).unwrap();
    }
    let store = db("receiver");
    let before = cache(&store);
    let deadline = Instant::now() + Duration::from_secs(20);
    let pinned = r.content.pin_for_owner(&r.expected().version, r.content_pin).unwrap();
    let mut stats = Vec::new();
    for index in req["members"].as_array().unwrap() {
        let i = usize::try_from(index.as_u64().unwrap()).unwrap();
        let m = item(&r, spec, i);
        pinned.verify_manifest(m).unwrap();
        let binding = CellBep52BindingV1::from_pinned_manifest(
            m, m.id(), if i == 4 { &r.env.context } else { &r.model.context },
        ).unwrap();
        binding.verify_magnet(spec["magnets"][i].as_str().unwrap()).unwrap();
        store.put_manifest(m.id(), &m.encode()).unwrap();
        let mut new_chunks = 0usize;
        let mut new_bytes = 0usize;
        let mut hits = 0usize;
        for (j,c) in m.chunks().iter().enumerate() {
            if let Some(data) = store.chunk(c.sha256).unwrap() {
                pinned.verify_chunk(m.id(), j, &data).unwrap();
                hits += 1;
            } else {
                let data = fs::read(Path::new("payload").join(hex::encode(c.sha256))).unwrap();
                pinned.verify_chunk(m.id(), j, &data).unwrap();
                store.put_chunk(c, &data).unwrap();
                new_chunks += 1;
                new_bytes += data.len();
            }
        }
        stats.push([i,hits,new_chunks,new_bytes]);
    }
    let complete = req["complete"].as_bool().unwrap();
    let mut scan = Value::Null;
    let mut tensors = Value::Null;
    if complete {
        let mut session = CellContentReadSessionV2::new(
            CellReleaseLimitsV1 {deadline,max_payload_bytes: RELEASE_BYTES,max_chunks: 101}, 1
        ).unwrap();
        let _verified = r.content.verify_cached(
            &store,&r.expected().version,r.content_pin,&mut session
        ).unwrap();
        let u = session.usage();
        scan = json!([u.attempted_scans,u.reserved_payload_bytes,u.reserved_chunks]);
        tensors = typed(&r,&store,deadline);
    }
    assert!(Instant::now() < deadline);
    println!("{}",json!({"before":before,"after":cache(&store),"members":stats,
                         "scan":scan,"typed":tensors,"pin":hex::encode(r.content_pin)}));
}
