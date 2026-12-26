//! Additional entry point for the same trial function in contention.rs.
//! Compare three and four provider reader slots at a fixed wire budget.
fn main() {
    let round: usize = std::env::args().nth(1).expect("one round").parse().unwrap();
    assert!(round < 12);
    let payload: Vec<_> = (0..262144usize)
        .map(|i| ((i * 17 + i / CHUNK) % 251) as u8)
        .collect();
    let profiles = if round % 2 == 0 { [2, 3] } else { [3, 2] };
    let workers = if round % 4 < 2 { [3, 4] } else { [4, 3] };
    for profile in profiles {
        for count in workers {
            trial(round, profile, count, LIMITED, &payload);
        }
    }
}
