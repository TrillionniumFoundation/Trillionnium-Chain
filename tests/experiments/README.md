# Reproducible Chain component experiments

These development experiments use the main-based source at
`660e56ddb933c9a30740599d86ea932d07dc6f5e` unless explicitly scoped to
a pinned candidate. V10b uses `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`.
V11 uses `66585be5b018df47fcc005ea9cb9ef544dd3e88d`.
Each build keeps its own evidence. They do not change the selected
consensus profile, existing acceptance checks, historical evidence, release
authority, model installation or production state. Read each scope before
comparing measurements. Time, logical height, content availability, confirmed
transactions and useful model outcomes have different denominators.

| Question | Artifacts | Observed boundary |
| --- | --- | --- |
| Do the pinned inputs match? | [Historical](../../formal/pon-nakamoto-v1/joint_consensus_source_delta.py) and [V9 successor](../../formal/pon-nakamoto-v1/joint_consensus_continuation_delta.py) | Run the successor against its own reviewed tree. Neither checker discharges the consensus proof obligations. |
| Can public evidence differences be reconciled? | [Projection observer](public_pq_records/observe.py) | 208 public projections match declared redactions. Original qualification remains withheld. |
| Does the adopted model beat a second baseline? | [Paired observations](model_comparator/README.md) | The exposed four-item result changes direction with comparator choice. |
| Is block execution faster? | [Five M06 processes](m06_paired/README.md) | 180 timed pairs. No consistent gain across sender distributions and processes. |
| Can a second ledger recover the same state? | [In-memory](two_node_replay/README.md), [two-process loopback](two_process_pipeline/README.md) | 320 and 512 devnet blocks, respectively. The four-block window permits overlap. Neither is an independent WAN measurement. |
| Can two incomplete stores supply two generations? | [Rolling release](cell_rolling_release/README.md) | 12 local operations with content checks, a changed tail and disconnected cache reopens. |
| Which transport changes merit more testing? | [Two arms](cell_transport_profiles/README.md), [three arms](cell_coalesced_profiles/README.md) | 144 and 216 matched observations with small and large chunks. Patches are applied to temporary trees only. |
| Why can extra workers hurt? | [Concurrent service](cell_contention_profiles/README.md) | 360 bursts with four clients. Progress can be spread across incomplete outputs. |
| Can schedules reserve complete versions? | [Single receiver](../../formal/throughput-v1/RELEASE_CAPACITY.md), [cohort](../../formal/throughput-v1/RELEASE_ADMISSION.md), [native clients](cell_reservations/README.md) | Matched, fixed-budget, four-worker series published 58/288 without reservation and 216/288 with reservation. The 72 deferred offers remain in demand. |
| Do public learning records still line up? | [Phase replay](learning_projection/README.md) | All 30 files and ten phase offsets reconciled. The original stdout check remains held. |
| Does a larger send window shorten receipt times? | [Latency and pending bytes](pipeline_latency/README.md) | A four-block window increased median reply observation delay in all 16 paired runs. First confirmation arrived sooner in nine. |
| Does the first-window benefit persist? | [Two delivery windows](cell_deferred_delivery/README.md) | Both policies reached 144/144 after two windows. The observed difference in total response bytes was 1.46%. |
| How does a version change affect pending work? | [Finite queue model](cell_demand_bounds/README.md) | Deterministic model and 12,288 short schedules. Late invalidation can leave paid transfers undelivered. |
| Can two versions share a protected environment? | [Durable catalog](cell_durable_versions/README.md) | Seven processes. The last duty preserves the shared object until explicit retirement. |
| What happens after a process exits during release acknowledgment? | [Recovery boundaries](cell_reconcile_exit/README.md) | 72 interrupted calls, 108 full byte checks. The external accounting ledger and physical power loss are outside the experiment. |
| Can two large state histories be reconstructed? | [65,536 keys](large_key_continuity/README.md) | Two original cases passed serially after four previous timeouts. Two methods independently checked 50 distinct block states. Node optimization level zero. |
| Can pinned discovery recover two releases? | [Two-hop retrieval](cell_dht_pinned_retrieval/README.md) | Each of two local series has six rounds and 24 full online or offline version reads. The UDP discovery peers are fixtures. |
| Does cached content still need authorization? | [CPV4 policy](cell_dht_cpv4_authorization/README.md) | 24 allowed scans, 24 lifetime refusals, 12 withdrawals. Trusted time and the current statement come from a local owner. |
| Can a funded release recover after a process exits? | [Journal and target](cell_budget_recovery/README.md) | Of 50 exits, 34 recovered normally. Sixteen needed separate repair funding before all 50 could be read offline. |
| Which funding batches fit before expiry? | [Repair deadline](cell_budget_window/README.md) | Across 48 paired schedules both policies served 28. A slot check reduced funding transactions from 102 to 62. Four more cases cover expiry after copying. |
| Does a current repair last through funding confirmation? | [Native confirmation observations](cell_repair_confirmations/README.md) | 24 pairs had equal funding histories. Only six covered one more block when all new transactions met the local confirmation rule. |
| How much storage survives an update? | [Shared funding](cell_shared_funding/README.md) | Changing only a 200-byte runtime required 651 new custody bytes in this fixture. All 16 shared references survived expiry until explicit release. |
| Can two generations of typed readers coexist? | [Concurrent snapshots](cell_snapshot_readers/README.md) | 48 handles and 96 reads. A local external lock excludes simultaneous selection changes. Historical handles are reopened after a change. |
| Can retrieved weights take part in a small local training loop? | [Typed inference](cell_typed_inference/README.md) | Each eight-trial series had four switches and four retained versions. Synthetic external scoring and one gradient step, without production execution authority. |
| Can a fixed evaluation reject early? | [Additive score](public_fit_gate/README.md), [pooled tail loss](public_tail_gate/README.md) | Independent finite references cover 1,296 and 729 synthetic traces. Neither calculator accepts early or establishes a real model gain. |
| How much service can be reserved after confirmation? | [Prospective terms](cell_planned_lease/README.md) | Two plans each covered two blocks in 24 on-time cases. All 12 one-block late controls missed dispatch. |
| What does the control channel add? | [Five delivery profiles](cell_owner_metadata/README.md) | Includes independently fresh policy inputs and signed statements. In the normal fixture a dictionary hit saved 943 bytes over independent compression. A miss added 64 bytes. |
| Can the ordinary signed Head result be interpreted as a request rate? | [Original and paced calls](head_cadence/README.md) | Eight of ten original rounds stopped before completion. All 768 deliberately paced calls completed. Neither series establishes sustained capacity. |
| What is a sufficient conditional delivery rate? | [Burst service bounds](delivery_service_bound/README.md) | A FIFO model matches 53,248 schedules. It consumes the earlier 320 block records without generating new network measurements. The original qualification remains on hold. |
| Can the SQLite history count be reduced? | [Journal prototype](head_prefix_cache/README.md), [live read-only comparison](head_owner_shadow/README.md) | Separate synthetic costs and 1,462 agreeing observer snapshots at two real development stores. The server is unchanged. |
| Do retained bytes grant current execution permission? | [Restart and renewal](cell_custody_restart/README.md) | All 16 replicas recovered content. Only eight with current authorization proceeded to synthetic inference. |
| Can several file sources supply one larger release? | [Direct and staged downloads](cell_multisource_delivery/README.md) | 84 releases from single-file providers. Reusing a prior release reduced payload from 1,573,202 to 524,318 bytes. Parallel staging did not win consistently. |
| When is it safe to skip evaluations? | [Paired strata](public_stratified_eval/README.md) | Conditional sampling and known bounds reduce synthetic costs. Incorrect assumptions about the skipped stratum can overturn the decision. |
| Can both funding stages wait for confirmation? | [Reservation calendar](cell_funding_pipeline/README.md) | 128 fresh cases. The width-dependent rule covered 32/32 selected cases with 12 fewer tasks than the universal reserve. It gave up 36 blocks of aggregate coverage. |
| Can a client save work by waiting? | [Schedule proof](confirmation_schedule/README.md), [native comparison](confirmation_native_schedule/README.md) | In twelve mixed cases a three-block allowance cut query CPU but raised logical p95 from 60 to 90 seconds. At 256 items per block, both schedules issued identical requests. |
| Does a single shared cache finish sooner? | [Four policies and restart](cell_shared_store/README.md), [ext4 and tmpfs pairs](cell_store_disk/README.md) | Shared first passes finished 6/16. All ten retries needed new grants. Direct writes won all eight ext4 pairs on the second host. |
| Do storage payments cover the receipt fees? | [Native debits, credits and restart](cell_service_payment/README.md) | A provider collecting the original 1,000 units spent 1,372 on receipts. Across 40 cases, 144 payments were confirmed and reread. Four cases withheld all settlement. |
| Can two-version replicas meet a deadline? | [Correlated domain model](cell_domain_coverage/README.md) | A one-domain loss requires 49 slots for the best aligned placement. The 45-slot construction assumes cross-version piece selection and greater storage. |
| Can separate processes supply pieces of one matrix? | [Pinned warm updates](cell_piece_sources/README.md) | In four local updates, splitting the missing indices reduced peak TCQ3 response bytes from 262,326 to 131,182. Direct BEP52 with intact files finished earlier in all four pairs. |
| Is an aggregate break-even price enough? | [Provider cash flows](cell_provider_terms/README.md) | At 324 units per member and zero other cost, just one of 15 task partitions covered each provider's fees. Opening funds were still required. |
| Who funds continued storage? | [Repeated funding](cell_renewal_capital/README.md), [two original ledger terms](cell_renewal_native/README.md) | Eight local ledgers confirmed 64 payments. Eighteen scheduled reads per run required explicit retirement at the handoff. The sponsor spent 8,840 units per run. |
| What if one source is missing at cold start? | [Signed discovery and split transfer](cell_piece_cold/README.md) | All weights arrived in three incomplete attempts. Only the later 44-byte configuration allowed a full read. |
| Can a published V5 update reach confirmation on a continuous chain? | [Native two-ledger history](model_chain_replay/README.md) | Four repetitions of one 318-block path confirmed two distinct releases. A neutral candidate retained the second model. |
| Does the next confirmed score preserve previous performance? | [Separate task windows](model_window_retention/README.md) | Three confirmed successors scored equally on new rows but got 0, 6 and 6 out of 6 on the previous rows. |
| Can peers deliver the actual released model bytes? | [History to M09](cell_v5_materialization/README.md) | Twelve local transfers and 20 offline process reads matched both ILM3 artifacts. The adapter supplies the mapping and development authorization. |
| How much of the same history can ordinary payments share? | [Mixed load](model_mixed_load/README.md) | With eight transfers per previously empty block, 1,408 of 1,456 transfers confirmed by height 190 and both model confirmations stayed at 62 and 190. |
| Can one store hold alternative successors without confusing the selected version? | [Local selection and rollback](cell_window_selection/README.md) | The selected consumer reopened the correct model 28 times, including six explicit returns to the parent. Authority remained local. |
| How much service is enough for a queued group? | [Business liveness](business_liveness/README.md) | In a controlled eight-transfer fixture the last inclusion moves from height two to four and the last confirmation from eight to ten. The time bound is conditional. |
| Can an earlier sender reduce the same tail? | [Ordered submissions](pool_service_shaping/README.md) | With a second permitted submission the last positive observation moves from ten to nine. Hard per-height limits remain in force. |
| Is the history reader limited by fetching packets? | [Bounded prefetch](history_prefetch/README.md) | A serial receiver occupied over 98% of median local time. The four-block window had no consistent advantage over two. |
| Does selection imply permission to read? | [Renewal timing](cell_window_authority/README.md) | Earlier renewal completed 60 of 69 scheduled reads against 48 with later renewal despite the same three choices. |
| Does sparse updating always save traffic? | [16 MiB placement](cell_piece_scale/README.md) | One layout transferred 128 payload bytes on a matching edit and 16 MiB after moving the changed positions. |
| Can outstanding requests overlap inside a piece? | [BEP52 window](cell_bep52_window/README.md) | At a 1 ms acceptance floor four outstanding requests improved cold logical throughput 2.55 times. With no added delay there was no stable advantage. |
| Does publication predict performance under changed comments? | [Controlled transfer](model_transfer_panel/README.md) | Four procedures obtained confirmation in both orders. All missed at least one prespecified retention requirement. |
| Do paired features remove the problem? | [Direct update](model_invariant_edit/README.md) | An initially perfect panel became four errors under new identifiers. Twenty single-token feature cases were incorrect. |
| How far does a strict classification margin transfer? | [Margin correction](model_margin_edit/README.md) | All 12,288 formal possibilities were correct. The separate historical panel lost three net answers. |
| Can the same base update represent both finite panels? | [Joint constraints](model_joint_constraints/README.md) | The fitted model satisfies the historical and template constraints. All 25 historical rows were used for fitting. |
| Can one caller combine same-tip reads? | [Receiver costs](receiver_costs/README.md) | Single-batch query CPU was lower in all 32 pairs. End-to-end elapsed time improved in 22. |
| Can local selection use a confirmed equal-score candidate? | [Selected delivery](cell_joint_admission/README.md) | One of six distinct histories met the fitted gate. Two native deliveries reproduced it through reopen and withdrawal. |
| Do six successors suffice across work changes? | [Observed eligibility](confirmation_work_windows/README.md) | In one history 12 of 64 transfers needed further work, up to depth twelve. |
| Can direct commit times be added to existing stage costs? | [Legacy commit timers](legacy_commit_observation/README.md) | No. The intervals are nested. Reopening between two distinct commits also recovered a new tip. |
| Is waiting for enough additional work cheaper than polling? | [Four native clients](confirmation_work_cost/README.md) | All 32 changing-work pairs saved CPU with known increments. Reading complete stats each height cost more in all 48 pairs. |
| How do credit and block-count floors differ? | [Conditional interval bounds](credit_count_windows/README.md) | An assumed two-thirds share on one vector gives counts 43, 54 or 60 depending on interval coverage. No share was established. |
| Can two required replay owners process at once? | [Paired receiver barrier](paired_receiver_barrier/README.md) | Parallel per-height replay reduced elapsed time in 16 pairs. Both owners performed their full checks. |
| How often did simultaneous consumers obtain whole versions? | [Concurrent BEP52 clients](cell_bep52_fanout/README.md) | With three local sources, 99/120 concurrent fresh opens delivered complete versions. Two alternative source policies each reached 120/120. |
| Which progress survives a planned stop? | [Reader recovery](paired_reader_recovery/README.md) | 100 stops across 13 two-owner histories retained 2,560 unique receipts per history. |
| Does a separate process remove source-open contention? | [Process delivery](cell_bep52_processes/README.md) | Three fresh opens failed before payload. Pre-opened controls all delivered. Offline reads succeeded with current permission. |
| Which current review rows have matching named source? | [V10 public ledger](source_review_scope/README.md) | 488 of 642 rows refer to a log and a matching file identity. This count gives no assurance of execution. |
| Does a progress checkpoint save total time? | [Bounded application reads](reader_checkpoint/README.md) | Rechecking fewer rows under added assumptions reduced scan time. Retaining full checks cost more time in four pairs. |
| Which pieces survive an orderly transfer stop? | [Partial delivery](cell_bep52_resume/README.md) | 36 interrupted runs retained all verified pieces. Their usefulness depended on the next version. |
| Can a transaction cache reduce block traffic? | [Native packet reconstruction](packet_relay_cost/README.md) | Reusing existing transactions saved post-production bytes. Sending them just to prime the cache increased total traffic. |
| Which earlier experiments transfer to V10b? | [Replay inputs](v10b_replay_scope/README.md) | Source and test mappings identify changed dependencies. Rebuild and remeasure each implementation. |
| Do more execution workers help? | [V10b worker scaling](v10b_executor_scaling/README.md) | Eight workers beat one in 199/200 rounds. At 256 senders the state root occupied more than half of all 120 eight-worker calls. |
| Can two small P2P sources reconstruct a complete version? | [V10b native delivery](cell_v10b_three_modes/README.md) | 64 Base and 36 all-member loopback reads verified. Small files can dominate the remaining time. |
| Did the revision improve the same executor workload? | [Matched release builds](m06_candidate_pairs/README.md) | Two runs of eight process pairs each. A small 64-sender gain reversed direction in the repeat. |
| Which confirmed releases have matching use? | [Receipt accounting](confirmed_service_accounting/README.md) | Two local reads match two releases on one history. No independent adoption, net utility or model payment result follows. |
| Does a complete Base suffice? | [V10b dependencies](cell_v10b_dependency_delivery/README.md) | Replicating only the Base left 0/4 versions usable after a known source omission. Two copies of every required object on three providers served 6/6. |
| When do fewer bytes reduce latency? | [Frame timings](packet_relay_timing/README.md) | With 16 of 256 transactions missing, the ID relay won 4/6 matched-cache pairs at 1 ms and 0/6 at 8 ms of additional round-trip time. |
| When is reusing a parent state cheaper? | [V10b root and snapshot costs](v10b_state_root_cost/README.md) | Charging the seed cost left 64/128 individual calls and 192/192 two-call subsets ahead of rebuilding. Subsets overlap. |
| Which V10b procedures have contracts? | [Document and registry inventory](v10b_document_scope/README.md) | 39 documented operations, 25 profiles and no registered ordinary product entrypoint. |
| Which declarations have a passing case? | [Case and group readback](v10b_selector_readback/README.md) | 600 of 638 distinct selectors passed inside successful groups. Another 25 passed inside failed groups. |
| Why did three execution expectations fail? | [Account hint controls](account_hint_conformance/README.md) | Two original builds failed the same counter checks. An isolated test adjustment passed on both. |
| How much does worker parallelism cost? | [Paired Node replays](v10b_node_replay/README.md) | Eight workers reduced elapsed time and increased process CPU in 16/16 pairs. |
| Do arithmetic hits eliminate history work? | [History reader observations](v10b_owner_reuse/README.md) | 515 packet hits and 16 computations still accompanied 48 history checks per 16-block history. |
| How does retained history affect the same load? | [Growing native histories](v10b_history_scaling/README.md) | Per-height service time rose across 128 blocks while input counts repeated. |
| Does borrowing matched rows improve elapsed time? | [Paired packet readback](v10b_packet_row_copy/README.md) | Two of eight pairs finished faster with the isolated change. No robust speedup. |
| Which arithmetic caches save time? | [Fixed snapshot comparisons](v10b_history_factorial/README.md) | Clearing all three pools increased wall time in 64/64 matched full walks. |
| Where is delta time spent? | [Detailed SQLite and CPU timings](v10b_delta_stages/README.md) | Advancing the SQL result cursor was the largest interval in all 64 detailed walks. |
| Can an owner request multiple members together? | [Isolated V3 batch experiment](cell_v10b_owner_batch/README.md) | The candidate patch shares scheduling and retains admission costs. It has no production authority. |
| Are interrupted batches free? | [Batch lifecycle](cell_v10b_batch_lifecycle/README.md) | Cancelling an admitted four-member batch kept all four attempts and the two-pass reservation. |
| Does the placement of four changes matter? | [Adjacent and scattered edits](cell_v10b_version_migration/README.md) | Four adjacent changes required 4 MiB of fresh payload and four scattered changes required 16 MiB. |
| Can tiny updates replace large piece transfers? | [Sparse update controls](cell_v10b_sparse_updates/README.md) | A 168-byte application change reduced bytes but lost the local time comparison. |
| When do small updates help? | [Paced TCP delivery](cell_v10b_paced_updates/README.md) | The sparse path won 12/12 pairs at 16 MiB/s and 0/12 at 128 MiB/s on loopback. |
| Can a consumer retain the model lineage? | [Native shard placement](cell_v10b_retained_shards/README.md) | Of 256 enumerated cases, 88 yielded the child and 38 yielded both versions with retained history. |
| Must four providers overlap in time? | [Configured peer TCP](cell_v10b_shard_loopback/README.md) | Two disjoint pairs supplied both versions in 16/16 trials with retained shards. |
| How large is the metadata bill? | [Manifest transport](cell_v10b_control_projection/README.md) | Reusing fields and compression saved a further 3,144 bytes over plain compression on one fixture. |
| Can the unregistered training step be replayed? | [Original controlled M16 training](v10b_m16_training/README.md) | 3,855 candidate and 771 pooled coordinates matched independent arithmetic. Zero eligible held-out partitions. |
| Does eliminating duplicate pooled training pay off? | [Pooled training reuse](v10b_pooled_reuse/README.md) | 126,840 fewer sample steps saved a median 1.96% process CPU in eight pairs. Four finished sooner. |
| Does a schema layout change reliably improve the receiver? | [Delta layout](v10b_delta_layout/README.md) | Fewer pages, slower admission and activation in three of four pairs. |
| Do current expectations match the native tests? | [Snapshot observation](v10b_snapshot_signal/README.md), [history roster](v10b_history_roster/README.md) | Two isolated candidate corrections preserve the original control results. |
| What limits a new model comparison? | [Development panels](v10b_m16_panels/README.md) | Capacity conditions and baseline denominators for paired observations. |
| Can the archive cross the previous account threshold? | [Release controls](v10b_release_capacity/README.md), [signed growth](v10b_growth_cold/README.md) | Separate preallocation and signed-growth experiments. |
| Are the large-state controls reproducible? | [Original tests](v10b_original_cpu/README.md), [workspace](v10b_workspace_cpu/README.md), [cgroup receipts](v10b_cpu_quota/README.md) | Explicit CPU limits on four selected tests. Earlier campaign outcomes remain unchanged. |
| Which source was checked in full? | [Full candidate and temporary merge](v10b_full_checkout/README.md) | Two Git commits, identical trees, 42,511 tracked paths. |
| Which time qualifies a prefix? | [Three backends](v10b_clock_eligibility/README.md) | Prefix timestamp maxima, local eligibility and clock measurement conditions. |
| Can a receiver catch a moving branch? | [Entry condition](v10b_bootstrap_service/README.md), [native backlog](v10b_bootstrap_native/README.md), [continuous releases](v10b_rolling_catchup/README.md) | Entry deadlines and later arrival deadlines remain separate. |
| Will a reservation hold over longer runs? | [Service](v10b_reserved_service/README.md), [long horizon](v10b_reserved_horizon/README.md), [margin](v10b_reservation_margin/README.md) | More work can finish than completes on time. |
| Where does the time go? | [Two receivers](v10b_confirmation_overlap/README.md), [page cache](v10b_receiver_pager/README.md) | A faster elapsed run can take more CPU. The page-cache comparison preserved the history read count. |
| What do the seven categories cover? | [Source contracts](v10b_pq_contracts/README.md), [integration programs](v10b_provider_interop/README.md), [named controls](v10b_named_authority/README.md) | Source identity, program execution and acceptance remain distinct. |
| Can an interop report identify its Cargo dependency? | [Profile readback](v10b_mldsa_identity/README.md) | Both builds disagree with the original literal version label. |
| What is billed and retained? | [Shard accounts](cell_v10b_shard_accounts/README.md), [retention](cell_v10b_shard_term/README.md) | Storage proof, payment and refund have distinct conditions. |
| Can a reader follow another generation? | [Slot handoff](cell_v10b_joint_handoff/README.md), [catalog handoff](cell_v10b_catalog_handoff/README.md) | Development transactions, cold reads and six-slot replay. |
| Can records survive process handoff? | [Passive replica](cell_v10b_passive_replica/README.md), [writer reopen](cell_v10b_writer_reopen/README.md) | Same-operator experiments, including finite missing-piece recovery. |
| What if durable effects arrive in different orders? | [In-flight](cell_v10b_inflight_accounting/README.md), [pre-copy](cell_v10b_pre_copy/README.md), [repair close](cell_v10b_repair_close/README.md) | Physical completion, journal observation, payment and expiration can occur in different processes. |
| Can entry survive a CPU quota? | [Cold controls](v10b_quota_entry/README.md), [retained history](v10b_warm_entry/README.md) | Fixed release deadlines expose misses hidden by gating the next block on a busy reader. Warm entry shifts work to an earlier process. |
| Which costs can be reduced? | [Account controls](v10b_account_cost_limits/README.md), [record reuse](v10b_record_handoff/README.md), [packet decoding](v10b_packet_reuse/README.md), [readback scopes](v10b_history_scope/README.md) | Wall and thread clocks can disagree. Identical suffix data does not establish that the second walk can be omitted. |
| Can a repaired Cell survive a term change? | [Per-height reads](cell_v10b_height_reads/README.md), [two storage terms](cell_v10b_cross_term/README.md), [policy changes](cell_v10b_cross_policy/README.md) | Check the selected version, physical coverage and live authorization separately. The two devices had one operator. |
| Which receipts are still active? | [Last operation](cell_v10b_tail_exit/README.md), [32-block scan](cell_v10b_history_scan/README.md), [two switches](cell_v10b_branch_receipts/README.md), [open claims](cell_v10b_open_settlement/README.md) | Current payments follow the active branch. Equal final budgets can coexist with different observation histories. |
| Can different devices contribute separate streams? | [Striped file replay](cell_v10b_striped_copy/README.md) | Three explicitly placed pairs of streams and a fourth reader, all fifteen four-stream choices in two orders. One operator and an out-of-band plan. |
| Does reusing SQL statements help during live admission? | [Dependency check](v10b_dependency_walk/README.md), [live reads](v10b_live_leases/README.md) | The short paired run retained all responses. There was no increase in timely confirmations. |
| What if production overlaps startup? | [Shared CPU](v10b_quota_handoff/README.md), [scheduled starts](v10b_periodic_admission/README.md) | The earliest qualified cut can have no remaining coverage. An exact repeated-cost calculation separates a finite burst from sustainable spacing under its assumptions. |
| Does the original full-capacity control pass a CPU quota? | [Preallocated and signed controls](v10b_capacity_service/README.md) | The preallocated test passed. The separate signed trajectory stopped with a disk-full result after its 192nd block marker. |
| Can owner changes overlap a continuous schedule? | [Retained service](v10b_retained_stream/README.md), [five handovers](v10b_repeated_switch/README.md), [switching bound](v10b_burst_envelope/README.md) | Scheduled delay, producer binding time and actual coverage have different gates. Arbitrary concatenation of observed costs can exceed the worst individual cycle. |
| How can a planned stop preserve eligibility and accounting? | [History equivalence](cell_v10b_recovery_equivalence/README.md), [active claims](cell_v10b_active_accounting/README.md), [exact intent](cell_v10b_intent_pin/README.md), [single preview](cell_v10b_serial_plan/README.md) | Reconcile old and new terms separately. The local recovery protocol depends on approved intent and a single writer. A projection cannot authorize an unknown earlier transition. |
| Did the storage and dependency changes qualify? | [Wait accounting](v10b_live_leases_tmpfs/README.md), [six dependencies](v10b_dependency_profile/README.md), [SQLite build](v10b_sqlite_codegen/README.md) | Small timings, callback results and acceptance decisions remain separate. The two SQLite timing pairs failed the original sampled-memory condition. |

## Receipt coverage, rolling readers and measured update decisions

* [Paced identities](v10b_pacer_delivery/README.md) and [fixed receipt plans](v10b_fixed_receipt_plan/README.md) keep the declared score floor separate from a named block and the full release ledger. [Parent replay](v10b_parent_replay/README.md) reconstructs the omitted history on an authenticated native receiver. [Overlapping readers](v10b_reader_overlap/README.md) checks all five changes, old and new replies, finite participation and actual coverage. A qualified handle alone makes no response time guarantee.
* [Campaign accounting](v10b_campaign_accounting/README.md) reconstructs phase completion separately from acknowledgements and history equality. A partial batch of valid receipts cannot qualify an unfinished campaign.
* [Owner sessions](cell_v10b_owner_session/README.md), [split metadata](cell_v10b_split_metadata/README.md) and [warm successor](cell_v10b_warm_successor/README.md) test the actual costs of opening readers, recovering placement metadata and reusing a predecessor. [Cache capacity](cell_v10b_cache_capacity/README.md), [rolling capacity](cell_v10b_rolling_capacity/README.md) and [sustainable supply](cell_v10b_sustainable_supply/README.md) use explicit finite models. They distinguish feasible histories, cycles and strategies that can continue with late disclosure.
* The [SDK](v10b_tap21_sdk/README.md) and [manifest lifecycle](cell_v10b_manifest_lifecycle/README.md) experiments are role and implementation checks for isolated development artifacts. Neither changes chain-wide qualification.
* [Utility controls](v10b_utility_controls/README.md), [routed training](v10b_routed_training/README.md) and [file coverage](v10b_expert_coverage/README.md) compare actual fitted candidates and fixed evaluation results with retrospective ceilings. The latest candidate improves several macro averages but still earns zero in every primary context. Follow the individual source options to reproduce fitting and the original evaluation separately.

## Live clocks, delayed answers and Cell budgets

* The [current reader](v10b_timed_readers/README.md) and [historical delivery](v10b_pinned_delivery/README.md) serve different questions. [Receipt bandwidth](v10b_receipt_bandwidth/README.md) bounds an ideal dedicated link using measured local completions. [Sampled clocks](v10b_observer_clocks/README.md) distinguish the timestamp of a development view from elapsed host time.
* [Recovery windows](cell_v10b_recovery_windows/README.md) and [shared I/O](cell_v10b_recovery_io/README.md) study joint request feasibility. [Dynamic loading](cell_v10b_dynamic_reads/README.md), [indexed slices](cell_v10b_indexed_slices/README.md) and [local handoffs](cell_v10b_pipe_handoff/README.md) exercise the public units through different reader paths. [Two contacts](cell_v10b_contact_budget/README.md) quantifies the extra first-round bytes needed when the last available source is unknown.
* [Routing capacity](v10b_route_capacity/README.md) and [causal routing](v10b_causal_file_routing/README.md) compare decisions under different information budgets. [One cumulative model](v10b_cumulative_single/README.md) and [checkpoint costs](v10b_single_checkpoints/README.md) tie answer counts to actual process and restart work. The [calibration rule](v10b_transfer_guard/README.md) failed its transfer comparison. Keep these observed development data separate from a new, unseen evaluation.

## Measure the load, time and transfer that reached the reader

* The [identity ledger](v10b_identity_ledger/README.md) reconciles first observations, later requests and coinciding payloads across runs. [Confirmation clocks](v10b_confirmation_clocks/README.md) separate delivery of the block from observation of its sixth successor. [Two repeat requests](v10b_double_receipts/README.md) show how demand can wait across changes. [Receiver limits](v10b_receiver_path/README.md) and [ordering](v10b_reply_order/README.md) give conditional schedule bounds.
* [Actual release](v10b_wall_release/README.md) measures the deadline cost of respecting elapsed time. [Elapsed confirmations](v10b_wall_confirmations/README.md) recheck the observation time after each owner change. [Demand during copy](v10b_change_demand/README.md) compares when a retiring reader can still answer.
* A [complete change](cell_matrix_switch/README.md), [control overhead](cell_matrix_controls/README.md), [three-site relay](cell_matrix_relay/README.md), [separate phases](cell_matrix_phased/README.md), [clock bounds](cell_matrix_clock_bounds/README.md), [two-source reconstruction](cell_matrix_two_of_three/README.md) and [standby cache](cell_v10b_standby_cache/README.md) measure distinct parts of distribution. Each remote campaign uses one operator.
* [Shifted prefixes](v10b_prefix_shift/README.md) and an [exact pilot population](v10b_pilot_population/README.md) constrain what calibration can establish. [Version accounting](v10b_version_net/README.md), [migration cost](v10b_version_cost/README.md) and [reader reuse](v10b_version_reader/README.md) reconcile benefits and costs under observed workloads.
* [Six matrix versions](cell_matrix_generations/README.md) compare retained byte counts with actual read coverage when one generation is incomplete. Local assembly and four-device file transfers are separate measurements.

## Check the successor, live reads and device transfers

* The V11 candidate is `66585be5b018df47fcc005ea9cb9ef544dd3e88d`. The [registered inputs](v11_qualification_reuse/README.md) stay fixed across the selected 148 paths. The [full source comparison](v11_source_checkout/README.md) and [request observation](v11_snapshot_observation/README.md) report separate checkout and compiler evidence. The [handover lemma](v11_joint_service_lemma/README.md) conditions on recorded serial service times and the V11 timing rules. It assigns none of the unknown environmental parameters.
* The [bounded crossing](v10b_growth_bounded_io/README.md) starts at 65,520 accounts. Both media preserved two histories, including nonce 8 on the branch that grew to 65,552 accounts. The [interior batch series](v10b_continuous_batches/README.md) measured fresh positive responses for 74 of 80 scheduled blocks. [Client calendars](v10b_client_calendar/README.md) evaluate separate hypotheses about external arrivals.
* The [generated releases](cell_matrix_weight_profiles/README.md), [site directories](cell_matrix_site_directory/README.md) and [loopback directory service](cell_directory_discovery/README.md) exercise known versions, provider lookup, checkpoint reuse and local content recovery. The [staged T4 comparison](cell_matrix_device_switch/README.md) distinguishes a ready change index from the cost of scanning both targets. [Projection coverage](cell_matrix_probe_coverage/README.md) explains why the full-array checks still matter. The [mapped T4 run](cell_matrix_mapped_device/README.md) includes actual range reads, two-lane reconstruction, host preparation and synchronized projection.

## Offline readback

Use Python 3.11+, standard project dependencies, Git and a full checkout
including the referenced public evidence and Git object history for
`984ab6ad177ad2cdf275f7890b427a0ae957b1a1`. Run from the repository root.
These commands inspect retained data and run regression cases. They do not
measure the hardware or rerun the native probes.

```sh
d=tests/experiments
python3 -B "$d"/model_comparator/observe.py
python3 -B "$d"/model_comparator/test_observation.py
python3 -B "$d"/m06_paired/test_paired_m06.py
python3 -B "$d"/two_process_pipeline/run.py --verify --out "$d"/two_process_pipeline/observations
python3 -B "$d"/two_process_pipeline/test_records.py
python3 -B "$d"/cell_coalesced_profiles/verify.py
python3 -B "$d"/cell_contention_profiles/verify.py
python3 -B "$d"/cell_contention_profiles/verify.py --capacity
python3 -B "$d"/cell_contention_profiles/test_verify.py
python3 -B "$d"/cell_reservations/verify.py
python3 -B "$d"/cell_reservations/test_results.py
python3 -B "$d"/public_pq_records/test_observe.py
python3 -B "$d"/learning_projection/test_readback.py
python3 -B "$d"/pipeline_latency/test_latency.py
python3 -B "$d"/cell_deferred_delivery/verify.py
python3 -B "$d"/cell_deferred_delivery/test_delivery.py
python3 -B "$d"/cell_demand_bounds/test_bounds.py
python3 -B "$d"/cell_durable_versions/run.py --verify
python3 -B "$d"/cell_durable_versions/test_versions.py
python3 -B "$d"/cell_reconcile_exit/replay.py --verify
python3 -B "$d"/cell_reconcile_exit/test_replay.py
python3 -B "$d"/large_key_continuity/identify.py .
python3 -B "$d"/large_key_continuity/test_replay.py
python3 -B "$d"/large_key_continuity/verify.py
python3 -B "$d"/cell_dht_pinned_retrieval/verify.py
python3 -B "$d"/cell_dht_pinned_retrieval/verify.py "$d"/cell_dht_pinned_retrieval/repeat.json
python3 -B "$d"/cell_dht_cpv4_authorization/verify.py
python3 -B "$d"/cell_budget_recovery/verify.py
python3 -B "$d"/cell_budget_recovery/test_budget.py
python3 -B "$d"/cell_budget_window/check.py
python3 -B "$d"/cell_budget_window/test_window.py
python3 -B "$d"/cell_repair_confirmations/check.py
python3 -B "$d"/cell_repair_confirmations/test_confirmations.py
python3 -B "$d"/cell_shared_funding/check.py
python3 -B "$d"/cell_shared_funding/test_shared.py
python3 -B "$d"/cell_snapshot_readers/verify.py
python3 -B "$d"/cell_typed_inference/verify.py
python3 -B "$d"/cell_typed_inference/verify.py "$d"/cell_typed_inference/series2
python3 -B "$d"/public_fit_gate/test_gate.py
python3 -B "$d"/public_tail_gate/test_tail_gate.py
python3 -B "$d"/cell_planned_lease/validate.py
python3 -B "$d"/cell_planned_lease/test_plan.py
python3 -B "$d"/cell_owner_metadata/verify.py --vectors
python3 -B "$d"/head_cadence/check_sources.py .
python3 -B "$d"/head_cadence/verify.py
python3 -B "$d"/head_cadence/test_verify.py
python3 -B "$d"/delivery_service_bound/verify.py
python3 -B "$d"/delivery_service_bound/verify.py --replay "$d"/two_node_replay
python3 -B "$d"/delivery_service_bound/verify.py --source .
python3 -B "$d"/delivery_service_bound/test_model.py
python3 -B "$d"/head_prefix_cache/verify.py
python3 -B "$d"/head_prefix_cache/verify.py --source .
python3 -B "$d"/head_prefix_cache/state_model.py
python3 -B "$d"/head_prefix_cache/test_verify.py
python3 -B "$d"/head_owner_shadow/verify.py
python3 -B "$d"/head_owner_shadow/verify.py --source .
python3 -B "$d"/head_owner_shadow/test_verify.py
python3 -B "$d"/cell_custody_restart/verify.py
python3 -B "$d"/cell_multisource_delivery/combined.py
python3 -B "$d"/public_stratified_eval/test_paired_cost.py
python3 -B "$d"/cell_funding_pipeline/account.py
python3 -B "$d"/cell_funding_pipeline/test_reservation.py
python3 -B "$d"/confirmation_schedule/test_schedule.py
python3 -B "$d"/confirmation_native_schedule/verify.py
python3 -B "$d"/confirmation_native_schedule/test_verify.py
python3 -B "$d"/cell_shared_store/verify.py
python3 -B "$d"/cell_store_disk/verify.py
python3 -B "$d"/cell_service_payment/verify.py
python3 -B "$d"/cell_service_payment/test_verify.py
python3 -B "$d"/cell_domain_coverage/verify.py
python3 -B "$d"/cell_piece_sources/verify.py
python3 -B "$d"/cell_provider_terms/test_terms.py
python3 -B "$d"/cell_renewal_capital/verify.py
python3 -B "$d"/cell_renewal_capital/test_capital.py
python3 -B "$d"/cell_renewal_native/verify.py
python3 -B "$d"/cell_renewal_native/test_verify.py
python3 -B "$d"/cell_piece_cold/verify.py
python3 -B "$d"/model_chain_replay/verify.py
python3 -B "$d"/model_chain_replay/test_history.py
python3 -B "$d"/model_window_retention/verify.py
python3 -B "$d"/model_window_retention/test_retention.py
python3 -B "$d"/cell_v5_materialization/verify.py
python3 -B "$d"/model_mixed_load/verify.py
python3 -B "$d"/model_mixed_load/test_mixed.py
python3 -B "$d"/cell_window_selection/verify.py
python3 -B "$d"/business_liveness/test_bounds.py
python3 -B "$d"/business_liveness/verify.py
python3 -B "$d"/pool_service_shaping/test_shaping.py
python3 -B "$d"/pool_service_shaping/verify.py
python3 -B "$d"/history_prefetch/test_schedule.py
python3 -B "$d"/history_prefetch/verify.py
python3 -B "$d"/cell_window_authority/verify.py
python3 -B "$d"/cell_piece_scale/verify.py
python3 -B "$d"/cell_bep52_window/verify.py
python3 -B "$d"/model_transfer_panel/test_panel.py
python3 -B "$d"/model_transfer_panel/verify.py
python3 -B "$d"/model_invariant_edit/test_edit.py
python3 -B "$d"/model_invariant_edit/check.py
python3 -B "$d"/model_margin_edit/test_margin.py
python3 -B "$d"/model_margin_edit/review.py
python3 -B "$d"/model_joint_constraints/test_joint.py
python3 -B "$d"/model_joint_constraints/confirm.py
python3 -B "$d"/receiver_costs/test_costs.py
python3 -B "$d"/receiver_costs/verify.py
python3 -B "$d"/cell_joint_admission/audit.py --compare "$d"/cell_joint_admission/repeat
python3 -B "$d"/confirmation_work_windows/test_work.py
python3 -B "$d"/confirmation_work_windows/verify.py
python3 -B "$d"/legacy_commit_observation/test_observation.py
python3 -B "$d"/legacy_commit_observation/verify.py
python3 -B "$d"/confirmation_work_cost/test_paired.py
python3 -B "$d"/confirmation_work_cost/verify.py
python3 -B "$d"/credit_count_windows/test_bounds.py
python3 -B "$d"/credit_count_windows/evaluate.py
python3 -B "$d"/paired_receiver_barrier/test_pairs.py
python3 -B "$d"/paired_receiver_barrier/verify.py
python3 -B "$d"/cell_bep52_fanout/audit.py --brief
python3 -B "$d"/paired_reader_recovery/test_recovery.py
python3 -B "$d"/paired_reader_recovery/verify.py
python3 -B "$d"/cell_bep52_processes/audit.py --brief
python3 -B "$d"/source_review_scope/test_scope.py
python3 -B "$d"/reader_checkpoint/test_checkpoint.py
python3 -B "$d"/reader_checkpoint/audit.py
python3 -B "$d"/cell_bep52_resume/audit.py --brief
python3 -B "$d"/packet_relay_cost/test_relay.py
python3 -B "$d"/packet_relay_cost/verify.py
python3 -B "$d"/v10b_replay_scope/test_scope.py
python3 -B "$d"/v10b_replay_scope/packing.py
python3 -B "$d"/v10b_executor_scaling/test_scaling.py
python3 -B "$d"/v10b_executor_scaling/verify.py "$d"/v10b_executor_scaling/observations
python3 -B "$d"/v10b_executor_scaling/floor.py
python3 -B "$d"/cell_v10b_three_modes/audit.py
python3 -B "$d"/cell_v10b_three_modes/check_whole.py
python3 -B "$d"/m06_candidate_pairs/test_compare.py
python3 -B "$d"/m06_candidate_pairs/compare.py
python3 -B "$d"/confirmed_service_accounting/ledger.py
python3 -B "$d"/confirmed_service_accounting/test_accounting.py
python3 -B "$d"/confirmed_service_accounting/evidence.py
python3 -B "$d"/cell_v10b_dependency_delivery/check.py
python3 -B "$d"/packet_relay_timing/test_timing.py
python3 -B "$d"/packet_relay_timing/verify.py
python3 -B "$d"/v10b_state_root_cost/test_cost.py
python3 -B "$d"/v10b_state_root_cost/verify.py
python3 -B "$d"/v10b_state_root_cost/reuse.py
python3 -B "$d"/v10b_document_scope/test_scope.py
python3 -B "$d"/v10b_selector_readback/test_readback.py
python3 -B "$d"/v10b_selector_readback/readback.py
python3 -B "$d"/account_hint_conformance/test_fix.py
python3 -B "$d"/v10b_node_replay/test_replay.py
python3 -B "$d"/v10b_node_replay/verify.py
python3 -B "$d"/v10b_owner_reuse/test_owner.py
python3 -B "$d"/v10b_owner_reuse/verify.py
python3 -B "$d"/v10b_owner_reuse/shape.py
python3 -B "$d"/v10b_history_scaling/test_scaling.py
python3 -B "$d"/v10b_history_scaling/verify.py
python3 -B "$d"/v10b_packet_row_copy/test_rows.py
python3 -B "$d"/v10b_packet_row_copy/inventory.py
python3 -B "$d"/v10b_history_factorial/test_factorial.py
python3 -B "$d"/v10b_history_factorial/verify_raw.py "$d"/v10b_history_factorial/observations
python3 -B "$d"/v10b_history_factorial/effects.py
python3 -B "$d"/v10b_delta_stages/test_delta.py
python3 -B "$d"/v10b_delta_stages/summarize.py
python3 -B "$d"/cell_v10b_owner_batch/validate.py
python3 -B "$d"/cell_v10b_batch_lifecycle/verify.py
python3 -B "$d"/cell_v10b_version_migration/check.py
python3 -B "$d"/cell_v10b_sparse_updates/verify.py
python3 -B "$d"/cell_v10b_paced_updates/audit_pairs.py
python3 -B "$d"/cell_v10b_retained_shards/audit_shards.py
python3 -B "$d"/cell_v10b_shard_loopback/check_loop.py
python3 -B "$d"/cell_v10b_control_projection/check_projection.py
python3 -B "$d"/v10b_m16_training/verify.py
python3 -B "$d"/v10b_pooled_reuse/verify.py
python3 -B formal/throughput-v1/test_release_capacity.py
python3 -B formal/throughput-v1/test_release_admission.py
python3 -B "$d"/v10b_delta_layout/test_layout.py
python3 -B "$d"/v10b_delta_layout/verify_layout.py "$d"/v10b_delta_layout/observations
python3 -B "$d"/v10b_snapshot_signal/check.py
python3 -B "$d"/v10b_snapshot_signal/test_signal.py
python3 -B "$d"/cell_v10b_shard_accounts/verify_costs.py
python3 -B "$d"/v10b_m16_panels/verify.py
python3 -B "$d"/v10b_release_capacity/verify.py
python3 -B "$d"/v10b_release_capacity/test_controls.py
python3 -B "$d"/v10b_confirmation_overlap/verify_pairs.py "$d"/v10b_confirmation_overlap/observations
python3 -B "$d"/v10b_confirmation_overlap/test_overlap.py
python3 -B "$d"/cell_v10b_shard_term/check_term.py
python3 -B "$d"/v10b_clock_eligibility/test_clock.py
python3 -B "$d"/v10b_clock_eligibility/verify.py
python3 -B "$d"/cell_v10b_passive_replica/check_replica.py
python3 -B "$d"/v10b_original_cpu/test_cpu.py
python3 -B "$d"/v10b_original_cpu/verify.py
python3 -B "$d"/v10b_rolling_catchup/verify_stream.py "$d"/v10b_rolling_catchup/observations
python3 -B "$d"/v10b_rolling_catchup/service.py
python3 -B "$d"/v10b_rolling_catchup/test_stream.py
python3 -B "$d"/v10b_pq_contracts/test_scopes.py
python3 -B "$d"/v10b_pq_contracts/scopes.py
python3 -B "$d"/v10b_reserved_service/verify_reserved.py "$d"/v10b_reserved_service/observations
python3 -B "$d"/v10b_reserved_service/budget.py
python3 -B "$d"/v10b_reserved_service/test_reserved.py
python3 -B "$d"/v10b_workspace_cpu/test_workspace.py
python3 -B "$d"/v10b_workspace_cpu/replay.py
python3 -B "$d"/v10b_reserved_horizon/verify_horizon.py "$d"/v10b_reserved_horizon/observations
python3 -B "$d"/v10b_reserved_horizon/windows.py
python3 -B "$d"/v10b_reserved_horizon/test_horizon.py
python3 -B "$d"/v10b_reservation_margin/verify_margin.py "$d"/v10b_reservation_margin/observations
python3 -B "$d"/v10b_reservation_margin/sensitivity.py
python3 -B "$d"/v10b_reservation_margin/test_margin.py
python3 -B "$d"/cell_v10b_writer_reopen/audit.py
python3 -B "$d"/cell_v10b_writer_reopen/cost.py
python3 -B "$d"/cell_v10b_writer_reopen/wan_floor.py --illustrative-deadline-ms 110000
python3 -B "$d"/v10b_full_checkout/verify_checkout.py
python3 -B "$d"/v10b_cpu_quota/verify_limits.py
python3 -B "$d"/v10b_cpu_quota/test_limits.py
python3 -B "$d"/cell_v10b_inflight_accounting/verify.py
python3 -B "$d"/v10b_provider_interop/check_harnesses.py
python3 -B "$d"/v10b_provider_interop/test_harnesses.py
python3 -B "$d"/cell_v10b_catalog_handoff/check_catalog.py
python3 -B "$d"/cell_v10b_joint_handoff/check_joint.py
python3 -B "$d"/v10b_bootstrap_native/verify_native.py "$d"/v10b_bootstrap_native/observations
python3 -B "$d"/v10b_bootstrap_native/timing.py
python3 -B "$d"/v10b_bootstrap_native/test_native.py
python3 -B "$d"/v10b_bootstrap_service/bootstrap.py
python3 -B "$d"/v10b_bootstrap_service/test_bootstrap.py
python3 -B "$d"/v10b_growth_cold/verify.py
python3 -B "$d"/v10b_growth_cold/test_growth.py
python3 -B "$d"/v10b_history_roster/verify.py
python3 -B "$d"/v10b_receiver_pager/verify_pager.py "$d"/v10b_receiver_pager/observations
python3 -B "$d"/v10b_receiver_pager/analysis.py
python3 -B "$d"/v10b_receiver_pager/analysis.py --periods
python3 -B "$d"/v10b_receiver_pager/test_pager.py
python3 -B "$d"/cell_v10b_pre_copy/verify.py
python3 -B "$d"/cell_v10b_repair_close/verify.py
python3 -B "$d"/v10b_mldsa_identity/annotate.py
python3 -B "$d"/v10b_mldsa_identity/test_bind.py
python3 -B "$d"/v10b_named_authority/compare.py
python3 -B "$d"/v10b_named_authority/test_compare.py
python3 -B "$d"/v10b_record_handoff/test_handoff.py
python3 -B "$d"/cell_v10b_height_reads/verify.py
python3 -B "$d"/cell_v10b_cross_term/verify.py
python3 -B "$d"/v10b_packet_reuse/test_packet.py
python3 -B "$d"/v10b_quota_entry/test_cuts.py
python3 -B "$d"/cell_v10b_cross_policy/verify.py
python3 -B "$d"/v10b_account_cost_limits/test_cost.py
python3 -B "$d"/v10b_history_scope/test_scope.py
python3 -B "$d"/v10b_warm_entry/test_handover.py
python3 -B "$d"/cell_v10b_tail_exit/verify.py
python3 -B "$d"/v10b_dependency_walk/test_dependency.py
python3 -B "$d"/cell_v10b_history_scan/verify.py
python3 -B "$d"/v10b_quota_handoff/test_overlap.py
python3 -B "$d"/v10b_quota_handoff/test_entry.py
python3 -B "$d"/cell_v10b_striped_copy/verify.py
python3 -B "$d"/cell_v10b_branch_receipts/verify_branch.py
python3 -B "$d"/v10b_periodic_admission/test_period.py
python3 -B "$d"/v10b_live_leases/test_lease.py --smoke-only
python3 -B "$d"/v10b_live_leases/checkout_bound.py
python3 -B "$d"/cell_v10b_open_settlement/check_open.py
python3 -B "$d"/v10b_live_leases_tmpfs/verify_tmpfs.py
python3 -B "$d"/v10b_live_leases_tmpfs/test_tmpfs.py
python3 -B "$d"/v10b_retained_stream/test_joint.py
python3 -B "$d"/cell_v10b_recovery_equivalence/verify_eq.py
python3 -B "$d"/v10b_burst_envelope/test_switch.py
python3 -B "$d"/v10b_dependency_profile/test_profile.py
python3 -B "$d"/v10b_dependency_profile/cancel_probe.py
python3 -B "$d"/cell_v10b_active_accounting/check_active.py
python3 -B "$d"/cell_v10b_intent_pin/check_pin.py
python3 -B "$d"/v10b_capacity_service/test_budget.py
python3 -B "$d"/v10b_capacity_service/boundary.py
python3 -B "$d"/v10b_repeated_switch/test_repeated.py
python3 -B "$d"/v10b_sqlite_codegen/verify_refusals.py
python3 -B "$d"/v10b_sqlite_codegen/test_engine.py
python3 -B "$d"/cell_v10b_serial_plan/check_serial.py
python3 -B "$d"/v10b_pacer_delivery/test_pacer.py
python3 -B "$d"/cell_v10b_owner_session/check_session.py
python3 -B "$d"/v10b_tap21_sdk/test_sdk.py
python3 -B "$d"/cell_v10b_split_metadata/test_meta.py
python3 -B "$d"/cell_v10b_warm_successor/verify.py
python3 -B "$d"/v10b_parent_replay/test_walk.py
python3 -B "$d"/v10b_fixed_receipt_plan/test_plan.py
python3 -B "$d"/v10b_utility_controls/test_controls.py
python3 -B "$d"/cell_v10b_cache_capacity/verify.py
python3 -B "$d"/v10b_campaign_accounting/test_campaign.py
python3 -B "$d"/cell_v10b_rolling_capacity/verify.py
python3 -B "$d"/cell_v10b_manifest_lifecycle/test_lifecycle.py
python3 -B "$d"/v10b_routed_training/test_routing.py
python3 -B "$d"/v10b_reader_overlap/test_overlap.py
python3 -B "$d"/cell_v10b_sustainable_supply/verify.py
python3 -B "$d"/v10b_expert_coverage/test_coverage.py
python3 -B "$d"/cell_v10b_recovery_windows/verify.py
python3 -B "$d"/v10b_route_capacity/test_capacity.py
python3 -B "$d"/cell_v10b_recovery_io/verify.py
python3 -B "$d"/v10b_causal_file_routing/test_stream.py
python3 -B "$d"/cell_v10b_dynamic_reads/verify.py --all
python3 -B "$d"/cell_v10b_indexed_slices/verify.py
python3 -B "$d"/v10b_cumulative_single/test_service.py
python3 -B "$d"/v10b_cumulative_single/verify.py
python3 -B "$d"/v10b_timed_readers/test_delay.py
python3 -B "$d"/cell_v10b_pipe_handoff/verify.py
python3 -B "$d"/v10b_single_checkpoints/test_checkpoint.py
python3 -B "$d"/v10b_single_checkpoints/verify_cuts.py
python3 -B "$d"/v10b_pinned_delivery/test_retained.py
python3 -B "$d"/v10b_receipt_bandwidth/test_link.py
python3 -B "$d"/v10b_observer_clocks/test_fit.py
python3 -B "$d"/cell_v10b_contact_budget/verify.py
python3 -B "$d"/v10b_transfer_guard/test_guard.py
python3 -B "$d"/v10b_prefix_shift/test_prefix.py
python3 -B "$d"/cell_v10b_standby_cache/verify.py
python3 -B "$d"/v10b_change_demand/test_outcome.py
python3 -B "$d"/v10b_pilot_population/verify.py
python3 -B "$d"/cell_matrix_switch/verify.py --native tests/experiments/cell_matrix_switch/run-v10b.json
python3 -B "$d"/v10b_version_net/test_net.py
python3 -B "$d"/cell_matrix_controls/check.py
python3 -B "$d"/v10b_version_cost/test_cost.py
python3 -B "$d"/cell_matrix_relay/check.py
python3 -B "$d"/v10b_version_reader/test_reader.py
python3 -B "$d"/cell_matrix_phased/check.py
python3 -B "$d"/cell_matrix_clock_bounds/test_clocks.py
python3 -B "$d"/v10b_double_receipts/test_backlog.py
python3 -B "$d"/v10b_receiver_path/test_path.py
python3 -B "$d"/v10b_identity_ledger/test_ledger.py
python3 -B "$d"/v10b_reply_order/test_order.py
python3 -B "$d"/cell_matrix_two_of_three/check.py
python3 -B "$d"/v10b_wall_release/test_rate.py
python3 -B "$d"/v10b_confirmation_clocks/test_clocks.py
python3 -B "$d"/v10b_wall_confirmations/test_query.py
python3 -B "$d"/cell_matrix_generations/check.py
python3 -B "$d"/v11_qualification_reuse/test_reuse.py
python3 -B "$d"/cell_matrix_weight_profiles/check.py
python3 -B "$d"/v11_source_checkout/verify.py
python3 -B "$d"/v11_snapshot_observation/test_snapshot.py
python3 -B "$d"/cell_matrix_site_directory/check.py
python3 -B "$d"/cell_matrix_device_switch/test_verify.py
python3 -B "$d"/cell_matrix_probe_coverage/verify.py
python3 -B "$d"/v10b_growth_bounded_io/test_bounded.py
python3 -B "$d"/cell_directory_discovery/verify.py
python3 -B "$d"/v11_joint_service_lemma/test_cover.py
python3 -B "$d"/cell_matrix_mapped_device/validate.py
python3 -B "$d"/cell_matrix_mapped_device/test_timing.py
python3 -B "$d"/v10b_continuous_batches/test_routes.py
python3 -B "$d"/v10b_client_calendar/test_calendar.py
python3 -B "$d"/v10b_client_calendar/test_households.py
python3 -B "$d"/v10b_client_calendar/fixture_check.py
```

Separately, run `python3 -B tests/experiments/public_pq_records/observe.py`.
A completed diagnostic prints JSON and exits 1 with HOLD_NO_GO by design.
The V9 input revision is `800125f7ef772c33ad41270e190828332d40fea5`.
Use a separate checkout and pass its path to the successor checker's
`--root` argument. Consult that revision's original checks for qualification.

For a source-level V10b recheck, use the candidate as a separate clean
checkout. Give its absolute path to the replay scope checker and use
the per-experiment instructions for candidate-dependent checks.
The commands above
only reconstruct the retained observations and the finite controls.
