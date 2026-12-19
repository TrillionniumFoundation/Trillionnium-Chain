// Appended only to the exact original socket test fixture module. This
// test uses its real signed/held setup, but never attempts an AF_UNIX call.
#[test]
fn hia_exact_original_outgoing_frame_on_held_research_bundle_without_socket() {
    with_research_handoff(|handoff, execution| {
        let run = |value:&CellHostResearchExecutionV1| {
            let (raw, frame) = handoff.hia_original_held_outgoing_frame_only(
                value, Instant::now()+Duration::from_secs(3), &AtomicBool::new(false)
            ).unwrap();
            let n = u32::from_be_bytes(frame[..4].try_into().unwrap()) as usize;
            assert_eq!(n+4,frame.len());
            let old: serde_json::Value = serde_json::from_slice(&frame[4..]).unwrap();
            assert_eq!(old["files"].as_array().unwrap().len(),4);
            assert_eq!(old["execution"],serde_json::to_value(value).unwrap());
            assert_eq!(old["descriptor"],hex::encode(handoff.descriptor().encode().unwrap()));
            assert_eq!(old["descriptor_sha512"],hex::encode(handoff.descriptor().commitment().unwrap()));
            assert_eq!(&raw[..4],b"HOF1");
            assert_eq!(raw[4],4);
            assert_eq!(old["worker"].as_u64().unwrap(),raw[5] as u64);
            assert_eq!(old["deadline_monotonic_ns"].as_u64().unwrap(),u64::from_le_bytes(raw[12..20].try_into().unwrap()));
            println!("HIA_CHB_OUTGOING_FRAME {} {}",hex::encode(raw),hex::encode(frame));
        };
        run(execution);
        let mut changed = execution.clone();
        changed.threads = 2;
        changed.requests[0].prompt = "First \"quoted\"\noriginal query".into();
        run(&changed);
    });
}
