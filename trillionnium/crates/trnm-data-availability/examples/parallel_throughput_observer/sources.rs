//! One persistent accounting owner per logical source and experimental arm.
//! A worker serializes connections; the two source peers have distinct owners.
use super::*;
use fixture::Fixture;

#[derive(Clone, Copy)]
pub(super) struct Policy {
    connections: u64,
    network_bytes: u64,
    messages: u64,
    loads: u64,
    read_bytes: u64,
    hash_bytes: u64,
}

impl Policy {
    pub(super) fn new(fixture: &Fixture, peer: usize, matrix: Matrix) -> Self {
        let connections = matrix.source_connections(peer);
        let chunks = fixture.binding.manifest().chunks().len() as u64;
        let payload = fixture.binding.manifest().size();
        let blocks = payload.div_ceil(CELL_BEP52_LEAF_BYTES_V2 as u64);
        let loads = 2 * chunks * connections;
        Self {
            connections,
            network_bytes: connections * payload + (16 << 20),
            messages: connections * (2 * blocks + 32) + 512,
            loads,
            read_bytes: loads * 2 * MAX_CHUNK_BYTES as u64,
            hash_bytes: loads * (32 << 20) + (1 << 20),
        }
    }

    pub(super) fn json(self) -> Value {
        json!({"max_connections_per_arm":self.connections,
            "max_received_bytes_per_arm":self.network_bytes,
            "max_sent_bytes_per_arm":self.network_bytes,
            "max_messages_per_arm":self.messages,
            "source_budget_on":{"max_chunk_loads":self.loads,
                "max_reserved_logical_read_bytes":self.read_bytes,
                "max_reserved_chunk_hash_bytes":self.hash_bytes,
                "max_thread_cpu_ns":10_000_000_000_u64},
            "never_replenished_between_connections":true})
    }

    pub(super) fn aggregate(policies: &[Self]) -> Value {
        json!({"logical_sources":policies.len(),
            "max_connections":policies.iter().map(|policy|policy.connections).sum::<u64>(),
            "max_received_bytes":policies.iter().map(|policy|policy.network_bytes).sum::<u64>(),
            "max_sent_bytes":policies.iter().map(|policy|policy.network_bytes).sum::<u64>(),
            "max_messages":policies.iter().map(|policy|policy.messages).sum::<u64>(),
            "source_budget_on":{"max_chunk_loads":policies.iter().map(|policy|policy.loads).sum::<u64>(),
                "max_reserved_logical_read_bytes":policies.iter().map(|policy|policy.read_bytes).sum::<u64>(),
                "max_reserved_chunk_hash_bytes":policies.iter().map(|policy|policy.hash_bytes).sum::<u64>(),
                "max_thread_cpu_ns":policies.len() as u64*10_000_000_000}})
    }

    fn network(self, plan: &CellBep52ReleasePlanV2, deadline: Instant) -> CellBep52ReleaseLimitsV2 {
        CellBep52ReleaseLimitsV2 {
            deadline,
            request_timeout: Duration::from_secs(5),
            max_connections: self.connections,
            max_received_bytes: self.network_bytes,
            max_sent_bytes: self.network_bytes,
            max_messages: self.messages,
            max_readback_bytes: plan.payload_bytes(),
            max_readback_chunks: plan.chunks(),
            max_readback_attempts: 1,
        }
    }

    fn work(self) -> CellBep52SourceWorkLimitsV1 {
        CellBep52SourceWorkLimitsV1 {
            max_chunk_loads: self.loads,
            max_reserved_read_bytes: self.read_bytes,
            max_reserved_chunk_hash_bytes: self.hash_bytes,
            max_cpu_time: Duration::from_secs(10),
        }
    }
}

pub(super) fn network(usage: &CellBep52PeerUsageV1) -> Value {
    json!({"connections":usage.connection_attempts,"received_bytes":usage.received_bytes,
        "sent_bytes":usage.sent_bytes,"received_messages":usage.received_messages,
        "sent_messages":usage.sent_messages,"refused_connections":usage.refused_connections})
}

fn work(usage: &CellBep52SourceWorkUsageV1) -> Value {
    json!({"chunk_loads":usage.chunk_loads,"reserved_logical_read_bytes":usage.reserved_read_bytes,
        "reserved_chunk_hash_bytes":usage.reserved_chunk_hash_bytes,"cpu_time_ns":usage.cpu_time_ns,
        "cpu_scopes":usage.cpu_scopes,"cpu_clock_fault":usage.cpu_clock_fault,
        "refusal_latched":usage.refusal_latched})
}

pub(super) struct Receipt {
    pub(super) error: Option<String>,
    pub(super) sent_bytes: u64,
    pub(super) received_bytes: u64,
    pub(super) details: Value,
}

struct Command {
    budget_on: bool,
    accept_deadline: Instant,
    reply: mpsc::SyncSender<Receipt>,
}

pub(super) struct SourcePeer {
    pub(super) address: SocketAddr,
    commands: Option<mpsc::SyncSender<Command>>,
    worker: Option<Worker<Value>>,
}

impl SourcePeer {
    pub(super) fn request(
        &self,
        budget_on: bool,
        accept_deadline: Instant,
    ) -> Result<mpsc::Receiver<Receipt>, Box<dyn Error>> {
        let (reply, receiver) = mpsc::sync_channel(1);
        self.commands
            .as_ref()
            .ok_or("source worker already closed")?
            .send(Command {
                budget_on,
                accept_deadline,
                reply,
            })?;
        Ok(receiver)
    }

    pub(super) fn finish(mut self) -> Result<Value, String> {
        self.commands.take();
        join(self.worker.take().unwrap())
    }
}

impl Drop for SourcePeer {
    fn drop(&mut self) {
        self.commands.take();
        if let Some(worker) = self.worker.take() {
            let _ = join(worker);
        }
    }
}

pub(super) fn start(
    fixture: &Fixture,
    peer: usize,
    deadline: Instant,
    matrix: Matrix,
) -> Result<SourcePeer, Box<dyn Error>> {
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    let address = listener.local_addr()?;
    let path = fixture.source_path.clone();
    let plan = fixture.plan.clone();
    let model = fixture.model.clone();
    let environment = fixture.environment.clone();
    let member = fixture.member_index;
    let policy = Policy::new(fixture, peer, matrix);
    let (commands, receiver) = mpsc::sync_channel::<Command>(1);
    let (ready, admitted) = mpsc::sync_channel(1);
    let worker = thread::spawn(move || {
        let result = (|| -> Result<Value, Box<dyn Error>> {
            let store = CellStoreV1::open_read_only(&path)?;
            let expected = CellVersionLoaderContextV1 {
                commitment: plan.version().commitment(),
                model: &model,
                environment: &environment,
            };
            let pin = plan.commitment();
            let reservation = policy.network(&plan, deadline);
            let off_operation = [matrix.operation_base() + peer as u8; 32];
            let on_operation = [matrix.operation_base() + 2 + peer as u8; 32];
            let mut off =
                CellBep52ReleaseSessionV2::new(off_operation, &plan, pin, &expected, reservation)?;
            let mut on = CellBep52ReleaseSourceSessionV1::new(
                CellBep52ReleaseSessionV2::new(on_operation, &plan, pin, &expected, reservation)?,
                policy.work(),
            )?;
            ready.send(())?;
            while let Ok(command) = receiver.recv() {
                assert_eq!(off.deadline(), deadline);
                assert_eq!(on.deadline(), deadline);
                assert_eq!(off.operation_id(), off_operation);
                assert_eq!(on.operation_id(), on_operation);
                let before = if command.budget_on {
                    on.usage().clone()
                } else {
                    off.usage().clone()
                };
                let work_before = on.source_usage().clone();
                let start_cpu = cpu_ns(true);
                let start = Instant::now();
                let result = accept(&listener, command.accept_deadline.min(deadline))
                    .map_err(CellErrorV1::from)
                    .and_then(|stream| {
                        if command.budget_on {
                            on.serve_member(
                                &store,
                                member,
                                pin,
                                &expected,
                                stream,
                                *b"-CV2001-seed-peer001",
                            )
                        } else {
                            off.serve_member(
                                &store,
                                member,
                                pin,
                                &expected,
                                stream,
                                *b"-CV2001-seed-peer001",
                            )
                        }
                    });
                let thread_cpu = cpu_ns(true)
                    .zip(start_cpu)
                    .map(|(end, start)| end.saturating_sub(start));
                let wall = start.elapsed().as_nanos();
                let after = if command.budget_on {
                    on.usage()
                } else {
                    off.usage()
                };
                let work_after = on.source_usage();
                let error = result.err().map(|error| error.to_string());
                let receipt = Receipt {
                    error: error.clone(),
                    sent_bytes: after.sent_bytes - before.sent_bytes,
                    received_bytes: after.received_bytes - before.received_bytes,
                    details: json!({"logical_source_peer":peer,"budget_on":command.budget_on,
                        "operation_id":digest_hex(if command.budget_on {on_operation} else {off_operation}),
                        "original_deadline_preserved":true,"serve_including_accept_wall_ns":wall,
                        "source_thread_cpu_ns":thread_cpu,"network_before":network(&before),"network_after":network(after),
                        "source_work_before":if command.budget_on {work(&work_before)} else {Value::Null},
                        "source_work_after":if command.budget_on {work(work_after)} else {Value::Null},
                        "source_work_cpu_delta_ns":if command.budget_on {Some(work_after.cpu_time_ns-work_before.cpu_time_ns)} else {None},
                        "source_chunk_load_delta":if command.budget_on {Some(work_after.chunk_loads-work_before.chunk_loads)} else {None},
                        "source_read_credit_delta":if command.budget_on {Some(work_after.reserved_read_bytes-work_before.reserved_read_bytes)} else {None},
                        "source_chunk_hash_credit_delta":if command.budget_on {Some(work_after.reserved_chunk_hash_bytes-work_before.reserved_chunk_hash_bytes)} else {None},
                        "error":error}),
                };
                if command.reply.send(receipt).is_err() {
                    break;
                }
            }
            Ok(json!({"logical_source_peer":peer,"policy":policy.json(),
                "budget_off_network":network(off.usage()),"budget_on_network":network(on.usage()),
                "budget_on_source_work":work(on.source_usage()),
                "budget_off_operation":digest_hex(off_operation),"budget_on_operation":digest_hex(on_operation)}))
        })();
        result.map_err(|error| error.to_string())
    });
    admitted.recv_timeout(Duration::from_secs(10))?;
    Ok(SourcePeer {
        address,
        commands: Some(commands),
        worker: Some(worker),
    })
}
