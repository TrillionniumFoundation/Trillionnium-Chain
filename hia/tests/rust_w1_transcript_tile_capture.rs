// Installed only as an example of the pinned disposable original workspace.
use std::io::{Read, Write};
use trnm_crypto_primitives::pon_work::{
    verify_reference_with_progress, verify_with_progress, w1_tile_fixture_begin,
    w1_tile_fixture_take, VerificationError,
};
use trnm_pon_node::Packet;

fn main() {
    let mut input = std::io::stdin().lock();
    let mut out = std::io::stdout().lock();
    for _ in 0..7 {
        let mut length = [0; 4];
        input.read_exact(&mut length).unwrap();
        let length = u32::from_le_bytes(length) as usize;
        assert!((49_188..=1_048_576).contains(&length));
        let mut raw = vec![0; length];
        input.read_exact(&mut raw).unwrap();
        let packet = Packet::decode(&raw).expect("original archive packet codec");
        assert_eq!(packet.encode().unwrap(), raw);
        let h = &packet.header;
        let mut fast_events = Vec::new();
        w1_tile_fixture_begin();
        let fast = verify_with_progress(
            h.challenge(),
            h.work_task,
            h.target,
            &packet.proof,
            &mut |event| {
                fast_events.push(event);
                Ok::<_, ()>(())
            },
        )
        .expect("original complete FullLimb verification");
        let records = w1_tile_fixture_take();
        assert_eq!(records.len(), 512);
        let mut ref_events = Vec::new();
        let reference = verify_reference_with_progress(
            h.challenge(),
            h.work_task,
            h.target,
            &packet.proof,
            &mut |event| {
                ref_events.push(event);
                Ok::<_, ()>(())
            },
        )
        .expect("original complete scalar verification");
        assert_eq!(fast_events, ref_events);
        assert_eq!(fast.product(), reference.product());
        assert_eq!(fast.ticket(), reference.ticket());
        let tiles: Vec<_> = fast_events
            .iter()
            .enumerate()
            .filter_map(|(i, e)| {
                if matches!(
                    e,
                    trnm_crypto_primitives::pon_work::VerificationProgress::TranscriptTile { .. }
                ) {
                    Some(i)
                } else {
                    None
                }
            })
            .collect();
        assert_eq!(tiles.len(), 512);
        for at in [tiles[0], tiles[255], tiles[511]] {
            let mut seen = Vec::new();
            w1_tile_fixture_begin();
            let error = verify_with_progress(
                h.challenge(),
                h.work_task,
                h.target,
                &packet.proof,
                &mut |event| {
                    seen.push(event);
                    if seen.len() == at + 1 {
                        Err(at)
                    } else {
                        Ok(())
                    }
                },
            )
            .expect_err("original cancellation must remain effective");
            assert_eq!(error, VerificationError::Cancelled(at));
            assert_eq!(seen, fast_events[..=at]);
            assert_eq!(
                w1_tile_fixture_take().len(),
                tiles.iter().filter(|&&i| i < at).count()
            );
        }
        for record in records {
            out.write_all(&record).unwrap();
        }
    }
    assert_eq!(input.read(&mut [0]).unwrap(), 0);
}
