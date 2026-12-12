use std::cell::Cell;
use std::convert::Infallible;
use std::io::{Read, Write};
use trnm_state_import::{
    Digest32V0, IncrementalDeltaErrorV0, MigrationErrorV0, SourceCheckpointContextV0,
    TargetDeltaRowV0, TargetRootBuilderV0, TargetRowV0, derive_incremental_delta_v0,
};

fn d(x: u8) -> Digest32V0 {
    Digest32V0([x; 32])
}

struct RootFixture(Cell<u8>);
impl TargetRootBuilderV0 for RootFixture {
    type Error = Infallible;

    fn recompute_target_root<'a, I>(
        &self,
        schema: Digest32V0,
        rows: I,
    ) -> Result<Digest32V0, Infallible>
    where
        I: IntoIterator<Item = &'a TargetRowV0>,
    {
        assert_eq!(schema, d(22));
        rows.into_iter().for_each(|row| row.validate().unwrap());
        let call = self.0.get();
        self.0.set(call + 1);
        Ok(d(24 + call))
    }
}

fn context(height: u64, root: u8) -> SourceCheckpointContextV0 {
    SourceCheckpointContextV0 {
        chain_id: d(1),
        protocol_digest: d(2),
        checkpoint_digest: d(root + 5),
        block_id: d(root + 8),
        height,
        epoch: 50,
        state_root: d(root),
        validator_set_digest: d(3),
        finality_proof_digest: d(4),
    }
}

fn take<'a>(input: &mut &'a [u8], width: usize) -> &'a [u8] {
    let (head, rest) = input.split_at(width);
    *input = rest;
    head
}

fn rows(input: &mut &[u8], count: u64) -> Vec<TargetRowV0> {
    (0..count)
        .map(|_| {
            let ns = u32::from_le_bytes(take(input, 4).try_into().unwrap()) as usize;
            let key = u32::from_le_bytes(take(input, 4).try_into().unwrap()) as usize;
            let val = u32::from_le_bytes(take(input, 4).try_into().unwrap()) as usize;
            assert_eq!(take(input, 4), [1, 0, 0, 0]);
            TargetRowV0 {
                namespace: take(input, ns).to_vec(),
                key: take(input, key).to_vec(),
                value: take(input, val).to_vec(),
            }
        })
        .collect()
}

fn observe(mut input: &[u8], out: &mut impl Write) -> std::io::Result<()> {
    let a = u64::from_be_bytes(take(&mut input, 8).try_into().unwrap());
    let b = u64::from_be_bytes(take(&mut input, 8).try_into().unwrap());
    let base = rows(&mut input, a);
    let target = rows(&mut input, b);
    assert!(input.is_empty());
    let owner = RootFixture(Cell::new(0));
    match derive_incremental_delta_v0(
        d(21),
        d(22),
        context(10, 24),
        context(11, 25),
        &base,
        &target,
        &owner,
    ) {
        Ok(delta) => {
            assert_eq!(owner.0.get(), 2);
            assert_eq!(delta.canonical_digest(), delta.delta_digest);
            out.write_all(&[0, u8::try_from(delta.entries.len()).unwrap()])?;
            for entry in delta.entries {
                let (table, lane) = if entry.value.is_some() {
                    (&target, 128)
                } else {
                    (&base, 0)
                };
                let index = table
                    .binary_search_by(|row| {
                        (row.namespace.as_slice(), row.key.as_slice())
                            .cmp(&(entry.namespace.as_slice(), entry.key.as_slice()))
                    })
                    .unwrap();
                if let Some(value) = entry.value.as_ref() {
                    assert_eq!(value, &table[index].value);
                }
                assert_eq!(
                    entry.operation_digest,
                    TargetDeltaRowV0::canonical_digest(
                        &entry.namespace,
                        &entry.key,
                        entry.value.as_deref()
                    )
                );
                out.write_all(&[lane + u8::try_from(index).unwrap()])?;
            }
            Ok(())
        }
        Err(IncrementalDeltaErrorV0::Protocol(error)) => {
            assert_eq!(owner.0.get(), 0);
            let status = match error {
                MigrationErrorV0::RowsNotStrictlyOrdered => 109,
                MigrationErrorV0::InvalidTargetRow => 118,
                _ => panic!("unexpected protocol refusal: {error:?}"),
            };
            out.write_all(&[status])
        }
        Err(IncrementalDeltaErrorV0::RootBuilder(never)) => match never {},
    }
}

fn main() -> std::io::Result<()> {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input)?;
    let mut remaining = input.as_slice();
    let mut output = std::io::stdout().lock();
    while !remaining.is_empty() {
        let size = u32::from_le_bytes(take(&mut remaining, 4).try_into().unwrap()) as usize;
        observe(take(&mut remaining, size), &mut output)?;
    }
    Ok(())
}
