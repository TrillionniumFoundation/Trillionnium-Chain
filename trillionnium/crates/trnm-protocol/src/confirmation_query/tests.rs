use super::*;

fn pair(number: usize) -> (Hash, Hash) {
    let mut transaction = [0; 32];
    let mut block = [0; 32];
    transaction[24..].copy_from_slice(&(number as u64).to_le_bytes());
    block[24..].copy_from_slice(&((number / 4) as u64).to_le_bytes());
    (transaction, block)
}

fn checked(queries: &[(Hash, Hash)]) {
    assert_eq!(validate(queries), original(queries));
}

#[test]
fn every_batch_extent_and_limit_before_duplicate_match_original() {
    #[cfg(confirmation_query_hia)]
    let before = selected::calls();
    for count in 0..=257 {
        let mut queries: Vec<_> = (0..count).map(pair).collect();
        checked(&queries);
        if count > 1 {
            queries[count - 1] = queries[0];
            checked(&queries);
        }
    }
    checked(&vec![pair(0); 4096]);
    #[cfg(confirmation_query_hia)]
    assert_eq!(selected::calls() - before, 515);
}

#[test]
fn every_bit_of_both_identities_participates_in_exact_pair_equality() {
    let zero = ([0; 32], [0; 32]);
    checked(&[zero, zero]);
    for byte in 0..64 {
        for bit in 0..8 {
            let mut changed = zero;
            if byte < 32 {
                changed.0[byte] = 1 << bit;
            } else {
                changed.1[byte - 32] = 1 << bit;
            }
            assert_eq!(validate(&[zero, changed]), Ok(()));
            checked(&[zero, changed, zero]);
        }
    }
}

#[test]
fn nonadjacent_duplicates_same_transaction_and_same_body_keep_original_meaning() {
    for count in [2, 3, 7, 16, 31, 32, 127, 128, 255, 256] {
        let original_queries: Vec<_> = (0..count).map(pair).collect();
        for index in [0, count / 2, count - 1] {
            let mut queries = original_queries.clone();
            let other = (index + count - 1) % count;
            queries[index] = queries[other];
            assert_eq!(validate(&queries), Err("DUPLICATE_QUERY"));
            checked(&queries);
        }
    }
    assert_eq!(validate(&[([1; 32], [2; 32]), ([1; 32], [3; 32])]), Ok(()));
    assert_eq!(validate(&[([1; 32], [2; 32]), ([3; 32], [2; 32])]), Ok(()));
}
