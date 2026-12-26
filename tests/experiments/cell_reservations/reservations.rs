fn main() {
    let args: Vec<_> = std::env::args().collect();
    let round: usize = args[1].parse().unwrap();
    let profile: u8 = args[2].parse().unwrap();
    let mask: usize = args[3].parse().unwrap();
    assert!(round < 12 && matches!(profile, 2 | 3));
    assert!(mask < (1 << CLIENTS) && mask.count_ones() >= 3);
    let payload: Vec<_> = (0..262144usize)
        .map(|i| ((i * 17 + i / CHUNK) % 251) as u8)
        .collect();
    trial(round, profile, 4, LIMITED, &payload, mask);
}
