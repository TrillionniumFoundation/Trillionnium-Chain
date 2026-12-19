use std::io::Read;
use trnm_crypto_primitives::pon_work::{
    verify_reference_with_progress, verify_with_progress, VerificationError, VerificationProgress,
    VerifiedWork,
};
use trnm_pon_node::Packet;

#[cfg(trnm_fixture_selected)]
use trnm_crypto_primitives::pon_work::{verify_w1_selfhost_with_progress, W1SelfhostVerificationError};

#[cfg(trnm_fixture_count)]
mod observer {
    use std::cell::Cell;
    thread_local! {
        static COUNT: Cell<usize> = const { Cell::new(0) };
        static REFUSE: Cell<bool> = const { Cell::new(false) };
    }
    unsafe extern "C" {
        fn __real_trnm_w1_tile_selfhost_v1(
            i: *const u8, ni: u64, o: *mut u8, no: u64, s: *mut u8, ns: u64,
        ) -> u64;
    }
    #[unsafe(no_mangle)]
    unsafe extern "C" fn __wrap_trnm_w1_tile_selfhost_v1(
        i: *const u8, ni: u64, o: *mut u8, no: u64, s: *mut u8, ns: u64,
    ) -> u64 {
        assert_eq!((ni, no, ns), (768, 256, 19));
        COUNT.with(|x| x.set(x.get() + 1));
        if REFUSE.with(Cell::get) {
            return 103;
        }
        // Forward the original bridge's fixed disjoint borrows unchanged.
        unsafe { __real_trnm_w1_tile_selfhost_v1(i, ni, o, no, s, ns) }
    }
    pub fn arm(refuse: bool) {
        COUNT.with(|x| x.set(0));
        REFUSE.with(|x| x.set(refuse));
    }
    pub fn expect(count: usize) {
        assert_eq!(COUNT.with(Cell::get), count);
    }
}

#[derive(Debug, PartialEq, Eq)]
enum Error {
    Cancelled(usize),
    #[cfg(trnm_fixture_selected)]
    Operational,
}
fn invoke(
    packet: &Packet, mode: &str,
    progress: &mut impl FnMut(VerificationProgress) -> Result<(), usize>,
) -> Result<VerifiedWork, Error> {
    let h = &packet.header;
    #[cfg(trnm_fixture_selected)]
    if mode == "selfhost" {
        return verify_w1_selfhost_with_progress(
            h.challenge(), h.work_task, h.target, &packet.proof, progress,
        ).map_err(|err| match err {
            W1SelfhostVerificationError::Relation(e) => panic!("archive relation: {e:?}"),
            W1SelfhostVerificationError::Cancelled(at) => Error::Cancelled(at),
            W1SelfhostVerificationError::Operational(e) => {
                assert_eq!(format!("{e:?}"), "NativeStatus(103)");
                Error::Operational
            }
        });
    }
    assert_eq!(mode, "rust");
    verify_with_progress(h.challenge(), h.work_task, h.target, &packet.proof, progress)
        .map_err(|error| match error {
            VerificationError::Relation(e) => panic!("archive relation: {e:?}"),
            VerificationError::Cancelled(at) => Error::Cancelled(at),
        })
}
fn arm(_refuse: bool) {
    #[cfg(trnm_fixture_count)]
    observer::arm(_refuse);
}
fn count(_mode: &str, _expected: usize) {
    #[cfg(trnm_fixture_count)]
    observer::expect(if _mode == "selfhost" { _expected } else { 0 });
}

fn main() {
    let mode = std::env::args().nth(1).expect("fixture mode");
    let mut input = std::io::stdin().lock();
    for packet_index in 0..7 {
        let mut length = [0; 4];
        input.read_exact(&mut length).unwrap();
        let length = u32::from_le_bytes(length) as usize;
        assert!((49_188..=1_048_576).contains(&length));
        let mut raw = vec![0; length];
        input.read_exact(&mut raw).unwrap();
        let packet = Packet::decode(&raw).unwrap();
        assert_eq!(packet.encode().unwrap(), raw);
        let h = &packet.header;
        let mut actual = Vec::new();
        arm(false);
        let work = invoke(&packet, &mode, &mut |e| { actual.push(e); Ok(()) }).unwrap();
        count(&mode, 512);
        let mut expected = Vec::new();
        let oracle = verify_reference_with_progress(
            h.challenge(), h.work_task, h.target, &packet.proof,
            &mut |event| { expected.push(event); Ok::<_, usize>(()) },
        ).unwrap();
        assert_eq!(work.product(), oracle.product());
        assert_eq!(work.ticket(), oracle.ticket());
        assert_eq!(actual, expected);
        let tiles: Vec<_> = actual.iter().enumerate().filter_map(|(at, ev)| {
            matches!(ev, VerificationProgress::TranscriptTile { .. }).then_some(at)
        }).collect();
        assert_eq!(tiles.len(), 512);
        let before_product = actual.iter().position(|ev| *ev == VerificationProgress::BeforeProduct).unwrap();
        let mut cancel_counts = Vec::new();
        for at in [tiles[0], tiles[255], tiles[511], 0, before_product, actual.len()-1] {
            let mut seen = Vec::new();
            arm(false);
            let error = invoke(&packet, &mode, &mut |event| {
                seen.push(event);
                if seen.len() == at+1 { Err(at) } else { Ok(()) }
            }).unwrap_err();
            assert_eq!(error, Error::Cancelled(at));
            assert_eq!(seen, actual[..=at]);
            let expected_calls = tiles.iter().filter(|&&i| i<at).count();
            count(&mode, expected_calls);
            cancel_counts.push((at, expected_calls));
        }
        #[cfg(trnm_fixture_count)]
        if mode == "selfhost" {
            arm(true);
            let mut seen = Vec::new();
            let outcome = invoke(&packet, &mode, &mut |event| { seen.push(event); Ok(()) });
            assert_eq!(outcome.unwrap_err(), Error::Operational);
            count(&mode, 1);
            assert_eq!(seen, actual[..=tiles[0]]);
            arm(true);
            let mut seen = Vec::new();
            let canceled = invoke(&packet, &mode, &mut |event| {
                seen.push(event);
                if seen.len() == tiles[0]+1 { Err(tiles[0]) } else { Ok(()) }
            });
            assert_eq!(canceled.unwrap_err(), Error::Cancelled(tiles[0]));
            count(&mode, 0);
        }
        eprintln!("PACKET {} EVENTS {:?} CANCEL_PREFIX {:?} TICKET {:?} PRODUCT {:?}",
            packet_index, actual, cancel_counts, work.ticket(), work.product());
    }
    assert_eq!(input.read(&mut [0]).unwrap(), 0);
}
