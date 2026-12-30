//! Rust 2021 consumer of the exact u32, six-word AArch64 static ABI.
use std::io::{self, Read, Write};

extern "C" {
    fn trnm_executor_schedule_aarch64_hia_v1(
        input: *const u8,
        input_bytes: usize,
        output: *mut u8,
        output_bytes: usize,
        scratch: *mut u8,
        scratch_bytes: usize,
    ) -> u32;
}

const LIMIT: u64 = 8 << 20;
const GUARD: usize = 64;

fn word(reader: &mut impl Read) -> io::Result<u64> {
    let mut raw = [0; 8];
    reader.read_exact(&mut raw)?;
    Ok(u64::from_le_bytes(raw))
}

fn extent(value: u64) -> Result<usize, &'static str> {
    if value <= LIMIT {
        Ok(value as usize)
    } else {
        Err("qualification extent exceeds 8 MiB")
    }
}

fn offset(base: &[u8], residue: u64) -> Result<usize, &'static str> {
    if residue > 7 {
        return Err("invalid pointer residue");
    }
    Ok(16 + ((residue as usize + 8 - (base.as_ptr() as usize & 7)) & 7))
}

fn equal_outside(before: &[u8], after: &[u8], start: usize, end: usize) -> bool {
    before[..start] == after[..start] && before[end..] == after[end..]
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if usize::BITS != 64 {
        return Err("LP64 AArch64 ABI required".into());
    }
    let mut input_stream = io::stdin().lock();
    let mut output_stream = io::BufWriter::new(io::stdout().lock());
    let mut magic = [0; 8];
    input_stream.read_exact(&mut magic)?;
    if &magic != b"EXABI001" {
        return Err("invalid qualification request".into());
    }
    let count = word(&mut input_stream)?;
    if !(1..=16384).contains(&count) {
        return Err("invalid qualification row count".into());
    }
    let mut maxima = [0usize; 3];
    for value in &mut maxima {
        *value = extent(word(&mut input_stream)?)?;
    }
    let mut input = vec![0x69; maxima[0] + GUARD];
    let mut output = vec![0xa7; maxima[1] + GUARD];
    let mut scratch = vec![0xc4; maxima[2] + GUARD];
    let output_before = output.clone();
    output_stream.write_all(b"EXRES001")?;
    output_stream.write_all(&count.to_le_bytes())?;
    for _ in 0..count {
        let mut lengths = [0usize; 3];
        for (index, value) in lengths.iter_mut().enumerate() {
            *value = extent(word(&mut input_stream)?)?;
            if *value > maxima[index] {
                return Err("row exceeds declared arena".into());
            }
        }
        let used = extent(word(&mut input_stream)?)?.min(lengths[2]);
        let mut residues = [0u64; 3];
        for value in &mut residues {
            *value = word(&mut input_stream)?;
        }
        let starts = [
            offset(&input, residues[0])?,
            offset(&output, residues[1])?,
            offset(&scratch, residues[2])?,
        ];
        input.fill(0x69);
        output.fill(0xa7);
        input_stream.read_exact(&mut input[starts[0]..starts[0] + lengths[0]])?;
        let input_before = input.clone();
        let scratch_before = scratch.clone();
        // Separate allocations, checked offsets/extents, and no live references
        // to their elements cross this one FFI call. All pointers stay valid.
        let (status, addresses) = unsafe {
            let a = input.as_ptr().add(starts[0]);
            let o = output.as_mut_ptr().add(starts[1]);
            let s = scratch.as_mut_ptr().add(starts[2]);
            (
                trnm_executor_schedule_aarch64_hia_v1(a, lengths[0], o, lengths[1], s, lengths[2]),
                [a as usize, o as usize, s as usize],
            )
        };
        let mut flags = u32::from(input == input_before);
        flags |= u32::from(equal_outside(
            &output_before,
            &output,
            starts[1],
            starts[1] + lengths[1],
        )) << 1;
        flags |= u32::from(equal_outside(
            &scratch_before,
            &scratch,
            starts[2],
            starts[2] + lengths[2],
        )) << 2;
        flags |= u32::from(equal_outside(
            &scratch_before,
            &scratch,
            starts[2],
            starts[2] + used,
        )) << 3;
        flags |= u32::from(scratch_before == scratch) << 4;
        for (index, address) in addresses.into_iter().enumerate() {
            flags |= u32::from(address % 8 == residues[index] as usize) << (5 + index);
        }
        output_stream.write_all(&status.to_le_bytes())?;
        output_stream.write_all(&flags.to_le_bytes())?;
        output_stream.write_all(&(lengths[1] as u64).to_le_bytes())?;
        for address in addresses {
            output_stream.write_all(&(address as u64).to_le_bytes())?;
        }
        output_stream.write_all(&output[starts[1]..starts[1] + lengths[1]])?;
    }
    if input_stream.read(&mut [0; 1])? != 0 {
        return Err("trailing qualification request bytes".into());
    }
    output_stream.flush()?;
    Ok(())
}
