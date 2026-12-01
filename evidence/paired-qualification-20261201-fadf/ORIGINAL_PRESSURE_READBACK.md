# Original confirmation failure: reproducible narrow readback

This is a diagnostic continuation of the negative observation retained in commit
`5e46d72b33532aada6623ab522f4d270c3c5082e`. It does not change the native source,
original gate, resource policy or qualification result. It runs no new native
benchmark. `CONFIRMATION_TARGET` remains unsatisfied.

## Exact input and reproduction

The input is the complete `FROM_ZERO_X64_ad2732.zip` already retained beside this
file. It is original GitHub artifact **15454121615**, run **46576584061**, job
**142400472018**, from source
`ad2732aac49280915bf4745cf0b392c1682d77a6`, tree
`8039b13098f3ae31446b95df487b328d466d63f1`.

Its SHA-256 is
`b93a8108f132c9fac302ded32ebf9b11e9f694615c49ac7ffbbd7f80b4055c31`.

```sh
python3 evidence/paired-qualification-20261201-fadf/reduce_original_pressure.py \
  evidence/paired-qualification-20261201-fadf/FROM_ZERO_X64_ad2732.zip
```

The reducer verifies the exact archive digest, unique ZIP member names, both
original source identities, the retained host outcomes, observation coverage and
the failure type. It reconciles grouped mutation counts and CPU with the original
service counters. It does not extract or execute the retained ELF. A zero exit
means this readback completed; `original_confirmation_qualified` stays `false`.
The resulting JSON and a real CLI tampered-input control are retained separately.

## The first business failure

The systemd unit ran. The native child returned 1, and both recorded host error
lists were empty. All five named libtest executions passed. The subsequent
original confirmation validator rejected `CONFIRMATION_TARGET`; passing named
tests therefore did not establish the business acceptance condition.

| Retained observation | Attack-free baseline | Sixteen-worker pressure |
| --- | ---: | ---: |
| Successful honest submissions | 7 | 7 |
| Last honest submission ended, from traffic epoch | 145,223,714 ns | 1,275,094,311 ns |
| Successful History network calls | 7 | 2 |
| Accepted independent replay pages | 7 | 1 |
| Transactions confirmed within original window | 1 | 0 |
| Confirmation latency from business start | 2,860,813,096 ns | none |
| Original invariant target | true | true |
| Original finite business target | true | false |

The pressure run's first page started replay at 1,281,995,045 ns and finished at
2,679,668,964 ns. Its second page arrived successfully over the network at
2,779,751,862 ns, started replay at 2,779,773,074 ns, and returned
`PUBLIC_REQUEST_DEADLINE` at 4,078,621,125 ns. This is the original absolute
four-second window; the later return does not create post-window confirmation
credit. The independent receiver retained a valid honest prefix and accepted no
attack, but it did not finish the required six depth/work confirmations in time.

## Repeated requests already use the W1 rejection cache

The retained receiver made 479 mutation CPU reservations. One request was
cancelled before its completed W1 cache observation. Of the 478 completed W1
calls, **455 returned an exact cached refusal**, and **23 started the native
verifier**. Those 23 comprise the 16 distinct hostile bodies' first attempts and
the seven honest packets. All 16 hostile facts were retained. No cache lookup
contention or poison was observed.

| Mutation group | Requests | Distinct request bodies | Dispatch thread CPU | Nested W1 thread CPU |
| --- | ---: | ---: | ---: | ---: |
| Exact cached refusal | 455 | 16 | 195,042,381 ns | 24,601,849 ns |
| Native verifier started | 23 | 23 | 65,652,768 ns | 29,545,596 ns |
| Without completed cache observation | 1 | 1 | 346,054 ns | no W1 start |
| Reconciled receiver totals | 479 | overlapping groups | 261,041,203 ns | 54,147,445 ns |

The 455 cached refusals still have observed decode, current-context, body-decode
and response phases. Their named phase CPU includes 40,208,223 ns for packet
decode, 63,211,436 ns for context, 36,471,112 ns for body decode and
17,192,417 ns for response encoding. These are descriptive intervals in the
retained receiver trace, not an estimate of removable work or a proposed change
to refusal order. The 4,302 queue backpressure events also count retries, not
distinct queued requests; 356 tasks were eventually enqueued after backpressure.

Repeated full W1 mathematics is consequently an inaccurate diagnosis for these
455 requests. Reducing the remaining repeated request costs requires a separate
semantic argument and original-gate execution. Existing candidates #956, #970
and #1032 already address related early backpressure, hint lifetime or cookie
costs on their own source stacks; this readback neither duplicates those patches
nor asserts that they are integrated or qualify the current gate.

## Independent verifier and CPU scope

Each retained independent W1 page has 1,099 fresh Host checkpoint calls attributed
to its work phase. The reducer retains their calls, CPU and wall intervals and
the corresponding native packet phase observations. Both pressure pages reached
those checkpoints, including the page that later exceeded the deadline.

The current implementation in `ingress/history_import.rs` already removed an
adjacent duplicate Host read. Every native progress boundary still invokes
`history_checkpoint`, and refill waits preserve the original fresh resource and
absolute deadline checks. `host_kernel_parent.rs` already uses stack buffers,
complete EOF reads and freshly opened directory-relative resource descriptors.
This investigation found no justified deletion of those checks.

Host intervals are nested and sum the CPU of their actual invoking threads;
native phase CPU covers the importing thread and excludes scoped worker CPU.
W1 CPU is nested inside dispatch CPU. Caller CPU is nested inside joined attacker
thread CPU. These columns must not be added to their containing intervals, and
the Host/phase ratio is not an optimization savings estimate. No causal speedup,
all-worker CPU total, physical-network byte count, cross-user fairness or WAN
acceptance follows from this single-host observation.

The remaining concrete gate is still a successful original four-second,
six-confirmation pressure run under the same 0.25-core Host parent, with the
independent verifier and all original refusal controls preserved. This diagnostic
commit changes none of those conditions and grants no activation or reward.
