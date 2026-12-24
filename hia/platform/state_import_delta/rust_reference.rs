// Appended after the complete, byte-exact active M13 source. This adapter does
// not construct VerifiedSourceCheckpointContextV0 or issue finality authority.
mod hia_delta_owner_reference {
    use super::*;
    use std::cell::{Cell, RefCell};
    use std::io::{self, Read, Write};

    struct Reader<'a>(&'a [u8]);
    impl<'a> Reader<'a> {
        fn take(&mut self, n: usize) -> &'a [u8] {
            let (a, b) = self.0.split_at(n);
            self.0 = b;
            a
        }
        fn u64(&mut self) -> u64 {
            u64::from_le_bytes(self.take(8).try_into().unwrap())
        }
        fn digest(&mut self) -> Digest32V0 {
            Digest32V0(self.take(32).try_into().unwrap())
        }
        fn row(&mut self) -> TargetRowV0 {
            let n = self.u64() as usize;
            let k = self.u64() as usize;
            let v = self.u64() as usize;
            TargetRowV0 {
                namespace: self.take(n).to_vec(),
                key: self.take(k).to_vec(),
                value: self.take(v).to_vec(),
            }
        }
        fn delta(&mut self, digest_present: bool) -> TargetDeltaRowV0 {
            let n = self.u64() as usize;
            let k = self.u64() as usize;
            let v = self.u64() as usize;
            let tag = self.u64();
            assert!(tag == 1 || (tag == 0 && v == 0));
            let namespace = self.take(n).to_vec();
            let key = self.take(k).to_vec();
            let value = if tag == 1 {
                Some(self.take(v).to_vec())
            } else {
                None
            };
            let operation_digest = if digest_present {
                self.digest()
            } else {
                TargetDeltaRowV0::canonical_digest(&namespace, &key, value.as_deref())
            };
            TargetDeltaRowV0 {
                namespace,
                key,
                value,
                operation_digest,
            }
        }
    }
    fn status(error: MigrationErrorV0) -> u64 {
        match error {
            MigrationErrorV0::InvalidDeltaRow => 101,
            MigrationErrorV0::RowsNotStrictlyOrdered => 109,
            MigrationErrorV0::DeltaRootMismatch => 112,
            MigrationErrorV0::InvalidSourceCheckpointContext => 113,
            MigrationErrorV0::InvalidIncrementalDelta => 114,
            MigrationErrorV0::BaseStateMismatch => 115,
            MigrationErrorV0::SourceCheckpointContextMismatch => 117,
            MigrationErrorV0::InvalidTargetRow => 80,
            MigrationErrorV0::TargetStateMismatch => 119,
            MigrationErrorV0::TargetRowsOutOfBounds => 97,
            other => panic!("unexpected actual original refusal: {other:?}"),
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
        for d in [
            c.chain_id,
            c.protocol_digest,
            c.checkpoint_digest,
            c.block_id,
        ] {
            out.extend(d.0);
        }
        out.extend(c.height.to_be_bytes());
        out.extend(c.epoch.to_be_bytes());
        for d in [
            c.state_root,
            c.validator_set_digest,
            c.finality_proof_digest,
        ] {
            out.extend(d.0);
        }
    }
    fn read_context(r: &mut Reader<'_>) -> SourceCheckpointContextV0 {
        SourceCheckpointContextV0 {
            chain_id: r.digest(),
            protocol_digest: r.digest(),
            checkpoint_digest: r.digest(),
            block_id: r.digest(),
            height: u64::from_be_bytes(r.take(8).try_into().unwrap()),
            epoch: u64::from_be_bytes(r.take(8).try_into().unwrap()),
            state_root: r.digest(),
            validator_set_digest: r.digest(),
            finality_proof_digest: r.digest(),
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
    fn read_header(r: &mut Reader<'_>, count: usize) -> IncrementalStateDeltaV0 {
        let source_context = read_context(r);
        let target_context = read_context(r);
        let mut d = IncrementalStateDeltaV0 {
            source_context,
            target_context,
            plan_digest: r.digest(),
            target_schema_digest: r.digest(),
            base_rows_digest: r.digest(),
            base_state_root: r.digest(),
            target_rows_digest: r.digest(),
            target_state_root: r.digest(),
            base_row_count: u64::from_be_bytes(r.take(8).try_into().unwrap()),
            target_row_count: u64::from_be_bytes(r.take(8).try_into().unwrap()),
            delta_root: r.digest(),
            delta_digest: r.digest(),
            entries: Vec::new(),
        };
        assert_eq!(
            u64::from_be_bytes(r.take(8).try_into().unwrap()),
            count as u64
        );
        d.entries.reserve(count);
        d
    }
    // This deterministic test-only root lets the actual public function reach
    // its second owner boundary. It is explicitly not an M06 state mapping.
    fn fixture_root<'a>(
        schema: Digest32V0,
        rows: impl IntoIterator<Item = &'a TargetRowV0>,
    ) -> Digest32V0 {
        let mut stream = Sha256::new();
        stream.update(b"trnm.migration.target-rows.v0");
        for row in rows {
            stream.update(ExportRowV0::canonical_digest(&row.namespace, &row.key, &row.value).0);
        }
        let digest: [u8; 32] = stream.finalize().into();
        Digest32V0::hash(
            b"trnm.test.private-delta-projection.v1",
            &[&schema.0, &digest],
        )
    }
    fn construct(
        base: &[TargetRowV0],
        golden: &[TargetRowV0],
        entries: Vec<TargetDeltaRowV0>,
    ) -> IncrementalStateDeltaV0 {
        let schema = Digest32V0([12; 32]);
        let source = context(1, fixture_root(schema, base));
        let target = context(2, fixture_root(schema, golden));
        let delta_root = incremental_delta_root_v0(
            &entries
                .iter()
                .map(|r| r.operation_digest)
                .collect::<Vec<_>>(),
        );
        let mut d = IncrementalStateDeltaV0 {
            plan_digest: Digest32V0([11; 32]),
            target_schema_digest: schema,
            source_context: source,
            target_context: target,
            base_rows_digest: target_rows_digest_v0(base),
            base_state_root: source.state_root,
            target_rows_digest: target_rows_digest_v0(golden),
            target_state_root: target.state_root,
            base_row_count: base.len() as u64,
            target_row_count: golden.len() as u64,
            delta_root,
            delta_digest: Digest32V0([0; 32]),
            entries,
        };
        d.delta_digest = d.canonical_digest();
        d
    }
    struct Observation {
        count: u64,
        root: Digest32V0,
        ordered: [u8; 32],
        target: [u8; 32],
        samples: Vec<(u64, TargetRowV0)>,
    }
    struct Observer<'a> {
        calls: Cell<u64>,
        expected: Option<&'a [TargetRowV0]>,
        output: RefCell<Option<Observation>>,
    }
    impl TargetRootBuilderV0 for Observer<'_> {
        type Error = io::Error;
        fn recompute_target_root<'a, I>(
            &self,
            schema: Digest32V0,
            rows: I,
        ) -> Result<Digest32V0, Self::Error>
        where
            I: IntoIterator<Item = &'a TargetRowV0>,
        {
            let ordered: Vec<_> = rows.into_iter().collect();
            let call = self.calls.replace(self.calls.get() + 1);
            if call == 0 {
                return Ok(fixture_root(schema, ordered));
            }
            assert_eq!(call, 1);
            if let Some(expected) = self.expected {
                assert!(ordered.iter().copied().eq(expected.iter()));
            }
            let leaves: Vec<_> = ordered
                .iter()
                .map(|r| ExportRowV0::canonical_digest(&r.namespace, &r.key, &r.value))
                .collect();
            let mut order_hash = Sha256::new();
            order_hash.update(b"trnm.migration.ordered-rows.v0");
            let mut target_hash = Sha256::new();
            target_hash.update(b"trnm.migration.target-rows.v0");
            for leaf in &leaves {
                order_hash.update(leaf.0);
                target_hash.update(leaf.0);
            }
            let indices: Vec<usize> = if ordered.len() <= 1024 {
                (0..ordered.len()).collect()
            } else {
                vec![0, ordered.len() / 2, ordered.len() - 1]
            };
            *self.output.borrow_mut() = Some(Observation {
                count: ordered.len() as u64,
                root: merkle_root_v0(&leaves),
                ordered: order_hash.finalize().into(),
                target: target_hash.finalize().into(),
                samples: indices
                    .into_iter()
                    .map(|n| (n as u64, ordered[n].clone()))
                    .collect(),
            });
            Err(io::Error::other(
                "explicit test-only second root boundary refusal",
            ))
        }
    }
    fn emit(
        d: &IncrementalStateDeltaV0,
        supplied: [SourceCheckpointContextV0; 2],
        base: Option<&[TargetRowV0]>,
        golden: Option<&[TargetRowV0]>,
        emit_operations: bool,
    ) {
        let valid = d.validate().err().map_or(0, status);
        let observer = Observer {
            calls: Cell::new(0),
            expected: golden,
            output: RefCell::new(None),
        };
        let applied = if let Some(base) = base {
            match apply_incremental_delta_v0(d, &supplied[0], &supplied[1], base, &observer) {
                Err(IncrementalDeltaErrorV0::Protocol(e)) => status(e),
                Err(IncrementalDeltaErrorV0::RootBuilder(_)) => {
                    assert_eq!(observer.calls.get(), 2);
                    130
                }
                Ok(_) => panic!("observer must refuse the second boundary"),
            }
        } else {
            u64::MAX
        };
        let mut out = io::BufWriter::new(io::stdout().lock());
        out.write_all(b"DORACLE1").unwrap();
        for word in [valid, applied, observer.calls.get()] {
            out.write_all(&word.to_le_bytes()).unwrap();
        }
        out.write_all(&pack_header(d)).unwrap();
        let mut contexts = Vec::new();
        for c in supplied {
            pack_context(c, &mut contexts);
        }
        out.write_all(&contexts).unwrap();
        let emitted = if emit_operations {
            d.entries.len() as u64
        } else {
            0
        };
        out.write_all(&emitted.to_le_bytes()).unwrap();
        if emit_operations {
            for entry in &d.entries {
                out.write_all(&entry.operation_digest.0).unwrap();
            }
        }
        let observation = observer.output.borrow();
        out.write_all(&u64::from(observation.is_some()).to_le_bytes())
            .unwrap();
        if let Some(o) = observation.as_ref() {
            out.write_all(&o.count.to_le_bytes()).unwrap();
            out.write_all(&o.root.0).unwrap();
            out.write_all(&o.ordered).unwrap();
            out.write_all(&o.target).unwrap();
            out.write_all(&(o.samples.len() as u64).to_le_bytes())
                .unwrap();
            for (index, row) in &o.samples {
                for word in [
                    *index,
                    row.namespace.len() as u64,
                    row.key.len() as u64,
                    row.value.len() as u64,
                ] {
                    out.write_all(&word.to_le_bytes()).unwrap();
                }
                out.write_all(&row.namespace).unwrap();
                out.write_all(&row.key).unwrap();
                out.write_all(&row.value).unwrap();
                out.write_all(
                    &ExportRowV0::canonical_digest(&row.namespace, &row.key, &row.value).0,
                )
                .unwrap();
            }
        }
        out.flush().unwrap();
    }
    pub fn main() {
        let mut input = Vec::new();
        io::stdin().read_to_end(&mut input).unwrap();
        let mut r = Reader(&input);
        let mode = r.take(1)[0];
        match mode {
            0 => {
                let counts = [r.u64(), r.u64(), r.u64()];
                let flags = r.u64();
                let base: Vec<_> = (0..counts[0]).map(|_| r.row()).collect();
                let golden: Vec<_> = (0..counts[1]).map(|_| r.row()).collect();
                let entries: Vec<_> = (0..counts[2]).map(|_| r.delta(false)).collect();
                let mut d = construct(&base, &golden, entries);
                if flags & 1 != 0 {
                    d.entries[0].operation_digest.0[3] ^= 1;
                }
                if flags & 2 != 0 {
                    d.delta_root.0[1] ^= 1;
                }
                if flags & 16 != 0 {
                    d.base_rows_digest.0[7] ^= 1;
                }
                if flags & 32 != 0 {
                    d.target_rows_digest.0[9] ^= 1;
                }
                if flags & 64 != 0 {
                    d.target_row_count += 1;
                }
                if flags & 128 != 0 {
                    d.base_row_count += 1;
                }
                if flags & 256 != 0 {
                    d.source_context.height = 0;
                }
                if flags & 512 != 0 {
                    d.target_context.height = 0;
                }
                if flags & 1024 != 0 {
                    d.plan_digest = Digest32V0([0; 32]);
                }
                if flags & 2048 != 0 {
                    d.target_schema_digest = Digest32V0([0; 32]);
                }
                if flags & 4096 != 0 {
                    d.target_context.chain_id.0[0] ^= 1;
                }
                if flags & 8192 != 0 {
                    d.target_context.protocol_digest.0[0] ^= 1;
                }
                if flags & 16384 != 0 {
                    d.target_context.height = d.source_context.height;
                }
                if flags & 32768 != 0 {
                    d.target_context.epoch = 2;
                }
                if flags & 65536 != 0 {
                    d.source_context.epoch = u64::MAX;
                    d.target_context.epoch = u64::MAX;
                }
                if flags & 131072 != 0 {
                    d.base_state_root.0[0] ^= 1;
                }
                if flags & 262144 != 0 {
                    d.target_state_root.0[0] ^= 1;
                }
                if flags & 1048576 != 0 {
                    d.base_row_count = MAX_EXPORT_ROWS_V0 + 1;
                }
                if flags & 2097152 != 0 {
                    d.target_row_count = MAX_EXPORT_ROWS_V0 + 1;
                }
                d.delta_digest = d.canonical_digest();
                if flags & 524288 != 0 {
                    d.delta_digest.0[5] ^= 1;
                }
                let mut supplied = [d.source_context, d.target_context];
                if flags & 4 != 0 {
                    supplied[0].height = supplied[0].height.saturating_add(13);
                }
                if flags & 8 != 0 {
                    supplied[1].protocol_digest.0[0] ^= 1;
                }
                emit(&d, supplied, Some(&base), Some(&golden), true);
            }
            1 => {
                let count = r.u64() as usize;
                let mut d = read_header(&mut r, count);
                let supplied = [read_context(&mut r), read_context(&mut r)];
                let base_count = r.u64();
                let base: Vec<_> = (0..base_count).map(|_| r.row()).collect();
                d.entries = (0..count).map(|_| r.delta(true)).collect();
                emit(&d, supplied, Some(&base), None, true);
            }
            2 => {
                let count = r.u64() as usize;
                assert!(count <= MAX_INCREMENTAL_DELTA_ROWS_V0 + 1);
                let mut d = construct(&[], &[], Vec::new());
                d.entries = vec![
                    TargetDeltaRowV0 {
                        namespace: Vec::new(),
                        key: Vec::new(),
                        value: None,
                        operation_digest: Digest32V0([0; 32]),
                    };
                    count
                ];
                d.delta_digest = d.canonical_digest();
                emit(&d, [d.source_context, d.target_context], None, None, false);
            }
            3 => {
                let count = r.u64();
                assert!((65_569..=MAX_INCREMENTAL_DELTA_ROWS_V0 as u64).contains(&count));
                let golden: Vec<_> = (0..count)
                    .map(|n| TargetRowV0 {
                        namespace: b"stream".to_vec(),
                        key: n.to_be_bytes().to_vec(),
                        value: vec![(n % 251) as u8],
                    })
                    .collect();
                let entries = golden
                    .iter()
                    .map(|row| TargetDeltaRowV0 {
                        namespace: row.namespace.clone(),
                        key: row.key.clone(),
                        value: Some(row.value.clone()),
                        operation_digest: TargetDeltaRowV0::canonical_digest(
                            &row.namespace,
                            &row.key,
                            Some(&row.value),
                        ),
                    })
                    .collect();
                let d = construct(&[], &golden, entries);
                emit(
                    &d,
                    [d.source_context, d.target_context],
                    Some(&[]),
                    Some(&golden),
                    true,
                );
            }
            _ => panic!("unsupported explicit original fixture mode"),
        }
        assert!(r.0.is_empty(), "fixture must be consumed exactly");
    }
}
fn main() {
    hia_delta_owner_reference::main();
}
