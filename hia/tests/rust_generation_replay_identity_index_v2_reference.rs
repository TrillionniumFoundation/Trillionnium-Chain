use std::{
    collections::BTreeMap,
    io::{self, Read, Write},
};

type Key = [u8; 32];
type Index = BTreeMap<Key, u64>;

fn step(records: &mut Index, tasks: &mut Index, ops: &mut Index, packet: &[u8]) -> (u32, u64) {
    let (&kind, fields) = packet.split_first().unwrap();
    let first: Key = fields[..32].try_into().unwrap();
    if kind < 3 {
        let index = match kind {
            0 => records,
            1 => tasks,
            _ => ops,
        };
        return index.get(&first).copied().map_or((1, 0), |r| (0, r));
    }
    let second: Key = fields[32..64].try_into().unwrap();
    if kind == 3 {
        if records.contains_key(&first) || tasks.contains_key(&second) {
            return (2, 0);
        }
        if records.len() == 4096 {
            return (3, 0);
        }
        let row = records.len() as u64;
        records.insert(first, row);
        tasks.insert(second, row);
        (0, row)
    } else {
        let Some(&row) = records.get(&second) else {
            return (1, 0);
        };
        if ops.contains_key(&first) {
            return (2, 0);
        }
        if ops.len() == 8192 {
            return (3, 0);
        }
        ops.insert(first, row);
        (0, row)
    }
}

fn main() -> io::Result<()> {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes)?;
    let (mut records, mut tasks, mut ops) = (Index::new(), Index::new(), Index::new());
    let mut left = bytes.as_slice();
    let mut out = io::stdout().lock();
    while !left.is_empty() {
        let (size, tail) = left.split_at(1);
        let (packet, rest) = tail.split_at(usize::from(size[0]));
        let (status, row) = step(&mut records, &mut tasks, &mut ops, packet);
        out.write_all(&status.to_le_bytes())?;
        out.write_all(&row.to_le_bytes())?;
        left = rest;
    }
    Ok(())
}
