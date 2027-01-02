# Sparse direct probability field v2: implementation wire
Status: source contract; no scientific import, call, test or first run.
This new namespace leaves every frozen dense-v1 byte unchanged.
The earlier design is retained as history. This contract fixes the two review items:
the two-state paper fixture uses L=17; solver_plan.log_terms is explicitly 32.

## 1. Exact identities
namespace: direct_probability_sparse_v2
family: fixed-encoder-rbf-sparse-probability-neumann-v2
numeric_profile: exact-rational-neumann-vocabulary-scaled-grid-v2
schema task: hepta.direct-probability-field.sparse-task.v2
schema dataset: hepta.direct-probability-field.sparse-dataset.v2
schema candidate: hepta.direct-probability-field.sparse-candidate.v2
schema vocabulary: hepta.direct-probability-field.vocabulary.v2
representation: canonical-derived-rational-log-mass-heat-t0-sparse-support-v2
group_order: first-positive-occurrence-exact-rational-v1

## 2. Bytes and scalar grammar
Every public input is actual immutable UTF-8 bytes, not a caller-supplied digest.
SHA256 binds the complete original bytes, including insignificant whitespace.
JSON has closed keys, no duplicate keys, no floats/nonfinite constants, depth <=24.
Small JSON integers are exact integers, never bool; their textual length <=16.
Large integers are canonical signed decimal strings: no plus, leading zero or -0.
Rational values are exactly {"n":decimal_string,"d":positive_decimal_string},
reduced and with zero encoded 0/1.
operation_id, example.id and query_id match [A-Za-z0-9_.:-]{1,64}.
All digest strings are lowercase [0-9a-f]{64}.
Raw example IDs are unique. Identical token byte strings at different IDs are allowed.

## 3. Caps and accounting
raw rows <=128; positive distinct states N<=16; state dimension 1..8.
2<=V<=50304; positive-label support 1<=C<=min(V,32).
Input integer/rational bits are task.limits.input_bits, in 8..256.
Saved/derived artifact integers and rationals <=8192 bits.
temporary_bits in 512..65536; work_units in 1..20000000.
task <=65536 bytes; dataset/candidate <=limits.document_bytes<=262144.
limits.document_bytes is in 1024..262144.
Vocabulary has a separate fixed 4194304-byte cap and separate codec work=20000000.
Other codec budgets use temporary_bits=65536, work=2000000.
Numeric work, ordinary codec work and vocabulary codec work are separately reported.
A bound may reject a maximum shape; the caps do not promise simultaneous attainability.
No adaptive precision, retries, unbounded inversion, float/libm or scientific pre-run.
Budget refusals preserve attempted/admitted/computed/returned/refused accounting.
These categories are not CPU instructions, native execution or economic eligibility.

## 4. Task and dataset
Task keys:
schema,kind,family,numeric_profile,operation_id,dataset_sha256,encoder_sha256,
vocabulary_manifest_sha256,state_dim,vocabulary_size,delta,epsilon,physics,
solver_plan,limits.
kind is FieldSolve. delta and epsilon are strictly positive rational values.
physics keys are ell,sigma,T,nu: all strictly positive rational values.
limits keys are input_bits,temporary_bits,work_units,document_bytes.
solver_plan keys are tau,t,k,exp_bits,gate_bits,readout_scale_bits,
neumann_order,log_terms.
tau,t are strictly positive dyadic rationals.
k is 0..256; exp_bits/gate_bits are 1..128;
readout_scale_bits p is 1..53; neumann_order L is 0..128.
log_terms is the integer 32, not an optional default.
Dataset keys: schema,encoder_sha256,vocabulary_manifest_sha256,state_dim,
vocabulary_size,examples.
Each example has exactly id,x,label,weight.
x is a d-element rational list; label is a full integer ID in 0..V-1.
weight is a nonnegative canonical integer string.
All zero-weight examples are validated and charged but do not expand support or states.
Zero total weight is rejected. State equality is exact rational equality.
Groups follow first positive occurrence; active label IDs are increasing full IDs.

## 5. Vocabulary source
Vocabulary keys: schema,encoder_sha256,vocabulary_size,entries.
entries is a V-element list in exact order IDs 0..V-1.
Each entry has id,token_bytes_base64,role only.
role is ordinary or special. base64 is canonical ASCII, <=4096 characters.
The complete actual mapping is parsed, re-encoded for canonical-base64 checking,
identity-bound, and charged; it is not replaced by only C active IDs.
token_mapping_bytes_verified means byte/coverage checks only.
tokenizer_behavior_authenticated and encoder_semantics_authenticated remain false.
The numeric model does not assert that the supplied encoder performs any particular
tokenization or that a label's declared bytes are externally authoritative.

## 6. Targets, grid and finite plan
delta is dyadic and V*delta<1.
tau<=min(1/2,epsilon/4).
m=tau*(1/V-delta)>0; t<=min(m/2,delta*epsilon/2).
QB=V*2^p. Let d_delta,d_tau be exact denominator exponents;
p>=d_delta+d_tau is required and actual QB*delta and QB*beta must be integers.
beta=(1-tau)*delta+tau/V; z0=QB*beta. 1/QB<=t/3.
2*tau+t/delta<=epsilon is retained as a sufficient planning bound.
For each state, full-V floor KKT target is p*=max(delta,q/lambda).
Zero-frequency coordinates contribute their number to the full-V floor constraint.
Active smoothed target is (1-tau)*p*+tau/V; every inactive target is beta.
Qt is the LCM of all reduced active target denominators, also beta's denominator
once when C<V; when C=V no nonexistent inactive column is added.
N=1 requires k=L=0 and scale a=1, separation_squared=null.
N>1 requires k>=1, a=k/Delta_squared, Delta_squared=min pairwise distance squared.
Let h=max active target column span, barM=(N-1)/2^k,
barM<=min(1/7,m/(2*h+m)), eta0=2*barM/(1+barM), g0=1-eta0.
zeta=2^-exp_bits; e_suff=(N-1)*zeta+N/2^gate_bits.
Require e_suff<=min(g0/2,g0*t/6,1/12).
Require 3^(L+1)>=3/t. The paper two-state fixture now fixes L=17, not 4.
Gate construction uses midpoint exp intervals with exact diagonal exp(0)=1.
Actual A/Qg is row stochastic and Qg=2^gate_bits.
The fixed signed recurrence uses only C columns; F=Qg*I-A:
U0=Cq; U[l+1]=Qg^(l+1)*Cq+F*U[l].
The kernel checks ||F||_infinity/Qg<=1/3 and preserves the exact active row mass.
No inverse or residual-dependent loop termination is permitted.
Active LR floors QB*U/D then distributes the missing active mass by decreasing
fractional remainder, full token ID ascending on ties; inactive z0 is exact.
This equals full-V LR on this QB, without allocating V target columns.

## 7. Candidate bytes
Keys, and only these keys:
schema,family,numeric_profile,task_sha256,dataset_sha256,encoder_sha256,
vocabulary_manifest_sha256,state_dim,vocabulary_size,delta,epsilon,physics,
solver_plan,group_order,states,group_weights,raw_to_group,scale,separation_squared,
active_label_ids,inactive_count,target_denominator,active_target_numerators,
inactive_target_numerator,gate_numerators,readout_denominator,
inactive_readout_numerator,active_readout_numerators,representation.
task/data/vocabulary/encoder bind the actual originals.
physics/solver_plan/delta/epsilon are the same parsed exact values as the task.
states is N*d rational lists; group_weights are positive decimal strings.
raw_to_group is a raw-row-length list of group index, or null for zero weight.
scale is a rational; separation_squared is a positive rational or null for N=1.
active_label_ids is increasing complete support; inactive_count=V-C.
Qt, Cq, A, QB, z0 and Z are canonical integer strings.
Cq and Z are N*C; A is N*N.
inactive_target_numerator=Qt*beta if C<V, else null.
inactive_readout_numerator is always z0, even when C=V (then it is not a class).
All actual readout rows satisfy sum(active Z)+(V-C)*z0=QB and every entry>=QB*delta.
a and canonical derived centers/log-masses are rationally defined, not rounded
positive rational masses. c_j=2*a*w0*xi_j,
log_mass_j=(2*a*a*w0-a)*||xi_j||^2, w0=ell^2+sigma^2*T.
The latter are canonical derived values, not claimed as extra saved fields.

## 8. Independent acceptance
Reader reconstructs original support, collision counts, KKT and Qt independently.
It does not call producer KKT/Neumann or trust reported cost/errors.
Actual A entries are independently checked against strict original Gaussian intervals.
For row i let e_i be a proved L1 error of A_i/Qg relative to ideal normalized gates.
For each observed label v, compute actual saved-column span s_v from Z/QB and
l_iv=max(delta, (A*Z)iv/(Qg*QB)-e_i*s_v/2).
l_iv is a lower bound on the actual ideal-Gaussian model's probability.
Using fixed exact log_terms=32, bound the signed log(p*_iv/l_iv), including negative
terms, weight by original integer label counts and divide by global W exactly once.
Only risk_upper<=epsilon gives accepted; otherwise return inconclusive.
Failure to resolve an interval is not acceptance; malformed/identity/budget errors raise.
The log arithmetic uses frozen exact atanh/power-two code and fixed temporary_bits.
An 8192-bit artifact can cause a 65536-bit log temporary refusal: preserve it, never
silently change log_terms, numeric precision, budget or the original task.
Reader may separately report Qt*A*Z-Qg*QB*Cq and source/representation checks.
A mathematical result does not authenticate generation history, disk consumption,
payments, useful adoption, native PoN or consensus weight.

## 9. Public entries and queries
produce_sparse_field_bytes(task_bytes,dataset_bytes,vocabulary_bytes)
verify_sparse_field_bytes(task_bytes,dataset_bytes,vocabulary_bytes,candidate_bytes,*,budget=None)
prepare_sparse_field_bytes(task_bytes,dataset_bytes,vocabulary_bytes,candidate_bytes,*,budget=None)
query_sparse_field_bytes(prepared,query_bytes,*,budget=None)
Producer returns candidate_bytes and actual execution report; no fake reader acceptance.
Reader returns accepted/inconclusive and separate accounting, or classified refusal.
Load calls reader on actual originals then freezes a tuple/Fraction/bytes context.
Any subsequent parsing needed by load is also charged. No cross-request global cache.
query schema: hepta.direct-probability-field.sparse-query.v2.
query profile: exact-rational-shifted-exp-sparse-query-v2.
query keys: schema,numeric_profile,query_id,task_sha256,dataset_sha256,candidate_sha256,
encoder_sha256,vocabulary_manifest_sha256,t,x,request,precision,limits.
t must be 0/1. x is d exact rational values.
request keys: kind,token_id. kind is token_probability,active_probabilities or argmax.
Only token_probability has an integer token_id; the other requests require null.
precision keys: exp_bits,gate_bits, each 1..128.
limits keys and ranges match the task; query bytes<=65536 and output<=document_bytes.
At t=0 subtract the minimum a*||x-xi||^2 before strict exp evaluation.
Actual LR gate times saved Z gives actual rational output; proved source L1 times
saved column span/2 gives outward ideal probability bounds.
An inactive token has exact constant probability beta.
Because max_active P >= [1-(V-C)beta]/C > beta, inactive classes cannot be argmax.
This excludes inactive classes after validating the complete mass identity; it does
not resolve ties or overlapping intervals within the active support.
No full V-vector export, full-time solution trajectory or new encoder is implemented.
