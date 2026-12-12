# Bounded public decoder runtime experiment

`llm_runtime_pilot.py` executes the author's frozen public
`HuggingFaceTB/SmolLM2-135M-Instruct` revision
`12fd25f77366fa6b3b4b768ec3050bf629380bac`. Its dependencies are isolated optional
experiment libraries; the native node does not import Torch or receive a second
training/state owner. The [public family](../config/pon/model-family-smollm2-135m-v1.json)
pins architecture, all seven source files, the derived float32 backbone and tokenizer
roots, ordinary q/v LoRA, four required controls and nonpositive-gain rejection.

The bounded runtime uses the existing
[material/ports contract](../formal/pon-nakamoto-v1/llm_adapter_contract.py) without
rewriting its network or parameter roots. A future native registration must bind its
own real network/parameters/genesis/family/plan to these explicit reference roots.
Ports validation, a runtime receipt and an artifact hash do not certify native
inference, independent custody, computational hardness or public reward authority.

The internal `decode_tokens(model, tokenizer, tokens, task_id, contract, cid,
plan, torch, device, artifact=None, role='current-backbone')` accepts one bounded
list of already fully encoded token IDs. It snapshots that list, validates the
original request domain and checks actual int64 input / finite FP32 logits with
exact batch, sequence and vocabulary shapes. It neither templates nor truncates
the input. The original `decode` wrapper still applies `prompt_tokens` once and
uses the same greedy loop, smallest-ID tie break, fixed count and decode flags.
Retain the `a4533609` check-to-copy race: an exact caller list grown after the
initial length check reached validation with 8192 copied IDs. Snapshotting now
copies at most the input cap plus one and rechecks that private snapshot before
validation or tensor construction; over-cap input is rejected, never truncated.
The family remains at input128/output16; callers must supply their actual full
context compilation, tokenizer and loaded-attempt binding. This extraction adds
no Hepta provider, held FinalUse permission, model result or I10 acceptance.

The existing pilot test entry imports the routing controls. Optional tiny CPU
tensor controls use `TRNM_ACTUAL_DECODER_TENSOR_TESTS=1 python -m unittest discover
-s scripts -p test_llm_runtime_decode.py -v`; without that explicit opt-in they
report NOT_RUN. They use constructed tensors, not pretrained model weights.
The actual tensor artifact-loader controls use the same opt-in:

```sh
TRNM_ACTUAL_DECODER_TENSOR_TESTS=1 python -m unittest discover \
  -s scripts -p test_llm_runtime_artifact_loading_torch.py -v
```

## Dependency lock and execution scope

The [CPU dependency lock](ci/model-runtime-cpu-requirements.txt) is shared by
the constructed-tensor controls and the separately admitted
[hosted-once pilot](ci/llm_hosted_once.py). The controls create their tiny weights
locally and do not fetch pretrained models. The hosted entry instead downloads
the seven fixed public files, including the pinned SmolLM2 pretrained weights,
after validating its existing one-shot registration. Offline library settings
do not disable that explicit material-preparation download.

Installing or updating the lock grants no trial allowance and does not reset a
published campaign. Its CPython3.12 Linux x64/ARM64 CPU wheels, complete hashed
dependency closure and original tensor-test opt-in remain required. Changed
dependency bytes need a fresh controlled runtime snapshot and actual normal
controls; historical receipts retain their original environment identities.

## Execution

The [snapshot/history continuation](../evidence/model-owner-completion-20261104/REPRODUCE.md)
retains two actual tiny-model counterexamples to the old base-loader identity
binding and their correction. The loader now captures the exact seven members
once for each actual load, consumes immutable config/tokenizer/BF16 bytes through
fixed classes, and verifies the loaded configuration and tokenizer state before
constructing the original contract. It does not reopen the directory through
automatic model, adapter or template discovery. Actual RoPE/RMS values enter the
architecture identity. The new helper belongs to every current direct or
transitive execution-source roster, including inherited, parent-step and Cell
handoff paths; old source profiles are not silently rebound.

Use a fresh output directory, one pre-created persistent trial authority outside
that directory, and retained exact `material-manifest.json` with the
seven pinned public files. The source hashes are checked against code constants,
including tokenizer/configuration bytes; a self-rehashed replacement is rejected.
No model code is downloaded/executed. Only safetensors are loaded,
`trust_remote_code=False`, and inference remains offline after preparation.

```sh
# Bootstrap this authority once. Recovery must open it, never initialize a replacement.
python scripts/llm_runtime_pilot.py trial-ledger-init \
  --ledger /isolated/evaluator/pilot.sqlite3 --max-attempts 1
# Pin the returned policy_id and checkpoint through the controlling owner.
python scripts/llm_runtime_pilot.py run --materials /isolated/materials \
  --output /isolated/runs/cpu-pilot-unique --backend cpu --threads 4 --steps 10 \
  --trial-ledger /isolated/evaluator/pilot.sqlite3 \
  --trial-policy "$pilot_policy" --trial-checkpoint "$pilot_checkpoint" \
  --trial-id "$pilot_attempt" --related-identity operator-affiliation-observation
python scripts/llm_runtime_pilot.py trial-ledger-inspect \
  --ledger /isolated/evaluator/pilot.sqlite3 --policy "$pilot_policy"
python -m unittest discover -s scripts -p test_llm_runtime_pilot.py -v
```

The policy/checkpoint/attempt values are 64 lowercase hex characters. The attempt
must be new; changing its output directory, candidate recipe, host or identity
annotation does not create another allowance. Bootstrap generates a distinct
authority identity, so a newly initialized database cannot satisfy an existing
policy pin. The owner must durably reserve before emitting the plan or starting
any child. Every returned phase observation, valid child cost receipt, frozen
artifact roster and terminal observation is retained in a serialized SQLite
transaction. A crash inside supervision can leave only the reservation or the
preceding phase, with the in-flight phase unknown. A crash or unknown COMMIT
acknowledgement leaves the debit in place. Readback reports pending work; it does
not authorize rerunning its effects. There is no refund,
reset or automatic pending-to-success operation.

Historical replay is separate from current effect admission. A changed live
family file or runner must not reinterpret an old terminal result or release its
allowance. The ledger retains known legacy rules and gives new reservations an
explicit versioned replay selector. Unknown historical formats/family digests
refuse. New phase, receipt, roster and completion writes still check the current
source; an old pending attempt can be aborted after an upgrade but cannot become
successful through that upgrade.

The cooperating campaign `model-owner-completion-20261104-once-v1` uses the
[hosted entry](ci/llm_hosted_once.py) to publish one immutable registration on the
dedicated execution branch `fix/chain-model-owner-hosted-once-20261105`.
This freezes the experiment while PR #688 continues to accept concurrent work;
its fixes and observations still integrate through that original Draft PR.
Create the execution branch at clean source S without an intent, then publish
its registration child I as a normal, non-created push. The offline
`register` command reads an already-created empty one-attempt authority and the
original material manifest; it embeds their exact bytes, complete policy,
checkpoint, original CPU/four-thread/ten-step strict-v1 plan and source closure.
The registration commit I has exactly one parent S and adds only that intent.
Publishing I spends the campaign opportunity, including setup failure, missing
artifacts, cancellation or an unknown model exit. It does not reset the SQLite
debit or authorize another identity, filename, database or workflow attempt.

This campaign is now spent. The [actual retained attempt](../evidence/model-owner-completion-20261104/hosted-run-41951536925/README.md)
published intent `6bdaf9598d72c118798eb51a03db2e1c0e7c8507` from frozen
source `f388f46d9df150a3599b9d961b48918b3ff1fb48`. Its first real pretrained
loader returned child outputs but strict-v1 supervision failed on a missing
RSS observation. The journal records spent 1 of 1 and aborted; the remaining
eleven phases never started. The later exit diagnostic does not fill that
sample. No retry, complete assessment or accepted no-update follows.

The [push-only workflow](../.github/workflows/pon-smollm-hosted-once.yml) validates
the event, first run attempt, full fetched heads/tags history, source bytes,
authority and plan before setup/download/model work. It uses the retained
31-distribution hash lock and seven pinned public files. The original supervisor
keeps every phase budget. The wrapper gives the pilot no separate subprocess
timeout that could kill its supervisor while leaving a model child alive; the
whole hosted job retains its 300-minute limit. Bounded allowlisted observations
are collected on success or failure, with weights and environments excluded.
An unobserved exit or hot database journal stays UNKNOWN and cannot be recovered
or refunded by collection. Git history and platform run numbers here are
cooperative controls: deleted unreachable history, pull-only refs, malicious
administrators and duplicate platform delivery are outside their guarantee.
They do not establish independent custody or hidden prospective evaluation.

Registered `run` uses the new `llm-runtime-registered-public-pilot-plan-v1`
namespace, binding the policy, attempt and changed runner-component hashes. The
old V1–V4 plan formats remain lower-level engineering inputs; `_child` and
`parent-step` are not a global evaluation admission service. The existing
public task bytes remain public. The immutable family allowance spans all
cooperating callers of this one authority, and allocates a fixed family-alpha
fraction across its maximum attempts and four comparisons. It does not compute
a significance test or prove that unregistered experiments are absent.

The checkpoint comparison detects an old database against a current retained
checkpoint. Restoring both database and its old local checkpoint is an explicit
successful replay counterexample. Independent monotonic checkpoint custody,
multi-host service semantics and verified related-identity enrollment remain
required for the production guarantee. An inspect result is a local observation,
not that independent trust root. Do not automatically replace an externally
retained checkpoint with the head returned by `trial-ledger-inspect`; the
controlling owner must reconcile it. A new trial ID does not resume a pending
trial. The bounded journal rejects changed schema,
triggers, nonregular/missing databases and inconsistent event chains. Logical
capacity is bounded; a storage-device failure can still prevent terminal append,
in which case the reserve remains spent and reconciliation is required.

The first actual CPU environment used Python 3.12.3, Torch 2.9.1+cpu,
Transformers 4.57.3, PEFT 0.18.0, safetensors 0.7.0, tokenizers 0.22.2,
NumPy 1.26.4 and accelerate 1.12.0. The retained wheel manifest hashes every wheel
and the installed lock records transitive versions. This is separate from the
native/formal qualification environment and does not inherit its qualification.

The experiment freezes public training/calibration/evaluation bytes, recipes,
source/family hashes and resource caps before candidate training. Loader pilots use
training fixtures. Actual candidate, immutable parent, fresh budget-matched LoRA,
budget-matched full tune and randomized rank-matched LoRA are then prepared.
All five distinct artifacts are frozen before calibration/evaluation decoding.
All three trained participants use the same steps and token/label schedule, common
wall/RSS caps and thread count; this does not assert equal actual consumption.
Missing controls, subprocess failure, time/RSS exhaustion, wrong material or replay
context cause explicit abort with no adoption/reward and retained partial records.

The V3 assessment rechecks all twelve monitored child returns and their
actual cost-event inventories. Missing required CPU/RSS, failed receipts, wrong
artifact/contract, duplicate/missing stages or unreaped children cause abort.
It also rejects contradictory child/stage/terminal CPU, RSS and wall values,
invalid per-role training receipts and unequal reported training counts. The
three trained roles must match the frozen steps and reported token counts; the
two untrained controls must report the exact zero-training shape. Finite loss
traces use exact decimal sign validation, including negative-underflow refusal.
V3 names this evidence as reported-count agreement and explicitly leaves actual
per-step token-schedule verification false. Legacy V2 terminal bytes retain their
original historical interpretation through the ledger's versioned reader.
Optional IO/accelerator timing remains null when unavailable. Sequential wall
and CPU totals have separate scopes, and RSS aggregates use maxima rather than
adding peaks. Positive output-byte gain does not establish net utility: the
current pilot lacks full release-composition metrics, independent future tasks,
tariffs/horizon, full lifecycle costs and the current-generation/FinalUse owner.
Its terminal decision is therefore `incomplete`, with `no_update`, `adoption`
and `reward` false. Before accepting its terminal observation, the ledger
reconstructs local costs from persisted phase/child records and recomputes the
assessment using caller-supplied public-runner scores. It does not independently
derive those scores from retained prediction bytes or prove task correctness.

The `loader-1thread` contract is bound to its own one-thread plan and can differ
from the four-thread reference contract. Both must retain the same frozen source
weight SHA, FP32 backbone root and strict integer parameter count. The reference
loader, all training phases and all evaluation phases must match the frozen
roster contract; train/evaluation artifacts must also match their frozen roles.

CPU FP32 eager forward and fixed-count greedy decoding check actual logits device,
dtype, finite values, token count and tokenizer output. There is no EOS early stop,
silent truncation, remote model code, quantization or TF32. Declared source BF16 and
derived FP32 tensor hashes are separate. Ordinary rank4/alpha8 adapters target q/v
in all 30 layers (230400 trainable parameters); immutable backbone hashes must stay
unchanged. Full-tune weights and all adapters are saved and reloaded into fresh
workers before scoring. Float adapter bytes do not prove functional equivalence.

The [2026-11-04 continuation record](../evidence/model-evaluation-owner-20261104/REPRODUCE.md)
keeps the new registered runner's full pretrained pilot at NOT_RUN with zero
allowances spent because the shared host lacked reliable memory/disk headroom.
It records the actual 12 loader and 10 decoder component passes, along with the
two failed exit-observation tests in the 349-test aggregate. Single targeted
passes do not erase that failed aggregate. The historical result below predates
this continuation and cannot qualify its new runner.

The first real short pilot completed 12 phases. Each trained role used 10 steps,
526 total tokens and 40 supervised tokens. Candidate, fresh LoRA and full tune each
scored 1/2 on calibration and evaluation; parent/random scored 0 under exact-byte
matching. The trained participants all answered `yes`, so this measures formatting
and a constant answer on a tiny balanced fixture, not improved general reasoning.
Gain over the strongest control was zero: no adoption or reward is supported.
All fixture tasks are public and controlled by one operator. Different byte IDs,
machines or timestamps do not establish independent future tasks.
The three-round engineering loop may use these or other frozen reproducible
public/previously seen tasks; training-side unfamiliarity is not a prerequisite.
Report the actual dataset results, parent lineage, controls and next-task use.
This scope does not claim future-task generalization or change reward admission.

## Measurement and retained limitations

Each phase has a fresh process, 50ms sampled RSS, exact owned-child Linux `wait4`
CPU, observer CPU and end-to-end phase wall time. A held `pidfd` binds termination
to that child. RSS reads use the kernel's own fdinfo PID namespace mapping and
verify the child PID, parent and namespace before and after observation; a local
numeric PID is not assumed to name the same process in the mounted `/proc` view.
The integrated default `strict-v1` keeps the existing held-pidfd reconciliation:
an unproved missing-RSS race may wait at most one 50ms sample for exact wait4.
A complete bounded owned-thread proof of irreversible PF_EXITING/no-mm cleanup
may wait only until the original absolute phase wall deadline. Neither route
produces an RSS sample, accepts pidfd readiness without exact wait4, renews the
deadline or bypasses terminal RSS/CPU/status checks. The explicit V2–V4 observers
retain their original 100ms limit and never fall through to this default path.
Historical source-specific missing-RSS failures remain FAIL.
Failed observations retain the exact read-boundary reason and a bounded post-gap
snapshot through the original held pidfd: leader state/RSS, group thread states
and identity continuity. The snapshots occur after the missing sample and cannot
replace it, establish memory bounds or turn a failed observation into success.
New missing-sample traces also retain the original status read's state, thread
count, timestamp and owned-observer precondition, plus whether classification was
attempted and its fixed rejection code. This adds no procfs reads or acceptance
authority. Historical samples without these fields retain an unknown initial state.
Exit-drain recheck failures additionally record only a closed set of fixed observer
refusal codes and valid OS error numbers from that exact exception. Unknown or
arbitrary messages are omitted; all such failures remain sticky. Earlier records
without the code retain an unknown specific recheck refusal.

Linux workers whose leader is already a zombie can still be running kernel exit
cleanup before the group becomes waitable. The explicit
`--exit-observation-profile linux-owned-exit-cleanup-v2` option freezes a fresh
`llm-runtime-public-pilot-plan-v2`, including both observer source hashes. During
the original missing-VmRSS sample it borrows the supervisor's original pidfd and
holds every task directory FD across two complete observations. Classification
requires a zombie leader, an unchanged complete task set and thread count, stable
identity/starttime, and all tasks `PF_EXITING`, non-`PF_KTHREAD`, with no observable
VmRSS and stat vsize/RSS fields zero. Malformed, missing or changed observations
reject. A trace dictionary or later diagnostic cannot authorize this branch.

The classified state permits at most 100ms from the original missing sample,
bounded by the original wall deadline, to obtain the exact terminal wait4 receipt.
Every intervening live poll rechecks the held directories and identities. Any
fault, task-set change, unknown wait or timeout is sticky, including a later zero
exit. Reservations and the original pidfd remain held through terminal cleanup;
valid waited peak RSS/CPU and the original RSS/wall caps still govern success.
No zero-RSS sample is inserted. Kernel exit can detach `current->mm` before its
final release, so this classification establishes neither physical page release
nor zero resource consumption. Historical failed observations retain their
original strict-v1 outcome. The unit fixtures and live-user-thread refusal test
qualify this boundary; they do not establish model efficacy.

The separate opt-in
`--exit-observation-profile linux-owned-exit-terminal-subset-v3` freezes
`llm-runtime-public-pilot-plan-v3`, binding the new observer, reused V2 parser/FD
owner and diagnostic source hashes. Strict-v1 remains the default; V2 retains
its unchanged complete-task-set rule. Parent-step requires the exact schema and
profile pairing and cannot infer V2 merely from an `exit_observation` member.

V3 first requires the complete initial V2 double frontier. Only afterward may
two complete stable frontiers show a strict subset of the previous task set.
The leader must remain, counts must match, and every remaining task must retain
its original FD identity/starttime, namespace, `PF_EXITING`, non-`PF_KTHREAD`,
absent VmRSS, zero stat vsize/RSS and current zombie state. Additions, reappearing
TIDs, running remaining tasks, inconsistent frontiers and unknown reads reject.
Every failure is sticky; an initially unknown task cannot become acceptable by
disappearing. All original task FDs, identities and reservations remain held.

Missing tasks are recorded as pending retirement, without claiming that their
memory was released or that they terminated. Only the same owned child's exact
terminal wait4 and valid CPU/peak-RSS receipt close that pending state. The
original 100ms deadline starts at the original missing sample, never at subset
discovery; the original wall/RSS caps still govern. No zero-RSS sample, later
diagnostic, cleanup-only wait or trace dictionary supplies acceptance authority.
New same-call refusal context is diagnostic only. A valid normal exit can still
fail if it cannot be observed within the unchanged deadline. Historical strict
and V2 failures retain their original outcomes; source/unit checks do not prove
a successful full model pilot, model improvement, native installation or the
three-round Hepta loop.

The first fixed-environment V3 real-model attempt on2026-10-22 failed in its
first loader despite exit code zero after loading and eight forward/decode
steps. An ENOENT made the same-call task frontier incomplete; the supervisor
retained `rss-exit-cleanup-observation-unavailable`. The last complete two-task
recheck was64.536ms from the original gap, refusal ended at66.641ms, and the
post-refusal diagnostic showed one task at67.581ms. None supplies the missing
stable subset or a timestamped timely terminal wait4. Raw evidence and the
earlier V2 failure remain unchanged. Training and adoption did not run. This
demonstrated blocker requires a reviewed observer change and a fresh frozen
attempt; it cannot be passed by retrying inside the original record.

The separate opt-in
`--exit-observation-profile linux-owned-exit-worker-pidfd-v4` freezes the distinct
`llm-runtime-public-pilot-plan-v4`. It binds the new worker observer and the
unchanged V2 parser/FD owner and diagnostics; it does not import the V3 observer.
CLI and parent-step dispatch require the exact schema/profile/source pairing.
Strict-v1 remains the default and the frozen V2/V3 predicates do not change.

V4 requires the full original V2 double frontier before acquiring a kernel
`PIDFD_THREAD` for every original nonleader, using the task's validated parent
PID-namespace coordinate. Each retained descriptor is bound to fdinfo Pid/NSpid,
the original held task directory, parent/group identity and starttime across
acquisition, then the complete V2 frontiers and bindings are checked again.
Any acquisition disappearance, unsupported API/flag or changed binding refuses;
there is no ordinary-pidfd fallback or later numeric-TID rebinding.

Only that previously bound worker descriptor's actual `POLLIN` event, optionally
with `POLLHUP`, can prove that original worker terminal. An absent directory or
ENOENT/ESRCH alone cannot. A mid-frontier worker read failure with this proof may
request two new complete remaining frontiers in the same call. Each recapture
must consume a newly proved original worker retirement, at most the original
worker count, within the unchanged deadline. Every remaining task must satisfy
the original predicates and, after a shrink, be Z in both status and stat.
The complete frontiers must agree on task names/counts and original starttimes;
this does not require every unrelated stat flag to remain identical.
Already observed malformed, live-memory, wrong-identity or unqualified fields
are sticky and cannot be erased by a later worker event. Additions, reappearance,
unproved count mismatches, missing terminal events and changed/closed FDs refuse.

The leader always needs its original proc observations and cannot disappear.
The [Linux v7.0 UAPI](https://github.com/torvalds/linux/blob/v7.0/include/uapi/linux/pidfd.h)
defines `PIDFD_THREAD` as `O_EXCL`; its
[poll implementation](https://github.com/torvalds/linux/blob/v7.0/fs/pidfs.c)
delays an early zombie leader while other threads remain. Controlled own-child
probes confirmed a worker event with held task-proc ENOENT while the group was
still live, and separately confirmed that delayed-leader limitation. No early
leader event is required or used. Probe harness failures and the failed general
leader-event expectation remain retained alongside the explicit negative case.
These are tiny-child capability observations, not full-model qualification.

All original task/thread FDs and bindings remain held, including kernel-reaped
workers whose fdinfo later reports `-1`; that marker never replaces their
original identity. Worker events create only pending group retirement. The
same owned child's exact terminal wait4 and valid CPU/peak-RSS receipt within
the original missing-sample 100ms and wall/RSS caps remain mandatory. No event
creates zero RSS or releases a resource reservation. Acquisition or recapture
crossing 100ms refuses. The V3 full-pilot failure above remains FAIL; the V4
component and its tests do not establish a successful new full model attempt,
training gain, installation or a completed three-round engineering loop.

Independent real-child review rejected the initial V4 candidate `3052245`:
it required a live group pidfd fdinfo identity after exact wait4 had reaped the
child, when the kernel reports Pid/NSpid as `-1`. That failed candidate and its
earlier fixture-only terminal coverage remain retained. The correction keeps
the original live-owner check for admission and every recheck. Only after the
supervisor's exact owned terminal wait4 and resource checks does a separate
method verify the original PID, FD signatures and owner token, without asking
for a now-erased live identity. No caller-provided terminal flag changes the
pre-reap checks. Actual own-child wait4 tests cover that transition and reject
wrong tokens and replaced FDs. Separate synthetic unknown/wrong-wait and missing
receipt cases remain refused before the terminal helper. This review repair
does not convert either model pilot failure or qualify a new full pilot.

The first frozen `1cabbb1` V4 real-model attempt on 2026-10-22 is FAIL. All
4,248 tracked Git blobs and the fixed environment/materials were verified before
execution and unchanged afterward. The first loader loaded the pretrained
model, completed eight forward/decode requests and exited zero, but its
supervisor refused `exit-worker-frontier-change`. Fourteen complete snapshots
preceded refusal; the last two-task snapshot completed at 77.997ms after the
original RSS gap. The original held worker pidfd's `POLLIN|POLLHUP` event was
observed at 82.285ms, while the same names capture reported Threads=2 and only
the leader. Refusal completed at 82.344ms. A later one-task/group-ready
diagnostic at 87.258ms supplies neither the missing same-call frontiers nor a
timestamped timely exact wait4. Cleanup resolved with valid waited resources,
but its exact wait4 time remains UNKNOWN. No pending shrink was accepted;
training, five-participant controls/evaluation, assessment, installation and
reward did not run.
The original bytes/hashes and FAIL outcome remain retained without retry.

The capture repair permits only discarding that incomplete count read: within
one `_names` call a strict subset retaining the leader must add a new original
worker's bound kernel terminal proof, and the stale count must exactly equal
the complete committed active-set size at call entry. It then requests the
existing bounded recapture, retaining the raw count/names and new proof as
diagnostic context. Success still requires two new complete matching remaining
frontiers in the same recheck call. A repeated proof, already retired worker,
unexplained/intermediate count, new task, leader loss or already observed illegal
status/stat remains a sticky refusal. For example, committed size=3, names=1,
count=2 is not inferred to be a valid intermediate set. At most the original
worker count can request recapture, and the original 100ms/wall/RSS and exact
owned wait4/resource requirements do not reset or change. The repair adds no
profile/schema and does not reinterpret `1cabbb1`; a new frozen real-model
execution still needs separate review and authorization.

The separately frozen `9d9b2ac` full attempt remains FAIL. Both actual loaders
passed; candidate training completed ten steps and saved the 933,544-byte LoRA
artifact before exiting zero. Its supervisor refused `exit-worker-deadline`:
the last complete frontier was at 97.655707ms and refusal at 100.772941ms from
the original missing-RSS status sample. All 24 complete frontiers had a zombie
leader and one running `PF_EXITING`, no-mm worker. That worker's thread pidfd
was not polled while present; readiness is UNKNOWN. The failed call's complete
frontier and cleanup's exact wait4 timestamp were not retained. Later four
control-training and five evaluation stages did not run. No inference about
timely wait4, installation or three-round completion follows from child exit0.

The M14 controlled spawn slice is an internal optional keyword on this existing
`supervise` owner, not a new CLI/profile or successful kernel-budget runtime.
`build_controlled_native()` explicitly builds the tracked C source using the
trusted local compiler; its actual output is copied to a write/grow/shrink/seal
sealed memfd before dlopen. No caller hash/path DTO selects an arbitrary shared
library. The capability binds the C, FFI, reused proc parser and runtime bytes;
the repository source guard independently checks every tracked byte, including
C. This is same-administrator toolchain/process scope, not hostile same-UID
Python code or operating-system isolation. No runtime compilation/fallback is
implicit in ordinary calls.

Acquisition requires a live user-service InvocationID, that exact service's
MainPID in its `supervisor` leaf, actual cgroup2 mount/held operation and ancestor
FD identities, unchanged paths/inodes and limits. The empty direct-child
operation has a finite 8GiB or 16GiB memory ceiling, 400% CPU, zero swap and
256 tasks; the finite unit envelope is 16GiB. Tighter ancestors, reused FDs,
same-name replacement, changed limits, changed sources and changed InvocationID
refuse. The native function runs inside the original Python process and creates
the actual child via `clone3(CLONE_INTO_CGROUP|CLONE_PIDFD)`. Its child executes
only async-safe setup, waits for the owner's membership gate and execs; no
Python child callback, external reaper or Popen fallback is permitted. Original
wall ceilings, RSS checks, all 100ms profiles and exact owned wait4 remain.
Only that owner's valid wait4 path may collect operation-empty/raw kernel
counters. Tests of native invalid-FD refusal and real wait4 composition with a
synthetic operation do not qualify actual native cgroup placement.

The same internal capability now has an explicit descriptor-only `close(owner)`.
It permits an unconsumed capability, or an actual nonzero native spawn return
with all original child handoff slots untouched. A pending signal on native
return establishes no no-child proof. Consumed capabilities with terminal or
outer reconciliation UNKNOWN refuse close and retain the same strong child
owner and descriptors, even if a caller supplies a successful receipt. One
fixed slot in each Native retains its open capability; no unbounded registry
is introduced. Native `close()` refuses an occupied slot. Closing an eligible
capability closes its original ancestor FDs and clears that slot; only then may
Native close its sealed memfd. This does not unload an executing shared library,
stop/delete a unit/cgroup, settle a grant or release reserved resources. Native
close-and-clear slots retain errno before returning to Python, so interruption
cannot leave a stale FD number to close a later descriptor. Close failures keep
the original owner reachable. Existing source preparation remains within the
trusted same-administrator scope, not a general hostile FD-table contract.
Independent review rejected initial close source `6e0e064b`: concurrent
acquisitions could overwrite its strong slot, and a close/acquire interleaving
could close a newly retained capability's memfd. Preserve both synthetic reds.
Native now belongs to its constructing process and concrete Python Thread
object for its entire lifetime. Foreign-thread/process operations refuse before
IO or slot/FD mutation; callers must keep that owner thread alive through close.
Review then rejected source `445fdda6`: an exception after Lock.acquire but before
its Python `acquired` assignment could permanently retain the busy lock. Preserve
that opcode fault injection; it does not measure real OS-signal frequency.
The controlled helper now requires CPython 3.12.3 and the exact C `_thread.RLock`
with native enter/exit/recursion-count methods. Each public lifecycle wrapper
directly enters that C lock with `with`, then requires recursion count one;
same-thread signal reentry is refused inside its own protected native-with block.
The owner check occurs before entry, so foreign callers never wait on the lock.
There is no generator/contextmanager acquisition wrapper or Python acquired flag.
Constructor failure cleanup uses the same already held lock. This uses the
reviewed [3.12.3 BEFORE_WITH path](https://github.com/python/cpython/blob/v3.12.3/Python/bytecodes.c#L2316)
and [native RLock implementation](https://github.com/python/cpython/blob/v3.12.3/Modules/_threadmodule.c#L356).
Other interpreters/versions, including 3.14, refuse before controlled source IO,
compiler invocation or memfd creation. The
[3.14 CALL boundary](https://github.com/python/cpython/blob/v3.14.4/Python/bytecodes.c#L3534)
does not supply this entry guarantee. Prior 3.14 test results retain their original
source scope; new controlled tests use the actual `/usr/bin/python3.12` 3.12.3,
not an assumed `python3` alias. Default supervision does not query this ABI.
Private locked helpers are implementation details, not cross-thread handoff or
outer reconciliation APIs. Arbitrary hostile tracing/monkeypatching, native
memory corruption and repeated asynchronous interruption are not general claims.

Two earlier, separately identified capability cohorts remain FAIL. The first
clone3 returned EACCES from the outside SSH scope. The second's delegated-service
primitive actually created a birth-bound child, verified pre-exec membership,
collected exact owned wait4 and removed its empty operation, but outer closure
failed because systemd's ControlGroup was already empty after its main exited.
This is not fixed by holding a directory FD or `RemainAfterExit=yes`: upstream
systemd255 [service.c](https://github.com/systemd/systemd/blob/db11bab38ccf1ed257f310d29070843d4c58ea01/src/core/service.c#L1263)
prunes on SERVICE_EXITED, and [unit.c](https://github.com/systemd/systemd/blob/db11bab38ccf1ed257f310d29070843d4c58ea01/src/core/unit.c#L2757)
prunes inactive units before resource logging. Its
[accounting getters](https://github.com/systemd/systemd/blob/db11bab38ccf1ed257f310d29070843d4c58ea01/src/core/cgroup.c#L4065)
can return cached memory/CPU values after raw files disappear. A finite manager
property or last sample therefore supplies no final raw-counter receipt.
The old cohort did not capture InvocationID, CPUUsageNSec, MemoryPeak or
TasksCurrent in its post-main properties; its failure remains unchanged. A
future external controller must bind the live original unit before main exit
and obtain authoritative final identity/empty/limits/counters before release.
Preheld FDs do not guarantee that observation beats manager pruning. No such
outer controller/settlement protocol is implemented by this close slice.
The fresh [host namespace preparation](llm_runtime_host_scope.py) uses the
original manager request for a scope S and a create-only delegate-owned H below
it. S -> H -> observer migration empties each parent before distributing domain
controllers. Only H receives the real depth2/descendants4 hard bound; the
manager's S topology files are not silently written or treated as bounded.
S/H are each capped at 17GiB/500%/272 tasks, with O1GiB/100%/16 and the original
U16GiB/400%/256 partition. C128MiB/100%/16 and A8GiB/300%/240 stay unchanged.
The original owner is retained before any request; ambiguous or failed requests
cannot retry, stop/delete the scope or close its owned FDs as a successful
retirement. This remains a trusted preparatory interface, without C birth,
whole-U terminal observation or money authority. The
[twenty-nine controls](test_llm_runtime_host_scope.py) retain all twenty-two preceding controls and exercise bounded real
transport and ordinary-FD/mock-manager layouts, including immutable retained-slot
comparison under controlled bookkeeping mutations. They do not establish native
scope admission.
A separate [exact378 native attempt](../evidence/pon-upgrade-implementation-20261018/native-rounds/host-namespace-pristine-failure-20261023/SCOPE.md)
failed `host-operation-not-pristine` and remains UNKNOWN. Its original
job/invocation/owner and stored groups/FDs were retained; neither the failing
role/counter nor resource return was proved. The diagnostic successor preserves
each original empty/zero condition and short-circuit read order, recording the
first returned role/field/raw without rereading. Its bounded error message marks
any raw truncation and includes the complete-value length/hash; the immutable
first-failure tuple keeps the full bounded raw. Actual exit status remains
UNKNOWN, planned exit is only intent, and no diagnostic test closes pristine or
authorizes reuse of the old cap/unit. A new native experiment requires separate
independent review and GO under the same PN4 plan.
The [exact-e6 first-read observation](../evidence/pon-upgrade-implementation-20261018/native-rounds/host-memcg-phase-boundary-20261023/SCOPE.md)
records U `memory.current=258048\n`, still UNKNOWN. Linux7 child-memcg statistics
can be charged to parent U when C/A directories are created. The byte
composition is unproved; these charges are not exempted or subtracted. The
original full-layout mode and seven pristine predicates remain intact.
The opt-in `prepare_fresh_host_leaf()` returns the same original owner;
`admit_fresh_leaf()` creates only S/H/observer/U and actually verifies fresh leaf
U. Its private fact is bound to that owner/source/generation/original identities,
not caller claims, and refuses copying/serialization. `consume_fresh_leaf(fact)`
rechecks once, returns None and retains the consumed fact; it creates no C/A or
authority. Unknown outcomes retain the original slots with no second admission.
Factory owner/generation faults close before effects; a cleanup fault returns the
same original cap through `KernelOwnedCloseRequired`. Seven added ordinary-file/
mock-manager controls are contract evidence only.
The next source-only phase is explicitly `prepare_fresh_child_groups()` on that
same cap after consumption, followed by `verify_child_preparation()`. It performs
real create-only C/A directory setup and exact original limits/readback, retaining
the same manager/native/FD owner. U current/peak include all C/A metadata and
must stay within16GiB, with zero swap/tasks/CPU usage/memory events. C/A alone
retain the original seven-zero checks. Success returns None, keeps `_ready=False`
and supplies no spawn/Qualified/KernelBudget fact; this is not the old production
adapter's absent controller-owner capability. Uncertain partial setup records
the first error and attempted role on the same cap, prohibits retry/close/removal
and retains every original held slot. Ordinary-file/mock-manager controls do not
prove native C/A preparation. Actual O->C->A parent wait4 binding and drain are
still required; the old service/current-controller constructor is incompatible
with this scope/O-in-observer layout and is not reused.
The existing PN4 plan owns the next C/A birth, authoritative exits, ordered
retirement and actual zero-charge/dying-free terminal requirements. They remain
OPEN. The original eight-second fact deadline is unchanged; blocking removal
cannot be presented as a hard eight-second return. A future asynchronous effect
slot must be singular, bounded and permanently retained by the original owner
on UNKNOWN, with no reentry/release/refund. This slice supplies no such primitive.
Pre-migration O memory stays charged to its original cgroup; the new ceilings
therefore do not bound all O RSS or settle its original host baseline.

Those facts neither qualify this new in-process source nor supply whole-unit
empty/inode reconciliation. `memory.peak/events` measure cgroup charge, not
physical RSS; shared-page ownership, escaping same-UID code, ancestor expenses,
unit stop authorization and whole-envelope closure remain unqualified. Every
explicit controlled spawn result therefore remains failed with outer
reconciliation UNKNOWN and reservation RETAINED; no grant/refund, unit deletion,
FinalUse, installation or I10 authority is supplied here. The root public 2GiB
profile is unchanged. Ordinary inherited-runtime/neural-read callers observed
at source `cc9b599` retain their existing supervise signature and do not supply
this live capability. Their source-specific campaign outcomes do not qualify
the new native path; this slice preserves the separate V2/V3/V4 dispatchers.

The explicit `_aggregate_operation` keyword adds only controlled aggregate
mechanics v2. It rejects simultaneous `_controlled_operation` and requires the
new private live type; the old capability cannot acquire another path to gain
this role. In a pre-existing stable delegated U, the external original owner is
MainPID in finite `controller`; a fresh manual `aggregate-<32hex>` leaf A holds
its birth-bound Python supervisor and all payload descendants, including model,
training and verification. The supervisor's own model wait4 owner is unchanged.
Both layers reuse the existing `_Wait4Child` and in-process C gate; there is no
relay reaper. No cgroup/unit is created, stopped or deleted by this module.

Acquisition reads the actual controller's finite memory/CPU/tasks limits and
binds the original InvocationID, mount, boot, source, ancestor FDs and names/inodes.
U stays exactly 16GiB/400%/256 tasks. Before group IO or registration, A memory
plus controller memory must fit 16GiB, while controller CPU/tasks must be positive
and strictly below U. A CPU quota/tasks are exactly U minus controller; all actual
fields must match. Thus a 16GiB A refuses, while e.g. an 8GiB A with a
128MiB/100%/16-task controller gets 300%/240 tasks and no subgroups. Source
`686442fc` omitted this partition and accepted overcommitted declared budgets;
preserve its ordinary-FD red, not its old headroom claim. V2 supplies no extra
capacity or admission grant. Controller budget fields select exact readback
predicates, not authority. All payload must use trusted
source inside A; same-UID escape or external-service delegation is not isolated.
The budget is privately copied before validation/IO, so later caller mutation
cannot reopen the partition (`2478cef6` ordinary-FD rejection failure retained).
U permits exactly its two leaf groups (depth1/descendants2); unexpected internal
participants or dying groups refuse, so a third allocation cannot reuse the
declared partition. No existing systemd parent is reconfigured by acquisition.

Only the original direct-owned supervisor's exact wait4 path can create the
private post-terminal fact: A must be empty, have no descendants/dying charge,
zero memory.current/swap.current, unchanged identity/limits, and readable raw
memory.peak/events/cpu.stat. Identity/limits and empty/zero charge are rechecked
after reading counters; two complete raw snapshots must match, without retry.
This is a raw post-terminal observation, not a claim
that asynchronous kernel accounting can never change or that charge equals RSS.
Nonzero charge, missing/malformed counters or identity/limits failure retain owner/FDs;
even a private fact leaves outer UNKNOWN and reservation RETAINED. The existing
Hepta kernel.operations Store/CPU destination, independent FinalUse and explicit
release protocol are still open. The versioned aggregate boundary is not the
old whole-unit contract; d50 remains FAIL. Ordinary-FD/synthetic counter tests
and tiny own-child handoff faults do not qualify valid cgroup placement or models.
Acquisition remains trusted preparation; these tests do not prove every async
exception boundary between `os.open` and Python owner-slot assignment leak-free.

The single actual tiny attempt `ea2434d5` failed during initial aggregate
acquisition with `aggregate-counter-format`, before runtime clone3, supervisor
or payload. Its exact offending filename/raw was not exported before the group
was stopped and collected, so that original input remains unknown. A later
read-only observation of existing 4060 groups separately found the legitimate
[`core_sched.force_idle_usec`](https://github.com/torvalds/linux/blob/v7.0/kernel/cgroup/rstat.c#L703)
CPU counter. The old `[a-z_]+` parser rejects those captured bytes. Only that exact
dotted key is added; duplicates, u64/field/read bounds and all original predicates
remain enforced. `AggregateCounterError.counter_diagnostic` is a read-only
property returning an immutable `(filename, raw, reason)` tuple from the first
already-read parse input, bounded by the existing 65536-character read limit.
Filenames distinguish `aggregate/` and `unit/`; the tuple contains no capability,
grant or release authority. It performs no reread, observation retry or file write.
Callers must serialize this tuple into their existing first-failure evidence;
exception text alone contains only the unchanged reason. If constructor cleanup
also fails, the existing `KernelOwnedCloseRequired` retains the same owner, with
the original parse diagnostic reachable through its exception `__context__`
chain; the cleanup exception and refusal must also remain recorded. Parser/ordinary-file
tests run without the native ABI gate; controlled owner/FD tests still require
actual CPython 3.12.3. This correction does not rerun the probe, identify its old
exact input, qualify models or change UNKNOWN/RETAINED.

The original wait4 owner's aggregate-only terminal error path now copies only
that existing validated immutable diagnostic tuple. Exact error/value types and
allowlists are bound before clone; no terminal-exception import, counter reread,
exception, traceback, capability or owner is retained as diagnostic data. The
original `kernel-terminal:<type>` failure is set first. Optional projection faults,
including MemoryError/KeyboardInterrupt, are isolated so the original pidfd-close
path still runs; they are reported as diagnostic projection unavailable. Only
present aggregate diagnostic data adds an output field. Default/legacy IO and
failure outcomes remain unchanged. Ordinary owned-pidfd tests establish this
cleanup boundary, not valid cgroup placement, zero charge, model use or release.
Prepared `7abd4172` remains NOT_RUN: its A participants still write ordinary log
and JSON files, including `supervisor.json.partial`, which can retain page-cache
charge. A finite evidence pipe is a separate pending source change; creating its
FDs in C would not establish that A-written buffer pages are charged only to C.

The private evidence-pipe ownership prelude adds two dedicated preallocated FD
slots after the original sixteen ancestor slots and one fixed strong pipe owner
on the same aggregate capability. The appended native pipe2 ABI writes both
nonblocking/CLOEXEC endpoints, original FIFO identities and setup status before
returning to Python; original C spawn/ACK/error functions are unchanged, while
the full C/native binary identity changes. The new module enters actual native
source binding and M14 inventory. Close first checks the original same-owner and
no-child/actual-native-refusal gates, then all live signatures and sticky slot
errno and O_ACCMODE direction before mutation. Partial closure or reused FDs retain the original owner.
`fileno()` checks the already-held count1 native guard without reentering it and
requires the original concrete child binding. A separate source-bound framing
prelude now accepts exactly three ordered tiny records: u32 little-endian length,
1..64KiB encoded body, 256KiB total, 4KiB input per call, one bounded partial
body and three fixed destinations. Duplicate JSON keys, nonfinite numbers,
unframed stderr, malformed/truncated/extra frames and invalid record schemas
fail sticky. Before serialization, a deterministic traversal also bounds the
whole envelope to64KiB using JSON punctuation/key/Unicode escape costs, at most
8192 nodes/16 levels and256-bit integers. Oversized string/key lengths refuse
before character iteration; no large-string encoding is used to test the
limit. Capture constructs private dict/list containers incrementally under one
shared total budget, without deepcopy or an eager items-list. Schema checks and
the serializer read only this captured graph; exact immutable leaves can be
shared. Original-input mutation after capture cannot enlarge serialized data.
Dict iteration changes fail closed; list growth/repeated aliases remain subject
to the same budget. This is a bounded captured record, not an atomic snapshot
of all concurrently changing caller fields or native authority. A legal60KiB
ASCII result remains supported. Its CPython3.12.3 writer
borrows nonblocking stdout1, validates
direction/FIFO identity, requires an absolute deadline at most8s ahead at
construction and never resets it within that writer or closes the borrowed
endpoint. The private tiny supervise path now binds this to its original8s
start/deadline, exact aggregate owner and same C log FD. C closes its original
write slot after adoption and drains at most4KiB per original loop pass. A's
exact borrowed-writer path keeps its original2s/64MiB budget and bypasses all
mkdir/open/save branches, including unsupported/failed/exception paths. Only
the original aggregate terminal_record, after exact owned wait4/identity, can
finish bounded EOF drain and native read-slot close before both raw snapshots.
Tiny terminal KI/MI and diagnostic faults cannot skip original pidfd closure;
unknown/partial IO remains retained, never a release. Old/default finish and IO
remain their own branch. This is tiny mechanics with synthetic birth/raw tests,
not valid placement, a budget grant or a general model/stdout exporter. Ordinary FIFO tests include Python fault
injection after native return, full16 ancestor plus2 FIFO slots, FD reuse,
partial-close errno, real SIGUSR1 lock reentry and invalid-cgroup refusal;
native-internal signal interruption is not established. Small ordinary child
controls test frame writing/backpressure and expired-deadline refusal without
any unit or valid group. These controls prove no charge
attribution/zero, and do not qualify a model, Store/FinalUse or resource release.

For tiny evidence only, the first live aggregate terminal transition can now
observe delayed kernel charge teardown until the already-configured original
absolute 8s deadline. It waits only for exact memory/swap charge-retained errors,
with at most 801 reconciliation attempts plus the unchanged final snapshot,
and sleeps of at most 10ms or the remaining time. All other
failures remain immediate and sticky. The original owner, held pidfd, exact
wait4, source/limits, empty/no-dying groups, zero memory/swap and equal complete
counter snapshots are still required before publishing a private fact, inside
that same deadline. The original blocking system-observation timeout and cleanup
can leave a failure tail beyond eight seconds; that cannot publish a timely fact.
No failed capability is retried, counter reset/reclaim or
limit change occurs, and non-tiny terminal paths do not wait. The retained
`83ca245b` failure is unchanged; later diagnostic zero is not its success receipt.
The 66 mandatory ordinary-owner controls in the existing cleanup CI establish
neither real aggregate acceptance nor outer reconciliation/refund/model results.

The ordinary merge with source `8caf5387` preserves its inherited runtime,
persistent neural-read worker and default reconciliation helpers, alongside the
explicit V2–V4 paths and controlled native owner. Reconciliation metadata names
the actual explicit profile. Existing campaign5 three-round observations and
its gen2/gen3 16/32, zero-changed-decision, Ineligible result retain their own
source scope; this merged source has no new model/cgroup/FinalUse qualification.

Independent review rejected the initial spawn slice `ce4ae661`: a pending
exception after native success could precede tuple/field handoff and strand its
gated child. Preserve that rejected source. The repair prebinds the original
Python owner, its native output slots and cleanup exception before clone; there
is no returned ownership tuple. Constructor and monitoring share owner cleanup.
Post-clone signals/allocation failures either use the same pidfd/exact wait4 or
throw the prebuilt exception retaining that owner and reservation. Native FD
close also clears its slot before Python can observe a pending signal, including
when the descriptor is immediately reused. Twenty-one synthetic-native-output
fault cases use real tiny owned children; persistent-allocation and reused-FD
cases test retained cleanup. They are not native cgroup or model acceptance.

`sampled_peak_rss_bytes` remains the direct-child sampling result.
`waited_child_peak_rss_bytes` separately records that exact child's Linux `wait4`
`ru_maxrss` in KiB times 1024. A quick exit can succeed without a sample only when
its exact terminal status and positive resource receipt are available. Wall and
RSS budgets are checked again at termination, including an exit-zero child that
exceeded RSS between samples. These high-water figures can include inherited
waited-descendant accounting; they are neither simultaneous process-tree RSS nor
a kernel hard memory limit. RSS maxima are not added. Child CPU is not obtained
by subtracting the caller's aggregate `RUSAGE_CHILDREN` observations.

Exit observation and resolved reaping are separate receipt fields. Only a valid
exact terminal wait, or held-pidfd exit readiness plus genuine `ECHILD`, resolves
cleanup. Cleanup-only `waitpid` cannot provide RSS or CPU success credit. Other
unresolved wait/signal faults retain a failed receipt and the owned handle in a
cleanup exception. A caller that exits instead of resolving this exception cannot
claim successful cleanup. Killed children may lack a complete stage event/CPU
receipt; this is an incomplete failure, never a fabricated zero-cost success.
Linux `read_bytes`/`write_bytes` are kernel IO accounting, not logical input sizes,
network bytes or total economic resource cost. Profiler FLOPs cover supported
operators only, not all training work. Bootstrap downloads/install and SSH/controller
work remain separate observations. No energy price or hardware-cost lower bound is
inferred from timings. Stage/phase walls overlap and must not be double counted.

The bounded supervisor requires Linux `wait4`, `pidfd_open`, `pidfd_send_signal`,
default `SIGCHLD` handling and exclusive ownership of this child's reaping.
Unsupported capabilities reject the run before spawn; concurrent external reapers
are outside this contract. A pidfd acquisition fault after spawn fails closed and
can leave explicitly unresolved cleanup. Process controls exercise the supported
owner and fault paths. Historical pilot receipts retain their original observation
scope and do not inherit this revised resource qualification. CUDA and
ROCm branches require the actual respective Torch runtime and actual GPU availability;
they reject silent CPU fallback. Their GPU-time/resource and numeric qualification
remain separate work. MPS additionally needs a macOS RSS/budget owner and actual
backend execution; the Linux supervisor is not a macOS qualification. A CPU profile
must not be registered as a GPU profile. All current runtime/native/independent/future/
reward acceptance flags stay false; ordinary successful phase execution is recorded
separately. Native adoption/consumer/outbox and independent evaluation remain their
existing owners' responsibility.

## Explicit parent material preflight

This entry currently reuses the Linux pilot utilities. Its checked-byte result
does not establish native Windows material loading or cross-platform installation.

After the existing native Cell release fetch has provided complete bytes, the
read-only parent preflight checks the original target contract, wrapped adapter
and actual safetensors against three independently retained identities:

```sh
python scripts/llm_parent_material.py \
  --contract /isolated/parent/target-contract.json \
  --adapter /isolated/parent/wrapped-adapter.json \
  --artifact /isolated/parent/artifact.safetensors \
  --expected-contract "$parent_contract_id" \
  --expected-adapter "$parent_adapter_id" \
  --expected-file-sha256 "$parent_file_sha256"
python -m unittest discover -s scripts -p test_llm_parent_material.py -v
```

The contract must preserve the pinned SmolLM2 FP32 backbone and tokenizer roots,
all 60 rank4 q/v insertion sites and the fixed ports. The bounded parser checks
all 120 F32 factor tensors, exact shapes and byte ranges, complete nonoverlapping
payload coverage, factor hashes and finite values using the existing adapter
contract. A self-rehashed file cannot replace the independently retained adapter
identity. The command writes no installation or CURRENT state, loads no remote
code and imports no optional model runtime. Its JSON result proves only the
supplied material preflight. It does not verify the unavailable full backbone
bytes, evaluation, adoption, lineage authorization, actual reload/inference or
three-round execution. The original single-round pilot and its five controls
retain their existing semantics; inheriting a trained parent requires a separately
qualified runtime integration and control plan.

## Native negative bridge input and public output

The [zero-gain bridge](../trillionnium/crates/trnm-pon-node/examples/llm_zero_gain_round.rs)
accepts `contract` only as the existing producer's 64-character lowercase hexadecimal
digest in both the evaluation roster and candidate metadata. The two parsed IDs must
match. Objects, arrays, missing/null values, numbers, booleans, non-hex text, uppercase,
wrong lengths and whitespace are rejected before creating the output directory or a
native owner. Input parsing and public projection failures report fixed error codes,
without serializing the rejected value.

The [public receipt allowlist](../trillionnium/crates/trnm-pon-node/examples/support/llm_public_report.rs)
names the scalar, digest and compiled-source-inventory fields in the existing binding
and summary schemas. Unknown members are omitted at every report level; objects in
scalar fields reject. Both stdout and `summary.json` use the same projected canonical
bytes, and `binding.json` passes through the same binding allowlist. Original roster,
assessment and metadata copies remain local evidence in a fresh mode-0700 directory
with mode-0600 files; these raw inputs are not public reports. The valid digest IDs,
receipt field names, consensus domains and zero-gain rejection rules are unchanged.

Run the fast input/output regressions with:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --example llm_zero_gain_round
```

The tests exercise both contract inputs, equal invalid objects, mismatched valid IDs,
malformed JSON, nested sensitive extra fields and non-scalar public fields. Synthetic
canaries and phase fixtures test the boundary; they do not establish real training,
independent evaluation, model quality, production readiness or CodeQL gate acceptance.

Primary materials: [frozen author repository](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct/tree/12fd25f77366fa6b3b4b768ec3050bf629380bac),
[PyTorch version installers](https://pytorch.org/get-started/previous-versions/),
[PEFT LoRA](https://huggingface.co/docs/peft/main/package_reference/lora),
[Ryzen ROCm matrix](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/native_linux/native_linux_compatibility.html).
