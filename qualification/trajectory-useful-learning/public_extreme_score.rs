//! Local, ephemeral scorer for the frozen binary-input Q24 benchmark. No activation path.
use std::io::{self, Read, Write};

fn require(ok: bool) -> io::Result<()> {
    if !ok {
        return Err(io::ErrorKind::InvalidData.into());
    }
    Ok(())
}

fn read<const N: usize>(r: &mut impl Read) -> io::Result<[u8; N]> {
    let mut data = [0; N];
    r.read_exact(&mut data)?;
    Ok(data)
}

fn index(r: &mut impl Read) -> io::Result<usize> {
    Ok(u16::from_le_bytes(read(r)?) as usize)
}

struct Input {
    ones: Vec<usize>,
    route: usize,
}

impl Input {
    fn new(mut bits: u64) -> Self {
        let route = 1 + (bits & 1) as usize;
        let mut ones = Vec::with_capacity(bits.count_ones() as usize);
        while bits != 0 {
            ones.push(bits.trailing_zeros() as usize);
            bits &= bits - 1;
        }
        Self { ones, route }
    }

    fn winner(&self, rows: &[i32]) -> u8 {
        let mut best = i64::MIN;
        let mut winner = 255;
        for (i, row) in rows.chunks_exact(65).enumerate() {
            let mut score = i64::from(row[64]);
            for &k in &self.ones {
                score += i64::from(row[k]);
            }
            if score > best {
                best = score;
                winner = i as u8;
            } else if score == best {
                winner = 255;
            }
        }
        winner
    }
}

fn run(mut r: impl Read, mut w: impl Write) -> io::Result<()> {
    require(read::<4>(&mut r)? == *b"EX01")?;
    let domain = read::<1>(&mut r)?[0];
    let classes = read::<1>(&mut r)?[0] as usize;
    let masks = index(&mut r)?;
    let count = index(&mut r)?;
    require(
        matches!((domain, classes), (0, 15) | (1, 16))
            && (2..=4096).contains(&masks)
            && masks.is_power_of_two()
            && (1..=2048).contains(&count),
    )?;
    let mut inputs = Vec::with_capacity(count);
    for _ in 0..count {
        inputs.push(Input::new(u64::from_le_bytes(read(&mut r)?)));
    }
    let size = classes * 65;
    let mut rows = Vec::with_capacity(size * 3 * masks);
    let mut block = vec![0; size * 3 * 4];
    for _ in 0..masks {
        r.read_exact(&mut block)?;
        for chunk in block.chunks_exact(4) {
            let x = i32::from_le_bytes(chunk.try_into().unwrap());
            require(x.unsigned_abs() <= 8 << 24)?;
            rows.push(x);
        }
    }
    let mut last = vec![0; 2 * masks];
    w.write_all(b"OK")?;
    w.flush()?;
    loop {
        let mode = read::<1>(&mut r)?[0] as usize;
        if mode == 255 {
            return require(r.read(&mut [0])? == 0);
        }
        let start = index(&mut r)?;
        let end = index(&mut r)?;
        let n = index(&mut r)?;
        require(
            mode <= 1 && start < end && end <= count && end - start <= 16 && n > 0 && n <= masks,
        )?;
        let mut winners = Vec::with_capacity((end - start) * n);
        let mut next = 0;
        for _ in 0..n {
            let mask = index(&mut r)?;
            require(mask >= next && mask < masks && last[mode * masks + mask] == start)?;
            last[mode * masks + mask] = end;
            next = mask + 1;
            for x in &inputs[start..end] {
                let head = if mode == 0 { 0 } else { x.route };
                let begin = (3 * mask + head) * size;
                winners.push(x.winner(&rows[begin..begin + size]));
            }
        }
        w.write_all(&winners)?;
        w.flush()?;
    }
}

fn main() {
    if run(io::stdin().lock(), io::stdout().lock()).is_err() {
        std::process::exit(2);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tie_and_high_bit() {
        let x = Input::new((1_u64 << 63) + 1);
        let mut rows = [0; 195];
        assert_eq!(x.route, 2);
        assert_eq!(x.winner(&rows), 255);
        rows[63] = 1;
        assert_eq!(x.winner(&rows), 0);
        rows[65] = 1;
        assert_eq!(x.winner(&rows), 255);
        rows[194] = 2;
        assert_eq!(x.winner(&rows), 2);
        assert_eq!(Input::new(0).route, 1);
    }

    #[test]
    fn exceeds_i32() {
        let mut rows = [8 << 24; 130];
        rows[0] -= 1;
        assert_eq!(Input::new(u64::MAX).winner(&rows), 1);
        assert_eq!(Input::new(0).winner(&rows), 255);
    }

    fn packet() -> Vec<u8> {
        let mut data = b"EX01\0\x0f\x02\0\x02\0".to_vec();
        data.extend(0u64.to_le_bytes());
        data.extend(1u64.to_le_bytes());
        let size = 15 * 65;
        let mut rows = vec![0i32; 2 * 3 * size];
        for j in 0..6 {
            rows[j * size + (j + 1) * 65 + 64] = 1;
        }
        for v in rows {
            data.extend(v.to_le_bytes());
        }
        data
    }

    #[test]
    fn mode_and_mask() {
        let mut data = packet();
        let ask = [0, 0, 0, 2, 0, 2, 0, 0, 0, 1, 0];
        data.extend(ask);
        data.push(1);
        data.extend(&ask[1..]);
        data.push(255);
        let mut out = Vec::new();
        run(data.as_slice(), &mut out).unwrap();
        assert_eq!(out, b"OK\x01\x01\x04\x04\x02\x03\x05\x06");
    }

    #[test]
    fn rejects_bad_inputs() {
        let mut data = packet();
        for msg in [
            &[255, 1][..],
            &[],
            &[2, 0, 0, 2, 0, 1, 0, 0, 0, 255],
            &[0, 0, 0, 1, 0, 2, 0, 0, 0, 0, 0, 255],
            &[0, 0, 0, 1, 0, 1, 0, 2, 0, 255],
            &[0, 1, 0, 2, 0, 1, 0, 0, 0, 255],
            &[0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 255],
        ] {
            let mut invalid = data.clone();
            invalid.extend(msg);
            assert!(run(invalid.as_slice(), io::sink()).is_err());
        }
        data.push(255);
        data[4] = 1;
        assert!(run(data.as_slice(), io::sink()).is_err());
        data[4] = 0;
        data[26..30].copy_from_slice(&i32::MIN.to_le_bytes());
        assert!(run(data.as_slice(), io::sink()).is_err());
    }
}
