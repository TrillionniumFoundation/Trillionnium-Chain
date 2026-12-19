// Appended only to a temporary, exact original Cargo test workspace.
#[cfg(test)]
impl CellResidencyV1 {
    fn observe_original_hia_task_usage(
        &self,
        expected: &[CellLoaderContextV1],
        limits: CellResidencyConfigV1,
        result: &CellResultV1<CellResidentWorkingSetV1<'_>>,
    ) {
        use crate::cell::CellErrorV1;
        use std::collections::BTreeMap;

        let (code, used) = match result {
            Ok(ready) => (0, Some(ready.usage())),
            Err(CellErrorV1::Invalid("resident task reference budget")) => (10, None),
            Err(CellErrorV1::Invalid("resident task byte budget")) => (11, None),
            // No runtime scheduler, closure validation, policy, deadline,
            // owner, or task-identity result is replaced or observed here.
            _ => return,
        };
        assert!((1..=2).contains(&expected.len()));
        let mut frame = b"CRU1".to_vec();
        frame.extend((limits.max_chunk_references as u64).to_le_bytes());
        frame.extend(limits.max_resident_bytes.to_le_bytes());
        frame.extend([0, 0]);
        let mut aliases = BTreeMap::new();
        let mut total = 0usize;
        for (i, context) in expected.iter().enumerate() {
            let resident = self.resident(context).unwrap();
            let before = total;
            for file in &resident.files {
                for bytes in &file.chunks {
                    total += 1;
                    assert!(total <= 128);
                    // Bind live allocation equality without exporting host
                    // addresses or pretending these tokens are capabilities.
                    let next = (aliases.len() + 1) as u8;
                    let token = *aliases.entry(bytes.as_ptr()).or_insert(next);
                    frame.push(token);
                    frame.extend((bytes.len() as u64).to_le_bytes());
                }
            }
            assert_eq!(resident.chunk_references, total - before);
            frame[20 + i] = (total - before) as u8;
            assert!(frame[20 + i] != 0);
        }
        let mut fields = [0; 4];
        if let Some(used) = used {
            fields = [used.unique_payload_bytes, used.chunk_references as u64,
                      used.unique_chunks as u64, used.resident_closures as u64];
        }
        let hex: String = frame.iter().map(|b| format!("{b:02x}")).collect();
        println!("HIA_CRU {code} {} {} {} {} {hex}", fields[0], fields[1], fields[2], fields[3]);
    }
}
