# Selected ordinary M05 read-only QoS snapshot

The explicit Cargo feature `hia-mempool-qos-native` and
`TRNM_MEMPOOL_QOS_PROFILE=selfhost` are mutually required. The default
ordinary LaneAdmissionGate::qos_snapshot uses the original unchanged Rust
body, and the selected function invokes the existing HIA lane_quota op25.
The optional Node Cargo forwarding does not activate the profile by default.

The only public constructor fixes private total/normal/critical capacities;
no production setter or struct literal can alter that invariant. The
selected owner checks this structural invariant before passing the actual
critical capacity, actual lane queue lengths, actual served streak and burst.
Restored queue, seen or fairness skew is observed read-only and never
self-healed by qos_snapshot. Neither admission, dequeue, queue, seen cache,
fairness/authority state nor persistence behavior is replaced.

The exact existing request is 56 bytes: LQV1, opcode25, three zero
reserved header bytes, six LEu64 values total capacity, critical reserve
(actual clamped critical capacity), normal queued, critical queued, served
streak, burst. Native output64 contains eight LEu64 fields in original
public order: normal queued, critical queued, saturating total queued,
normal/critical/total headroom, two canonical Boolean fresh-admissibility
flags. The selected x86-64 Rust adapter validates exact geometry, guarded
input/scratch/output, status and canonical Boolean fields. Valid reachable
state cannot refuse; an invalid native contract fails closed with an explicit
panic because the original API is infallible; there is no Rust fallback.

The existing unchanged HIA quota oracle exercises both selfhost and Direct,
full-u64 overflow and atomic guards, and real original public Rust queue
histories. The selected ordinary package runs its original full suite and
independent reachable/restored-state comparisons to a test-only original
Rust snapshot oracle. No native queue/seen/authority owner, Node production
activation, whole Node or whole chain native claim is made.
