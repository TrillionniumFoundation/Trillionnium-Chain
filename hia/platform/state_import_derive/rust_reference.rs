// Appended to the complete byte-identical active M13 source. The native object
// being compared owns derived data only; this fixture's root mapping is not a
// production TargetRootBuilderV0 and never creates a verified finality owner.
mod hia_derive_data_reference {
    use super::*;
    use std::cell::Cell;
    use std::io::{self, Read, Write};

    struct Reader<'a>(&'a [u8]);
    impl<'a> Reader<'a> {
        fn take(&mut self, n: usize) -> &'a [u8] {
            let (value, rest) = self.0.split_at(n);
            self.0 = rest;
            value
        }
        fn u64(&mut self) -> u64 {
            u64::from_le_bytes(self.take(8).try_into().unwrap())
        }
        fn row(&mut self) -> TargetRowV0 {
            let namespace = self.u64() as usize;
            let key = self.u64() as usize;
            let value = self.u64() as usize;
            TargetRowV0 {
                namespace: self.take(namespace).to_vec(),
                key: self.take(key).to_vec(),
                value: self.take(value).to_vec(),
            }
        }
    }
    fn words(output: &mut impl Write, values: &[u64]) {
        for value in values {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
    }
    fn status(error: MigrationErrorV0) -> u64 {
        match error {
            MigrationErrorV0::InvalidTargetRow => 80,
            MigrationErrorV0::ForbiddenAuthorityState => 81,
            MigrationErrorV0::RowsNotStrictlyOrdered => 82,
            MigrationErrorV0::TargetRowsOutOfBounds => 83,
            MigrationErrorV0::DeltaRowsOutOfBounds => 121,
            MigrationErrorV0::InvalidIncrementalDelta => 114,
            MigrationErrorV0::InvalidSourceCheckpointContext => 113,
            MigrationErrorV0::SourceCheckpointContextMismatch => 117,
            MigrationErrorV0::InvalidTargetRoot => 120,
            other => panic!("unexpected original derive refusal: {other:?}"),
        }
    }
    fn commitments(rows: &[TargetRowV0]) -> [u8; 96] {
        let digests: Vec<_> = rows
            .iter()
            .map(|row| ExportRowV0::canonical_digest(&row.namespace, &row.key, &row.value))
            .collect();
        let mut ordered = Sha256::new();
        ordered.update(b"trnm.migration.ordered-rows.v0");
        for digest in &digests {
            ordered.update(digest.0);
        }
        let mut result = [0; 96];
        result[..32].copy_from_slice(&merkle_root_v0(&digests).0);
        result[32..64].copy_from_slice(&ordered.finalize());
        result[64..].copy_from_slice(&target_rows_digest_v0(rows).0);
        result
    }
    fn fixture_root<'a>(
        schema: Digest32V0,
        rows: impl IntoIterator<Item = &'a TargetRowV0>,
    ) -> Digest32V0 {
        let mut bytes = Sha256::new();
        bytes.update(b"trnm.migration.target-rows.v0");
        for row in rows {
            bytes.update(ExportRowV0::canonical_digest(&row.namespace, &row.key, &row.value).0);
        }
        let digest: [u8; 32] = bytes.finalize().into();
        Digest32V0::hash(b"trnm.test.complete-derive-data.v1", &[&schema.0, &digest])
    }
    struct Root {
        calls: Cell<u64>,
        reject_call: u64,
    }
    impl TargetRootBuilderV0 for Root {
        type Error = io::Error;
        fn recompute_target_root<'a, I>(
            &self,
            schema: Digest32V0,
            rows: I,
        ) -> Result<Digest32V0, Self::Error>
        where
            I: IntoIterator<Item = &'a TargetRowV0>,
        {
            let call = self.calls.get() + 1;
            self.calls.set(call);
            if self.reject_call == call {
                return Err(io::Error::other(
                    "explicit original root-owner boundary refusal",
                ));
            }
            Ok(fixture_root(schema, rows))
        }
    }
    fn context(height: u64, state_root: Digest32V0) -> SourceCheckpointContextV0 {
        SourceCheckpointContextV0 {
            chain_id: Digest32V0([1; 32]),
            protocol_digest: Digest32V0([2; 32]),
            checkpoint_digest: Digest32V0([3; 32]),
            block_id: Digest32V0([4; 32]),
            height,
            epoch: 0,
            state_root,
            validator_set_digest: Digest32V0([5; 32]),
            finality_proof_digest: Digest32V0([6; 32]),
        }
    }
    fn pack_context(c: SourceCheckpointContextV0, out: &mut Vec<u8>) {
        for value in [
            c.chain_id,
            c.protocol_digest,
            c.checkpoint_digest,
            c.block_id,
        ] {
            out.extend(value.0);
        }
        out.extend(c.height.to_be_bytes());
        out.extend(c.epoch.to_be_bytes());
        for value in [
            c.state_root,
            c.validator_set_digest,
            c.finality_proof_digest,
        ] {
            out.extend(value.0);
        }
    }
    fn pack_header(d: &IncrementalStateDeltaV0) -> Vec<u8> {
        let mut out = Vec::with_capacity(760);
        pack_context(d.source_context, &mut out);
        pack_context(d.target_context, &mut out);
        for value in [
            d.plan_digest,
            d.target_schema_digest,
            d.base_rows_digest,
            d.base_state_root,
            d.target_rows_digest,
            d.target_state_root,
        ] {
            out.extend(value.0);
        }
        out.extend(d.base_row_count.to_be_bytes());
        out.extend(d.target_row_count.to_be_bytes());
        out.extend(d.delta_root.0);
        out.extend(d.delta_digest.0);
        out.extend((d.entries.len() as u64).to_be_bytes());
        assert_eq!(out.len(), 760);
        out
    }
    fn emit(base: &[TargetRowV0], target: &[TargetRowV0], root_refusal: u64) {
        let schema = Digest32V0([12; 32]);
        let source = context(1, fixture_root(schema, base));
        let successor = context(2, fixture_root(schema, target));
        let root = Root {
            calls: Cell::new(0),
            reject_call: root_refusal,
        };
        let result = derive_incremental_delta_v0(
            Digest32V0([11; 32]),
            schema,
            source,
            successor,
            base,
            target,
            &root,
        );
        let code = match &result {
            Ok(delta) => {
                delta.validate().unwrap();
                0
            }
            Err(IncrementalDeltaErrorV0::Protocol(error)) => status(*error),
            Err(IncrementalDeltaErrorV0::RootBuilder(_)) => 130,
        };
        let mut out = io::BufWriter::new(io::stdout().lock());
        out.write_all(b"DRVORCL1").unwrap();
        words(
            &mut out,
            &[
                code,
                root.calls.get(),
                base.len() as u64,
                target.len() as u64,
            ],
        );
        let delta = match result {
            Ok(value) => value,
            Err(_) => {
                out.flush().unwrap();
                return;
            }
        };
        let present = delta
            .entries
            .iter()
            .filter(|row| row.value.is_some())
            .count() as u64;
        let payload: u64 = delta
            .entries
            .iter()
            .map(|row| {
                (row.namespace.len() + row.key.len() + row.value.as_ref().map_or(0, Vec::len))
                    as u64
            })
            .sum();
        words(
            &mut out,
            &[
                delta.entries.len() as u64,
                present,
                payload,
                base.len() as u64,
                target.len() as u64,
                1,
            ],
        );
        out.write_all(&delta.delta_root.0).unwrap();
        out.write_all(&commitments(base)).unwrap();
        out.write_all(&commitments(target)).unwrap();
        out.write_all(&pack_header(&delta)).unwrap();
        words(&mut out, &[delta.entries.len() as u64]);
        for row in &delta.entries {
            out.write_all(&row.operation_digest.0).unwrap();
        }
        let indices: Vec<usize> = if delta.entries.len() <= 1024 {
            (0..delta.entries.len()).collect()
        } else {
            vec![0, delta.entries.len() / 2, delta.entries.len() - 1]
        };
        words(&mut out, &[indices.len() as u64]);
        for index in indices {
            let row = &delta.entries[index];
            let value = row.value.as_deref().unwrap_or(&[]);
            words(
                &mut out,
                &[
                    index as u64,
                    row.namespace.len() as u64,
                    row.key.len() as u64,
                    value.len() as u64,
                    u64::from(row.value.is_some()),
                ],
            );
            out.write_all(&row.namespace).unwrap();
            out.write_all(&row.key).unwrap();
            out.write_all(value).unwrap();
            out.write_all(&row.operation_digest.0).unwrap();
        }
        out.flush().unwrap();
    }
    pub fn main() {
        let mut input = Vec::new();
        io::stdin().read_to_end(&mut input).unwrap();
        let mut r = Reader(&input);
        let mode = r.take(1)[0];
        if mode == 0 {
            let base_count = r.u64() as usize;
            let target_count = r.u64() as usize;
            let reject = r.u64();
            assert!(reject <= 2);
            let base: Vec<_> = (0..base_count).map(|_| r.row()).collect();
            let target: Vec<_> = (0..target_count).map(|_| r.row()).collect();
            assert!(r.0.is_empty());
            emit(&base, &target, reject);
        } else {
            assert_eq!(mode, 1);
            let count = r.u64();
            let variant = r.u64();
            assert!(count <= 1_000_001 && variant <= 2 && r.0.is_empty());
            let target: Vec<_> = (1..=count)
                .map(|index| TargetRowV0 {
                    namespace: b"stream".to_vec(),
                    key: index.to_be_bytes().to_vec(),
                    value: vec![(index % 251) as u8],
                })
                .collect();
            let base = match variant {
                0 => Vec::new(),
                1 => vec![TargetRowV0 {
                    namespace: b"stream".to_vec(),
                    key: 0u64.to_be_bytes().to_vec(),
                    value: vec![99],
                }],
                2 => target.clone(),
                _ => unreachable!(),
            };
            emit(&base, &target, 0);
        }
    }
}
fn main() {
    hia_derive_data_reference::main();
}
