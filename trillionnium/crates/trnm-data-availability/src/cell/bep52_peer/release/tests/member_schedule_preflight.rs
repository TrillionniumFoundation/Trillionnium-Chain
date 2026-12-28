//! Invalid later members must not mutate cache or spend any owner allowance.
use super::*;
use crate::cell::{CellBep52StorageParallelismV1, CellBep52StorageRequestWindowV1};

#[test]
fn invalid_later_member_is_rejected_before_any_cache_or_network_work() {
    let (directory, source, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(30);
    let plan = plan(&source, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut receiver = CellBep52ReleaseSessionV2::new(
        [219; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 2, 1),
    )
    .unwrap();
    let destination =
        CellStoreV1::open(&directory.path().join("member-preflight.sqlite"), config()).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    listener.set_nonblocking(true).unwrap();
    let valid = [listener.local_addr().unwrap()];
    let duplicate = [valid[0], valid[0]];
    let unspecified = ["0.0.0.0:1".parse().unwrap()];
    let zero_port = ["127.0.0.1:0".parse().unwrap()];
    let policy =
        CellBep52StorageParallelismV1::new(2, CellBep52StorageRequestWindowV1::new(8).unwrap())
            .unwrap();
    let schedule = CellBep52ReleaseMemberScheduleV1::new(2, 2, 4 << 20).unwrap();
    let before = receiver.usage().clone();
    let cache_before = destination.cache_usage().unwrap();
    for invalid in [&duplicate[..], &unspecified[..], &zero_port[..]] {
        let selections = [
            CellBep52ReleaseScheduledMemberV1 {
                index: 0,
                peers: CellBep52ReleaseParallelPeersV1 {
                    endpoints: &valid,
                    local_peer_id: [b'R'; 20],
                    policy,
                },
            },
            CellBep52ReleaseScheduledMemberV1 {
                index: 1,
                peers: CellBep52ReleaseParallelPeersV1 {
                    endpoints: invalid,
                    local_peer_id: [b'R'; 20],
                    policy,
                },
            },
        ];
        assert!(receiver
            .fetch_members_scheduled(&destination, pin, &expected.version, &selections, schedule)
            .is_err());
        assert_eq!(receiver.usage(), &before);
        assert_eq!(destination.cache_usage().unwrap(), cache_before);
        assert!(
            matches!(listener.accept(), Err(error) if error.kind() == std::io::ErrorKind::WouldBlock)
        );
    }
    assert_eq!(receiver.deadline(), deadline);
}
