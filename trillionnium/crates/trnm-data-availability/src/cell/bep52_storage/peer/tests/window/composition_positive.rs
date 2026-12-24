//! Complete valid V2 data across ordinary choke/unchoke episodes.
use super::*;

#[test]
fn composed_setup_and_legal_choke_cycles_preserve_original_chunks_and_owner() {
    let f = fixture(3 * 32_768 + 251, 32_768);
    assert_eq!(f.binding.manifest().chunks().len(), 4);
    assert_eq!(
        f.binding
            .manifest()
            .chunks()
            .iter()
            .map(|chunk| chunk.sha256)
            .collect::<BTreeSet<_>>()
            .len(),
        4
    );
    for maximum in [1_usize, 16, 64] {
        let reservation = limits();
        let (address, worker) =
            scripted_peer(&f, reservation, move |stream, server, binding, payload| {
                for (index, chunk) in binding.manifest().chunks().iter().enumerate() {
                    let mut requested = 0_u32;
                    while requested < chunk.size {
                        let mut batch = Vec::new();
                        for _ in 0..maximum {
                            if requested == chunk.size {
                                break;
                            }
                            let body = request(stream, server)?;
                            let (piece_index, begin, length) = parse_block_request(&body)?;
                            require(
                                piece_index == index as u32 && begin == requested,
                                "composition fixture requested coordinate",
                            )?;
                            requested += length;
                            batch.push(body);
                        }
                        // These requests were admitted while unchoked. Fulfil
                        // them correctly during the ordinary subsequent choke.
                        send(stream, server, &[0])?;
                        for body in batch.into_iter().rev() {
                            send(stream, server, &piece(&body, binding, payload))?;
                        }
                        let final_batch = index + 1 == binding.manifest().chunks().len()
                            && requested == chunk.size;
                        if !final_batch {
                            send(stream, server, &[1])?;
                        }
                    }
                }
                let deadline = server.deadline();
                while let Some(body) = server.read_frame(stream, deadline, true)? {
                    require(body == [3], "composition fixture final control")?;
                }
                Ok(())
            });
        let destination = CellStoreV1::open(
            &f.directory.path().join(format!("compose-{maximum}.sqlite")),
            config(),
        )
        .unwrap();
        let mut session = CellBep52PeerSessionV1::new([214; 32], reservation).unwrap();
        let policy = CellBep52StorageParallelismV1::new(1, window(maximum)).unwrap();
        let report = fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &[address],
            *b"-CV2001-read-peer001",
            policy,
            &mut session,
        );
        worker.join().unwrap().unwrap();
        let report = report.unwrap();
        assert_eq!(report.fetch.downloaded_bytes, f.bytes.len() as u64);
        assert_eq!(report.fetch.downloaded_chunks, 4);
        assert_eq!(report.fetch.supplying_peers.len(), 1);
        assert_eq!(destination.cache_usage().unwrap().chunk_rows, 4);
        destination.verify_complete(f.binding.manifest()).unwrap();
        assert_eq!(session.deadline(), reservation.deadline);
        assert_eq!(session.operation_id(), [214; 32]);
        assert_eq!(session.usage().connection_attempts, 1);
        assert_eq!(session.usage().refused_connections, 0);
        let before = session.usage().clone();
        let cached = fetch_cell_bep52_storage_parallel_v1(
            &destination,
            &f.binding,
            &[],
            *b"-CV2001-read-peer001",
            policy,
            &mut session,
        )
        .unwrap();
        assert_eq!(cached.fetch.cached_chunks, 4);
        assert_eq!(session.usage().received_bytes, before.received_bytes);
        assert_eq!(session.usage().sent_bytes, before.sent_bytes);
        assert_eq!(
            session.usage().connection_attempts,
            before.connection_attempts
        );
        assert_eq!(
            session.usage().completed_fetches,
            before.completed_fetches + 1
        );
    }
}
