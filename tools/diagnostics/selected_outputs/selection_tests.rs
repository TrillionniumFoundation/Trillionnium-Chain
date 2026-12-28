//! Standalone checks for the process-local selector.
mod selection;
use selection::{Error, Selection};
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

const LIMIT: Duration = Duration::from_secs(10);

#[test]
fn waiting_then_generation_one() {
    let slot = Selection::new(1);
    assert!(matches!(slot.score(|_| ()), Err(Error::Waiting)));
    slot.install(1, 5).unwrap();
    let first = slot.score(|v| *v).unwrap();
    assert_eq!((first.generation, first.value), (1, 5));
}

#[test]
fn a_gap_waits_for_its_predecessor() {
    let slot = Selection::new(1);
    slot.install(1, 11).unwrap();
    assert_eq!(slot.install(3, 33), Err(Error::Sequence));
    assert_eq!(slot.score(|v| *v).unwrap().value, 11);
    slot.install(2, 22).unwrap();
    slot.install(3, 33).unwrap();
    assert_eq!(slot.score(|v| *v).unwrap().value, 33);
}

#[test]
fn old_snapshot_survives_multiple_successors() {
    let slot = Selection::new(2);
    slot.install(1, vec![1; 128]).unwrap();
    let old = slot
        .score(|before| {
            for g in 2..=4 {
                slot.install(g, vec![g; 128]).unwrap();
                let current = slot.score(|v| v.clone()).unwrap();
                assert_eq!(current.generation, g);
                assert_eq!(current.value, vec![g; 128]);
            }
            before.clone()
        })
        .unwrap();
    assert_eq!(old.generation, 1);
    assert_eq!(old.value, vec![1; 128]);
}

#[test]
fn overlapping_work_obeys_local_capacity() {
    let slot = Selection::new(2);
    slot.install(1, 0).unwrap();
    slot.score(|_| {
        slot.score(|_| {
            assert!(matches!(slot.score(|_| ()), Err(Error::Capacity)));
        })
        .unwrap();
        slot.score(|_| ()).unwrap();
    })
    .unwrap();
    assert!(!slot.drain(Duration::ZERO));
}

#[test]
fn close_with_two_readers_drains_both() {
    let slot = &Selection::new(2);
    slot.install(1, 9).unwrap();
    thread::scope(|scope| {
        let (tx, rx) = mpsc::sync_channel(2);
        let mut work = vec![];
        for _ in 0..2 {
            let (give, take) = mpsc::sync_channel(1);
            let started = tx.clone();
            let task = scope.spawn(move || {
                slot.score(|_| {
                    started.send(()).unwrap();
                    take.recv_timeout(LIMIT).unwrap()
                })
            });
            work.push((give, task));
        }
        rx.recv_timeout(LIMIT).unwrap();
        rx.recv_timeout(LIMIT).unwrap();
        slot.close();
        for (give, task) in work {
            assert!(!slot.drain(Duration::ZERO));
            give.send(()).unwrap();
            assert!(matches!(task.join().unwrap(), Err(Error::Closed)));
        }
        assert!(slot.drain(LIMIT));
    });
}

#[test]
fn close_is_terminal_and_repeatable() {
    let slot = Selection::new(1);
    slot.close();
    slot.close();
    assert_eq!(slot.install(1, 1), Err(Error::Closed));
    assert!(matches!(slot.score(|_| 9), Err(Error::Closed)));
    assert!(slot.drain(Duration::ZERO));
}
