use trnm_worker_task_state_boundary::payload_digest;

const ROWS: [(usize, &str); 4] = [
    (
        8_388_574,
        "fb48b8a52b68452544c0fa8a72617932cf898285f5501ab01b6047b423fac148",
    ),
    (
        8_388_575,
        "74de642741d2da60b9f9d93768093fa59f09d9abd24a78ea9e2524bb1510938a",
    ),
    (
        8_388_576,
        "ca72bb57b9e1ba1974487a34389d826bc99c4a5b2b63f57f0351c2c81ecb8bf3",
    ),
    (
        8_388_608,
        "0c77bc0a0795a93612d45256897456d0fcb24f151c44c150d07ecd03f4ef5168",
    ),
];

#[test]
fn frozen_payload_extent_only() {
    let mode = std::env::var("TRNM_TEST_PAYLOAD_EXTENT_MODE").unwrap();
    assert!(matches!(mode.as_str(), "default" | "selected"));
    for (n, expected) in ROWS {
        let input = vec![b'x'; n];
        let result = payload_digest(&input);
        if mode == "default" {
            assert!(result.is_none(), "default build must not select HIA");
        } else {
            let hash = result.expect("explicit build must select HIA").unwrap();
            assert_eq!(&hash, expected.as_bytes());
            assert!(input.iter().all(|&b| b == b'x'));
        }
        println!("payload_extent mode={mode} bytes={n} expected={expected}");
    }
}
