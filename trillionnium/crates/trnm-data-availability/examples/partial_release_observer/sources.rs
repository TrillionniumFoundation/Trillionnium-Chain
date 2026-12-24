use super::*;

pub(super) struct Partition {
    paths: Vec<PathBuf>,
    pieces: Vec<Vec<Vec<u32>>>,
    pub(super) report: Value,
}

pub(super) fn partition(f: &fixture::Fixture) -> Result<Partition, Box<dyn Error>> {
    let complete = CellStoreV1::open_read_only(&f.source_path)?;
    let mut paths = Vec::new();
    let mut selections = Vec::new();
    let mut reports = Vec::new();
    for peer in 0..2 {
        let path = f
            ._directory
            .path()
            .join(format!("partial-source-{peer}.sqlite"));
        let store = CellStoreV1::open(&path, config())?;
        let mut members = Vec::new();
        let mut pieces = Vec::new();
        let mut payload_bytes = 0_u64;
        let mut actual_chunks = 0_u64;
        for (member, binding) in f.plan.bindings().iter().enumerate() {
            let manifest = binding.manifest();
            store.put_manifest(manifest.id(), &manifest.encode())?;
            let held: Vec<u32> = (0..manifest.chunks().len())
                .filter(|index| {
                    if member == f.member_index {
                        index % 2 == peer
                    } else {
                        peer == 0
                    }
                })
                .map(|index| index as u32)
                .collect();
            for &index in &held {
                let chunk = &manifest.chunks()[index as usize];
                let bytes = complete
                    .chunk(chunk.sha256)?
                    .ok_or("producer chunk unavailable")?;
                binding.verify_storage_chunk(index, &bytes)?;
                store.put_chunk(chunk, &bytes)?;
                payload_bytes += bytes.len() as u64;
                actual_chunks += 1;
            }
            // Read every declared chunk identity back from this particular
            // source: absence of its complement is an observed CAS property.
            for (index, chunk) in manifest.chunks().iter().enumerate() {
                check(
                    store.chunk(chunk.sha256)?.is_some() == held.contains(&(index as u32)),
                    "source CAS does not equal complementary assignment",
                )?;
            }
            members.push(json!({
                "member": member, "manifest": hex::encode(manifest.id()),
                "piece_indices": held,
                "piece_payload_bytes": held.iter().map(|index| u64::from(manifest.chunks()[*index as usize].size)).sum::<u64>(),
                "missing_piece_indices": (0..manifest.chunks().len()).filter(|index| !held.contains(&(*index as u32))).collect::<Vec<_>>(),
            }));
            pieces.push(held);
        }
        check(
            !pieces[f.member_index].is_empty()
                && pieces[f.member_index].len() < f.binding.manifest().chunks().len(),
            "each tensor source must be strictly partial",
        )?;
        let usage = store.cache_usage()?;
        check(
            usage.chunk_rows == actual_chunks,
            "source exact chunk row count",
        )?;
        reports.push(json!({
            "peer": peer, "actual_payload_bytes": payload_bytes,
            "actual_chunk_rows": usage.chunk_rows, "manifest_rows": usage.manifest_rows,
            "logical_cache_bytes": usage.logical_bytes, "members": members,
        }));
        paths.push(path);
        selections.push(pieces);
    }
    drop(complete);
    for name in [
        "base.safetensors",
        "runtime.bin",
        "rules.json",
        "tokenizer.json",
        "source.sqlite",
        "source.sqlite-wal",
        "source.sqlite-shm",
    ] {
        let path = f._directory.path().join(name);
        match fs::remove_file(&path) {
            Ok(()) => (),
            Err(error) if error.kind() == io::ErrorKind::NotFound => (),
            Err(error) => return Err(error.into()),
        }
        check(!path.exists(), "complete producer artifact still present")?;
    }
    let sum: u64 = reports
        .iter()
        .filter_map(|v| v["actual_payload_bytes"].as_u64())
        .sum();
    check(
        sum == f.plan.payload_bytes(),
        "complementary source byte coverage",
    )?;
    Ok(Partition {
        paths,
        pieces: selections,
        report: json!({
            "full_source_cas_present_during_transfer": false,
            "raw_payload_files_present_during_transfer": false,
            "complete_payload_bytes_across_sources": sum,
            "source_replicas": reports,
        }),
    })
}

struct SourceWorker {
    stop: Arc<AtomicBool>,
    cancellation: Option<Arc<AtomicBool>>,
    worker: Option<thread::JoinHandle<Value>>,
}

pub(super) struct ActiveSources {
    pub(super) endpoints: Vec<Vec<SocketAddr>>,
    workers: Vec<SourceWorker>,
}

impl Drop for ActiveSources {
    fn drop(&mut self) {
        for worker in &self.workers {
            worker.stop.store(true, Ordering::Release);
            if let Some(cancel) = &worker.cancellation {
                cancel.store(true, Ordering::Release);
            }
        }
        for worker in &mut self.workers {
            if let Some(handle) = worker.worker.take() {
                let _ = handle.join();
            }
        }
    }
}

impl ActiveSources {
    pub(super) fn finish(mut self, cancel: bool) -> Vec<Value> {
        if cancel {
            for worker in &self.workers {
                worker.stop.store(true, Ordering::Release);
                if let Some(handle) = &worker.cancellation {
                    handle.store(true, Ordering::Release);
                }
            }
        }
        self.workers
            .iter_mut()
            .map(|worker| {
                worker.worker.take().unwrap().join().unwrap_or_else(
                    |_| json!({"status":"fail", "error":"partial source thread panicked"}),
                )
            })
            .collect()
    }
}

fn accept(
    listener: &TcpListener,
    deadline: Instant,
    stopped: &AtomicBool,
) -> CellResultV1<TcpStream> {
    loop {
        bound(deadline)?;
        check(
            !stopped.load(Ordering::Acquire),
            "partial observer accept stopped",
        )?;
        match listener.accept() {
            Ok((stream, _)) => return Ok(stream),
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                thread::sleep(Duration::from_millis(1))
            }
            Err(error) => return Err(error.into()),
        }
    }
}

pub(super) fn start(
    f: &fixture::Fixture,
    partition: &Partition,
    deadline: Instant,
) -> Result<ActiveSources, Box<dyn Error>> {
    let mut active = ActiveSources {
        endpoints: vec![Vec::new(); f.plan.bindings().len()],
        workers: Vec::new(),
    };
    for peer in 0..2 {
        let mut listeners = Vec::new();
        for (index, pieces) in partition.pieces[peer].iter().enumerate() {
            if pieces.is_empty() {
                continue;
            }
            let listener = TcpListener::bind("127.0.0.1:0")?;
            listener.set_nonblocking(true)?;
            active.endpoints[index].push(listener.local_addr()?);
            listeners.push((index, pieces.clone(), listener));
        }
        let path = partition.paths[peer].clone();
        let plan = f.plan.clone();
        let model = f.model.clone();
        let environment = f.environment.clone();
        let stop = Arc::new(AtomicBool::new(false));
        let stopped = Arc::clone(&stop);
        let (ready, receive) = mpsc::sync_channel(1);
        let worker = thread::spawn(move || {
            let start_owner = || -> CellResultV1<_> {
                let expected = CellVersionLoaderContextV1 {
                    commitment: plan.version().commitment(),
                    model: &model,
                    environment: &environment,
                };
                let release = CellBep52ReleaseSessionV2::new(
                    [171 + peer as u8; 32],
                    &plan,
                    plan.commitment(),
                    &expected,
                    owner_limits(&plan, deadline),
                )?;
                CellBep52ReleaseSourceSessionV1::new(
                    release,
                    CellBep52SourceWorkLimitsV1 {
                        max_chunk_loads: 4 * plan.chunks(),
                        max_reserved_read_bytes: 8 * plan.chunks() * u64::from(MAX_CHUNK_BYTES),
                        max_reserved_chunk_hash_bytes: 32
                            * plan.chunks()
                            * u64::from(MAX_CHUNK_BYTES),
                        max_cpu_time: Duration::from_secs(30),
                    },
                )
            };
            let source = match start_owner() {
                Ok(owner) => owner,
                Err(error) => {
                    let _ = ready.send(Err(error.to_string()));
                    return json!({"peer":peer,"status":"fail","error":error.to_string()});
                }
            };
            let original_operation = source.operation_id();
            let original_deadline = source.deadline();
            let original_wire = source.usage().clone();
            let original_work = source.source_usage().clone();
            let original_cancel = source.cancellation_handle();
            let mut owner = CellBep52ReleasePartialSourceSessionV1::new(source);
            let inherited_owner = owner.operation_id() == original_operation
                && owner.deadline() == original_deadline
                && owner.usage() == &original_wire
                && owner.source_usage() == &original_work
                && Arc::ptr_eq(&owner.cancellation_handle(), &original_cancel);
            let _ = ready.send(Ok(owner.cancellation_handle()));
            let expected = CellVersionLoaderContextV1 {
                commitment: plan.version().commitment(),
                model: &model,
                environment: &environment,
            };
            let mut calls = Vec::new();
            let result = (|| -> CellResultV1<()> {
                check(inherited_owner, "partial wrapper changed original owner")?;
                let store = CellStoreV1::open_read_only(&path)?;
                for (index, pieces, listener) in listeners {
                    let accepted = accept(&listener, deadline, &stopped)?;
                    let started = Instant::now();
                    let previous_wire = owner.usage().clone();
                    let previous_work = owner.source_usage().clone();
                    let outcome = owner.serve_member(
                        &store,
                        CellBep52PartialMemberV1 {
                            member_index: index,
                            storage_pieces: &pieces,
                        },
                        plan.commitment(),
                        &expected,
                        accepted,
                        *b"-CP1001-seed-peer001",
                    );
                    calls.push(json!({
                        "member":index, "pieces":pieces, "wall_ns":started.elapsed().as_nanos(),
                        "status":if outcome.is_ok() {"pass"} else {"fail"},
                        "error":outcome.as_ref().err().map(ToString::to_string),
                        "cumulative_chunk_loads":owner.source_usage().chunk_loads,
                        "cumulative_wire":wire(owner.usage()),
                    }));
                    outcome?;
                    check(
                        owner.usage().connection_attempts == previous_wire.connection_attempts + 1
                            && owner.usage().received_bytes >= previous_wire.received_bytes
                            && owner.usage().sent_bytes >= previous_wire.sent_bytes
                            && owner.source_usage().chunk_loads
                                >= previous_work.chunk_loads + 2 * pieces.len() as u64
                            && owner.source_usage().reserved_read_bytes
                                >= previous_work.reserved_read_bytes
                            && owner.source_usage().reserved_chunk_hash_bytes
                                >= previous_work.reserved_chunk_hash_bytes
                            && owner.source_usage().cpu_time_ns >= previous_work.cpu_time_ns
                            && owner.source_usage().cpu_scopes == previous_work.cpu_scopes + 1,
                        "partial source cumulative owner reset or incomplete piece serving",
                    )?;
                }
                check(
                    owner.deadline() == deadline,
                    "source original deadline changed",
                )?;
                Ok(())
            })();
            json!({
                "peer":peer, "status":if result.is_ok() {"pass"} else {"fail"},
                "error":result.err().map(|e| e.to_string()), "calls":calls,
                "operation":hex::encode(owner.operation_id()), "wire":wire(owner.usage()),
                "inherited_owner_preserved":inherited_owner,
                "source_work":{
                    "chunk_loads":owner.source_usage().chunk_loads,
                    "reserved_read_bytes":owner.source_usage().reserved_read_bytes,
                    "reserved_chunk_hash_bytes":owner.source_usage().reserved_chunk_hash_bytes,
                    "cpu_time_ns":owner.source_usage().cpu_time_ns,
                    "cpu_scopes":owner.source_usage().cpu_scopes,
                    "cpu_clock_fault":owner.source_usage().cpu_clock_fault,
                    "refusal_latched":owner.source_usage().refusal_latched,
                },
                "limits":{
                    "chunk_loads":4*plan.chunks(),
                    "reserved_read_bytes":8*plan.chunks()*u64::from(MAX_CHUNK_BYTES),
                    "reserved_chunk_hash_bytes":32*plan.chunks()*u64::from(MAX_CHUNK_BYTES),
                    "cpu_ns":30_000_000_000_u64,
                    "connections":owner_limits(&plan, deadline).max_connections,
                    "received_bytes":owner_limits(&plan, deadline).max_received_bytes,
                    "sent_bytes":owner_limits(&plan, deadline).max_sent_bytes,
                    "messages":100_000,
                },
            })
        });
        active.workers.push(SourceWorker {
            stop,
            cancellation: None,
            worker: Some(worker),
        });
        let cancellation =
            receive.recv_timeout(deadline.saturating_duration_since(Instant::now()))??;
        active.workers.last_mut().unwrap().cancellation = Some(cancellation);
    }
    check(
        active.endpoints[f.member_index].len() == 2,
        "two complementary tensor endpoints",
    )?;
    Ok(active)
}
