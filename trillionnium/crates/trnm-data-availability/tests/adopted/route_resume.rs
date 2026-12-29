// The new release has four independent one-chunk CRS1 manifests. The
// downloader stops after the third manifest, before its chunk. No copied
// output, producer path or model bytes are passed to either client process.
use super::*;
use serde_json::Value;

const PHASE: &str = "TRNM_ROUTE_TEST_PARTIAL_CLIENT";
const TEST: &str = "adopted::route_resume::interrupted_shards_resume_before_adoption";
type Requests = [(CellDigestV1, Option<SocketAddr>); 4];

fn client(raw: &str) {
    let (resume, requests): (bool, Requests) = serde_json::from_str(raw).unwrap();
    let disk = std::env::current_dir().unwrap().join("partial.sqlite");
    let db = cache(&disk);
    let usage = db.cache_usage().unwrap();
    let start = [usage.chunk_rows, usage.manifest_rows];
    assert_eq!(start, if resume { [2, 3] } else { [0, 0] });
    let mut cached = 0;
    let mut downloaded = 0;
    let mut responses = 0;
    let mut attempts = 0;
    let mut stopped = false;
    for (i, (id, peer)) in requests.into_iter().enumerate() {
        assert_eq!(db.manifest(id).unwrap().is_some(), resume && i < 3);
        let cut = !resume && i == 2;
        let mut cap = limits();
        if cut {
            // Allow one TCQ1 manifest request. The real fetch cannot begin
            // its data connection. Preserve this incomplete result.
            cap.max_connections = 1;
        }
        assert_eq!(peer.is_none(), resume && i < 2);
        if let Some(addr) = peer {
            assert_eq!(addr.ip(), Ipv4Addr::LOCALHOST);
        }
        let result = fetch_cell(&db, id, peer.as_slice(), cap);
        if cut {
            assert!(matches!(result, Err(CellErrorV1::Unavailable)));
            let m = db.manifest(id).unwrap().unwrap();
            assert!(db.chunk(m.chunks()[0].sha256).unwrap().is_none());
            stopped = true;
            break;
        }
        let (m, f) = result.unwrap();
        let hit = usize::from(resume && i < 2);
        let connections = if resume { [0, 0, 1, 2][i] } else { 2 };
        assert_eq!(m.id(), id);
        assert_eq!(m.chunks().len(), 1);
        assert_eq!(f.cached_chunks, hit);
        assert_eq!(f.downloaded_chunks, 1 - hit);
        assert_eq!(f.downloaded_bytes, if hit == 1 { 0 } else { m.size() });
        assert_eq!(f.connection_attempts, connections);
        assert_eq!(f.rejected_responses, 0);
        assert_eq!(f.supplying_peers, peer.into_iter().collect::<BTreeSet<_>>());
        cached += f.cached_chunks;
        downloaded += f.downloaded_chunks;
        responses += f.received_response_bytes;
        attempts += f.connection_attempts;
    }
    assert_eq!(stopped, !resume);
    let usage = db.cache_usage().unwrap();
    println!(
        "ROUTE_CLIENT {}",
        json!({
            "pid":std::process::id(), "resume":resume, "cut":stopped, "before":start,
            "after":[usage.chunk_rows,usage.manifest_rows], "cached":cached,
            "downloaded":downloaded, "successful_request_connections":attempts,
            "successful_request_responses":responses,
        })
    );
}

// Each phase has fresh listeners. The resumed client receives no address for
// either complete slot. Server counts include the interrupted manifest fetch.
fn phase(root: &Path, depot: &Path, pins: &Pins, resume: bool) -> Value {
    let paths = tempfile::tempdir_in(depot).unwrap();
    let frames = if resume { [0, 0, 1, 2] } else { [2, 2, 1, 0] };
    let mut requests = NEXT.map(|s| (pins.shards[s as usize].manifest().id(), None));
    let stop = AtomicBool::new(false);
    thread::scope(|scope| {
        let _guard = Stop(&stop);
        let mut servers = Vec::new();
        for (i, slot) in NEXT.into_iter().enumerate() {
            let count = frames[i];
            if count == 0 {
                continue;
            }
            let c = &pins.shards[slot as usize];
            let path = prepare(depot, paths.path(), c);
            let listener = listen();
            requests[i].1 = Some(address(&listener));
            let halt = &stop;
            let (ready, wait) = mpsc::sync_channel(1);
            let handle = scope.spawn(move || {
                serve_cells_bounded_with_ready(
                    &listener,
                    &path,
                    halt,
                    CellServeLimitsV1 {
                        request_timeout: limits().request_timeout,
                        overall_timeout: Duration::from_secs(30),
                        max_workers: 1,
                        max_connections: count,
                        max_response_bytes: 4 * CAP,
                    },
                    &|| {
                        ready.send(()).unwrap();
                        Ok(())
                    },
                )
                .unwrap()
            });
            wait.recv_timeout(Duration::from_secs(10)).unwrap();
            servers.push((i, c.manifest(), handle));
        }
        let child = Command::new(std::env::current_exe().unwrap())
            .args([
                TEST,
                "--exact",
                "--ignored",
                "--nocapture",
                "--test-threads=1",
            ])
            .env(PHASE, serde_json::to_string(&(resume, requests)).unwrap())
            .current_dir(root)
            .stdout(std::process::Stdio::piped())
            .stderr(std::process::Stdio::piped())
            .spawn()
            .unwrap();
        let pid = child.id();
        let outcome = child.wait_with_output().unwrap();
        let text = String::from_utf8(outcome.stdout).unwrap();
        assert!(
            outcome.status.success(),
            "{text}\n{}",
            String::from_utf8_lossy(&outcome.stderr)
        );
        assert_eq!(
            text.matches("test result: ok. 1 passed; 0 failed").count(),
            1
        );
        let mut lines = text
            .lines()
            .filter_map(|line| line.split_once("ROUTE_CLIENT "));
        let mut row: Value = serde_json::from_str(lines.next().unwrap().1).unwrap();
        assert!(lines.next().is_none());
        assert_eq!(row["pid"], pid);
        assert_eq!(row["resume"], resume);
        assert_eq!(row["cut"], !resume);
        assert_eq!(row["cached"], if resume { 2 } else { 0 });
        assert_eq!(row["downloaded"], 2);
        let mut responses = 0;
        let mut partial = 0;
        for (i, m, handle) in servers {
            let server = handle.join().unwrap();
            let headers = frames[i] * 9;
            let manifest = if resume && i == 2 {
                0
            } else {
                m.encode().len() as u64
            };
            let data = if !resume && i == 2 { 0 } else { m.size() };
            assert_eq!(server.completed_requests, frames[i]);
            assert_eq!(server.accepted_connections, frames[i]);
            assert_eq!(server.overloaded_connections, 0);
            assert_eq!(server.sent_response_bytes, headers + manifest + data);
            if data == 0 {
                partial = server.sent_response_bytes;
            }
            responses += server.sent_response_bytes;
        }
        assert_eq!(
            row["successful_request_connections"],
            if resume { 3 } else { 4 }
        );
        assert_eq!(row["successful_request_responses"], responses - partial);
        row["server_frames"] = json!(frames);
        row["server_response_bytes"] = json!(responses);
        row["cut_response_bytes"] = json!(partial);
        // After the PID has exited, verify exactly which pinned identities
        // exist in this same database, including manifest-only progress.
        let db = CellStoreV1::open_read_only(&root.join("partial.sqlite")).unwrap();
        let usage = db.cache_usage().unwrap();
        assert_eq!(row["after"], json!([usage.chunk_rows, usage.manifest_rows]));
        assert_eq!(
            (usage.chunk_rows, usage.manifest_rows),
            if resume { (4, 4) } else { (2, 3) }
        );
        for (i, slot) in NEXT.into_iter().enumerate() {
            let m = pins.shards[slot as usize].manifest();
            assert_eq!(
                db.manifest(m.id()).unwrap().as_ref(),
                (resume || i < 3).then_some(m)
            );
            assert_eq!(
                db.chunk(m.chunks()[0].sha256).unwrap().is_some(),
                resume || i < 2
            );
            if resume || i < 2 {
                db.verify_complete(m).unwrap();
            }
        }
        assert!(db.chunk(pins.model.payload_sha256()).unwrap().is_none());
        row
    })
}

#[test]
#[ignore = "two loopback clients, a bounded partial fetch and an adopted local route switch"]
fn interrupted_shards_resume_before_adoption() {
    assert_eq!(digest(FIXTURE), BLOB);
    if let Ok(raw) = std::env::var(PHASE) {
        client(&raw);
        return;
    }
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path().canonicalize().unwrap();
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700)).unwrap();
    let disk = root.join("releases.sqlite");
    let db = root.join("adoption.sqlite");
    let store = cache(&disk);
    let first = make_release(&root, &store, None);
    let next = {
        // Obtain the original typed owner descriptor on a separate origin.
        // Only metadata enters the consumer. Rules and ENV already belong to A.
        let tmp = tempfile::tempdir().unwrap();
        let origin = cache(&tmp.path().join("origin.sqlite"));
        make_release(tmp.path(), &origin, Some(&first))
    };
    for m in next.version().manifests() {
        store.put_manifest(m.id(), &m.encode()).unwrap();
    }
    let a = TypedRoute::descriptor(&first, 0);
    let b = TypedRoute::descriptor(&next, 1);
    assert_eq!(hex::encode(first.commitment()), TYPED[0]);
    assert_eq!(hex::encode(next.commitment()), TYPED[1]);
    let depot = tempfile::tempdir().unwrap();
    let pins = originate(depot.path(), 1, NEXT);
    let weight = next
        .version()
        .manifests()
        .iter()
        .find(|m| m.id() == next.version().model().closure().files()[0].manifest)
        .unwrap();
    // Transport and adopted model contexts are distinct. Only exact content
    // and chunk layout can be shared, never a transport locator as authority.
    assert_ne!(weight.id(), pins.model.id());
    assert_eq!(weight.payload_sha256(), pins.model.payload_sha256());
    assert_eq!(weight.chunks(), pins.model.chunks());
    assert!(store.chunk(weight.chunks()[0].sha256).unwrap().is_none());
    let mut pool = CellResidencyV1::new(LIMITS).unwrap();
    let calls = std::cell::Cell::new(0);
    let authority = policy(&first);
    let mut journal = CellAdoptionOwnerV1::create(&db, &authority).unwrap();
    journal
        .observe_candidate(first.version(), None, CellCandidateEvidenceV1::default())
        .unwrap();
    a.warm(&store, &mut pool, 1).unwrap();
    let genesis = journal.snapshot().unwrap();
    let initial = journal
        .decide(
            [1; 32],
            &genesis,
            CellAdoptionActionV1::Adopt,
            first.version().commitment(),
            [51; 64],
        )
        .unwrap();
    let old = a.select(&mut pool, None, [2; 32]);
    let before = a
        .infer(
            &pool,
            old,
            [3; 32],
            choice(&mut journal, initial.after()),
            &calls,
        )
        .unwrap();
    let cut = phase(&root, depot.path(), &pins, false);
    assert_eq!(pool.release_selection(), Some(old));
    assert_eq!(journal.snapshot().unwrap(), *initial.after());
    assert!(store.chunk(weight.chunks()[0].sha256).unwrap().is_none());
    assert_eq!(
        before,
        a.infer(
            &pool,
            old,
            [4; 32],
            choice(&mut journal, initial.after()),
            &calls
        )
        .unwrap()
    );
    let resumed = phase(&root, depot.path(), &pins, true);
    assert_ne!(cut["pid"], resumed["pid"]);
    assert_eq!(cut["after"], resumed["before"]);
    depot.close().unwrap();

    // No providers remain. Reconstruct from the four cold, cached chunks only.
    let shards = CellStoreV1::open_read_only(&root.join("partial.sqlite")).unwrap();
    let wires = NEXT.map(|slot| {
        shards
            .chunk(pins.shards[slot as usize].manifest().chunks()[0].sha256)
            .unwrap()
            .unwrap()
    });
    drop(shards);
    let repaired = recover_from_inputs(&root, &pins, 1, NEXT, &wires, None);
    let got = verify_request(&repaired, 1);
    let recovered = CellStoreV1::open_read_only(&root.join("repaired.sqlite")).unwrap();
    let bytes = recovered.chunk(weight.chunks()[0].sha256).unwrap().unwrap();
    store.put_chunk(&weight.chunks()[0], &bytes).unwrap();
    store.verify_complete(weight).unwrap();
    drop(store);
    let read = CellStoreV1::open_read_only(&disk).unwrap();
    journal
        .observe_candidate(
            next.version(),
            Some(first.version().commitment()),
            CellCandidateEvidenceV1::default(),
        )
        .unwrap();
    b.warm(&read, &mut pool, 5).unwrap();
    assert_eq!(pool.release_selection(), Some(old));
    assert_eq!(
        before,
        a.infer(
            &pool,
            old,
            [6; 32],
            choice(&mut journal, initial.after()),
            &calls
        )
        .unwrap()
    );
    let decision = journal
        .decide(
            [2; 32],
            initial.after(),
            CellAdoptionActionV1::Adopt,
            next.version().commitment(),
            [52; 64],
        )
        .unwrap();
    let current = b.select(
        &mut pool,
        Some(CellLocalSelectionStateV1::Release(old)),
        [7; 32],
    );
    assert_eq!(
        got,
        b.infer(
            &pool,
            current,
            [8; 32],
            choice(&mut journal, decision.after()),
            &calls
        )
        .unwrap()
    );
    drop(pool);
    drop(read);
    drop(journal);
    let read = CellStoreV1::open_read_only(&disk).unwrap();
    let mut journal = CellAdoptionOwnerV1::open(&db, &authority, decision.after()).unwrap();
    let mut pool = CellResidencyV1::new(LIMITS).unwrap();
    b.warm(&read, &mut pool, 9).unwrap();
    let reopened = b.select(&mut pool, None, [10; 32]);
    assert_eq!(
        got,
        b.infer(
            &pool,
            reopened,
            [11; 32],
            choice(&mut journal, decision.after()),
            &calls
        )
        .unwrap()
    );
    assert_eq!(calls.get(), 5);
    println!(
        "ROUTE_RESUMED {}",
        json!({"fixture":BLOB,"slots":NEXT,"phases":[cut,resumed],
        "source_sha256":hex::encode(weight.payload_sha256()),"score_sha256":[before.score_sha256,got.score_sha256],
        "cts1":TYPED,"revision":decision.after().revision(),"current_requests":[3,2],
        "rows_per_version":HISTORY+ARCHIVE,"raw_payload_source":"verified_cache_repair",
        "wan":false,"independent_operators":false,"production_activation":false})
    );
}
