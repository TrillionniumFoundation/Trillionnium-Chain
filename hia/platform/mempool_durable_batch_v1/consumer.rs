//! Borrowed adapter for the complete HIA ordered local-pool batch operations.
//! The Node retains reconciliation, immutable source custody, M05/M06 and SQL.
#![deny(unsafe_op_in_unsafe_fn)]

const MARK: u8 = 0xa7;
const GUARD: usize = 16;
const CONTRACT: &str = "POOL_BATCH_NATIVE_CONTRACT";
type BorrowedBatch<'a> = (&'a [[u8; 32]], &'a [Vec<u8>]);

pub struct RetainedGroup<'a> {
    pub id: &'a [u8; 32],
    pub state: u8,
    pub rows: Vec<&'a [u8]>,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Projection {
    pub groups: Vec<[u8; 32]>,
    pub transactions: Vec<Vec<u8>>,
}

unsafe extern "C" {
    fn trnm_mempool_durable_batch_hia_v1(
        input: *const u8,
        input_bytes: usize,
        output: *mut u8,
        output_bytes: usize,
        scratch: *mut u8,
        scratch_bytes: usize,
    ) -> u32;
}

fn append_word(out: &mut Vec<u8>, value: usize) -> Result<(), &'static str> {
    out.extend_from_slice(&u64::try_from(value).map_err(|_| CONTRACT)?.to_le_bytes());
    Ok(())
}

fn word(raw: &[u8], at: &mut usize) -> Result<usize, &'static str> {
    let end = at.checked_add(8).ok_or(CONTRACT)?;
    let bytes = raw.get(*at..end).ok_or(CONTRACT)?;
    *at = end;
    usize::try_from(u64::from_le_bytes(bytes.try_into().map_err(|_| CONTRACT)?))
        .map_err(|_| CONTRACT)
}

fn input(
    groups: &[RetainedGroup<'_>],
    limits: Option<(usize, usize)>,
    batch: Option<BorrowedBatch<'_>>,
) -> Result<(Vec<u8>, usize), &'static str> {
    // Admit bounded borrowed extents before allocating or copying. These are
    // the original pool_groups domains; native HIA independently rechecks them.
    if groups.len() > 256 {
        return Err(CONTRACT);
    }
    let mut source_rows = 0usize;
    let mut source_bytes = 0usize;
    for group in groups {
        if group.state > 3 || !(1..=16).contains(&group.rows.len()) {
            return Err(CONTRACT);
        }
        source_rows = source_rows.checked_add(group.rows.len()).ok_or(CONTRACT)?;
        if source_rows > 256 {
            return Err(CONTRACT);
        }
        for raw in &group.rows {
            if !(1..=2048).contains(&raw.len()) {
                return Err(CONTRACT);
            }
            source_bytes = source_bytes.checked_add(raw.len()).ok_or(CONTRACT)?;
        }
    }
    if source_bytes > 524288 {
        return Err(CONTRACT);
    }
    let mut batch_bytes = 0usize;
    if let Some((ids, rows)) = batch {
        // Values outside the complete retained domain cannot equal its prefix.
        // Return the original binding refusal without an unbounded temporary.
        if ids.len() > 256 || rows.len() > 256 {
            return Err("POOL_BATCH_BINDING");
        }
        for raw in rows {
            if !(1..=2048).contains(&raw.len()) {
                return Err("POOL_BATCH_BINDING");
            }
            batch_bytes += raw.len();
        }
        batch_bytes += ids.len() * 32 + rows.len() * 8;
    }
    let source_extent = 64 + groups.len() * 48 + source_rows * 8 + source_bytes;
    let mut wire = Vec::with_capacity(source_extent + batch_bytes);
    wire.extend_from_slice(b"LPBV1\0\0\0");
    append_word(&mut wire, usize::from(batch.is_some()))?;
    let (max_records, max_bytes) = limits.unwrap_or((0, 0));
    append_word(&mut wire, max_records)?;
    append_word(&mut wire, max_bytes)?;
    append_word(&mut wire, groups.len())?;
    append_word(&mut wire, 0)?;
    append_word(&mut wire, batch.map_or(0, |b| b.0.len()))?;
    append_word(&mut wire, batch.map_or(0, |b| b.1.len()))?;
    for group in groups {
        wire.extend_from_slice(group.id);
        append_word(&mut wire, usize::from(group.state))?;
        append_word(&mut wire, group.rows.len())?;
        for raw in &group.rows {
            append_word(&mut wire, raw.len())?;
            wire.extend_from_slice(raw);
        }
    }
    let retained_end = wire.len();
    wire[40..48].copy_from_slice(
        &u64::try_from(retained_end)
            .map_err(|_| CONTRACT)?
            .to_le_bytes(),
    );
    if let Some((ids, rows)) = batch {
        for id in ids {
            wire.extend_from_slice(id);
        }
        for raw in rows {
            append_word(&mut wire, raw.len())?;
            wire.extend_from_slice(raw);
        }
    }
    Ok((wire, retained_end))
}

fn decode(output: &[u8]) -> Result<Projection, &'static str> {
    let mut at = 0;
    let group_count = word(output, &mut at)?;
    let row_count = word(output, &mut at)?;
    let raw_bytes = word(output, &mut at)?;
    let used = word(output, &mut at)?;
    if group_count > 256
        || row_count > 256
        || raw_bytes > 524288
        || used > output.len()
        || used != 32 + 32 * group_count + 8 * row_count + raw_bytes
    {
        return Err(CONTRACT);
    }
    let mut groups = Vec::with_capacity(group_count);
    for _ in 0..group_count {
        let end = at.checked_add(32).ok_or(CONTRACT)?;
        groups.push(
            output
                .get(at..end)
                .ok_or(CONTRACT)?
                .try_into()
                .map_err(|_| CONTRACT)?,
        );
        at = end;
    }
    let mut transactions = Vec::with_capacity(row_count);
    let mut observed = 0usize;
    for _ in 0..row_count {
        let n = word(output, &mut at)?;
        if !(1..=2048).contains(&n) {
            return Err(CONTRACT);
        }
        let end = at.checked_add(n).ok_or(CONTRACT)?;
        transactions.push(output.get(at..end).ok_or(CONTRACT)?.to_vec());
        observed = observed.checked_add(n).ok_or(CONTRACT)?;
        at = end;
    }
    if at != used || observed != raw_bytes || output[used..].iter().any(|b| *b != MARK) {
        return Err(CONTRACT);
    }
    Ok(Projection {
        groups,
        transactions,
    })
}

fn invoke(wire: Vec<u8>, capacity: usize) -> Result<Projection, &'static str> {
    let mut input = vec![MARK; GUARD];
    input.extend_from_slice(&wire);
    input.extend_from_slice(&[MARK; GUARD]);
    let original = input.clone();
    let extent = capacity.checked_add(2 * GUARD).ok_or(CONTRACT)?;
    let mut output = vec![MARK; extent];
    let mut scratch = [0x5a; 13 + 2 * GUARD];
    // Synchronous private disjoint live borrowed buffers, no retained pointers.
    // The linker supplies exactly the source-bound HIA object, without imports.
    let code = unsafe {
        trnm_mempool_durable_batch_hia_v1(
            input[GUARD..].as_ptr(),
            wire.len(),
            output[GUARD..].as_mut_ptr(),
            capacity,
            scratch[GUARD..].as_mut_ptr(),
            13,
        )
    };
    if input != original
        || scratch != [0x5a; 13 + 2 * GUARD]
        || output[..GUARD] != [MARK; GUARD]
        || output[GUARD + capacity..] != [MARK; GUARD]
    {
        return Err(CONTRACT);
    }
    if code != 0 {
        if output.iter().any(|b| *b != MARK) {
            return Err(CONTRACT);
        }
        return Err(match code {
            4 => "POOL_BATCH_LIMIT",
            5 => "POOL_BATCH_BINDING",
            _ => CONTRACT,
        });
    }
    decode(&output[GUARD..GUARD + capacity])
}

pub fn select(
    groups: &[RetainedGroup<'_>],
    max_records: usize,
    max_bytes: usize,
) -> Result<Projection, &'static str> {
    // Match the ordinary Node's limit-before-source/allocation error order.
    if !(1..=256).contains(&max_records) || !(1..=524288).contains(&max_bytes) {
        return Err("POOL_BATCH_LIMIT");
    }
    let (wire, capacity) = input(groups, Some((max_records, max_bytes)), None)?;
    invoke(wire, capacity)
}

pub fn bind(
    groups: &[RetainedGroup<'_>],
    ids: &[[u8; 32]],
    rows: &[Vec<u8>],
) -> Result<Projection, &'static str> {
    let (wire, capacity) = input(groups, None, Some((ids, rows)))?;
    invoke(wire, capacity)
}

pub fn validate(
    groups: &[RetainedGroup<'_>],
    ids: &[[u8; 32]],
    rows: &[Vec<u8>],
) -> Result<(), &'static str> {
    bind(groups, ids, rows).map(|_| ())
}
