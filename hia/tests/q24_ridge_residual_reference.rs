//! Standalone numerical oracle for the QRR1 profile. No owner authority.
//! The residual block below is copied byte-for-byte from the pinned Hepta
//! native certificate. Input adapters do not exercise its private-statistics,
//! candidate-generation, authorization or gap-normalization interfaces.
use std::io::{self, Read, Write};
const Q: i128 = 1 << 24;
const MAX_RESIDUAL: u128 = 24_536_064 * (1_u128 << 72);
#[derive(Debug)]
enum CellHeadRidgeError { Numerical }
struct CellHeadV1 { weights: [i32; 3], bias: [i32; 1] }
impl CellHeadV1 {
    fn weights_q24(&self) -> &[i32] { &self.weights }
    fn bias_q24(&self) -> &[i32] { &self.bias }
}
struct Moments { gram_q48: [i128; 16], rhs_q48: [i128; 4] }
fn original_residuals(moments: &Moments, head: &CellHeadV1, parent: &CellHeadV1,
                      ridge_q24: u64) -> Result<Vec<u128>, CellHeadRidgeError> {
    let (d, p, k) = (3, 4, 1);
    let coefficient = |h: &CellHeadV1, row: usize, column: usize| {
        i128::from(if column == d {
            h.bias_q24()[row]
        } else {
            h.weights_q24()[row * d + column]
        })
    };
    let l = i128::from(ridge_q24);
    let mut residuals = Vec::with_capacity(k * p);
    for row in 0..k {
        for i in 0..p {
            let mut dot = 0_i128;
            for j in 0..p {
                let product = coefficient(head, row, j)
                    .checked_mul(moments.gram_q48[j * p + i])
                    .ok_or(CellHeadRidgeError::Numerical)?;
                dot = dot
                    .checked_add(product)
                    .ok_or(CellHeadRidgeError::Numerical)?;
            }
            let delta = coefficient(head, row, i)
                .checked_sub(coefficient(parent, row, i))
                .ok_or(CellHeadRidgeError::Numerical)?;
            let offset = l
                .checked_mul(delta)
                .and_then(|v| v.checked_sub(moments.rhs_q48[row * p + i]))
                .and_then(|v| Q.checked_mul(v))
                .ok_or(CellHeadRidgeError::Numerical)?;
            let residual = dot
                .checked_add(offset)
                .ok_or(CellHeadRidgeError::Numerical)?
                .unsigned_abs();
            if residual > MAX_RESIDUAL {
                return Err(CellHeadRidgeError::Numerical);
            }
            residuals.push(residual);
        }
    }
    Ok(residuals)
}
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().take(1_048_577).read_to_end(&mut input)?;
    assert!(input.len() <= 1_048_576 && input.len().is_multiple_of(96));
    let mut output = io::stdout().lock();
    for wire in input.chunks_exact(96) {
        assert_eq!(&wire[..4], b"QRR1");
        let index = u32::from_le_bytes(wire[4..8].try_into().unwrap()) as usize;
        assert!(index < 4);
        assert_eq!(&wire[68..72], &[0; 4]);
        let weights: [i32; 4] = std::array::from_fn(|j| {
            i32::from_le_bytes(wire[8 + 4*j..12 + 4*j].try_into().unwrap())
        });
        let gram: [i128; 4] = std::array::from_fn(|j| {
            i128::from(i64::from_le_bytes(wire[24 + 8*j..32 + 8*j].try_into().unwrap()))
        });
        let ridge = u64::from_le_bytes(wire[56..64].try_into().unwrap());
        let prior_i = i32::from_le_bytes(wire[64..68].try_into().unwrap());
        let rhs = i128::from(i64::from_le_bytes(wire[72..80].try_into().unwrap()));
        assert!((1..=1_000_000 * (1 << 24)).contains(&ridge));
        assert!(weights.iter().all(|v| i64::from(*v).abs() <= 8 << 24));
        assert!(i64::from(prior_i).abs() <= 8 << 24);
        assert!(gram.iter().all(|v| v.abs() <= 1_i128 << 62));
        assert!(rhs.abs() <= 1_i128 << 62);
        let mut parent = weights;
        parent[index] = prior_i;
        let head = CellHeadV1 { weights: weights[..3].try_into().unwrap(), bias: [weights[3]] };
        let parent = CellHeadV1 { weights: parent[..3].try_into().unwrap(), bias: [parent[3]] };
        let mut moments = Moments { gram_q48: [0; 16], rhs_q48: [0; 4] };
        for j in 0..4 { moments.gram_q48[j*4 + index] = gram[j]; }
        moments.rhs_q48[index] = rhs;
        let original = original_residuals(&moments, &head, &parent, ridge).expect("bounded arithmetic");
        assert!(original.iter().enumerate().all(|(j, v)| j == index || *v == 0));
        output.write_all(&original[index].to_le_bytes())?;
    }
    Ok(())
}
