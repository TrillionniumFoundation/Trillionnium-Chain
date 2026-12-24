from pathlib import Path
from hashlib import sha256
import csv,json,statistics,collections
f=Path('matched-three-arm.csv');rows=list(csv.reader(f.read_text().splitlines()));inputs=Path('matched-cost-input.raw').read_text().splitlines();n=len(inputs);assert len(rows)==6*n;assert {int(r[0]) for r in rows}==set(range(n));orders={'ABC','ACB','BAC','BCA','CAB','CBA'};by=collections.defaultdict(list)
for r in rows:
 assert len(r)==8 and r[1]==inputs[int(r[0])] and all(int(t)>0 for t in r[5:]);by[int(r[0])].append(r)
assert all(len(v)==6 and {r[3] for r in v}==orders and {int(r[2]) for r in v}==set(range(6)) for v in by.values())
assert set(collections.Counter(r[3] for r in rows).values())=={n}
def stats(subset,num,den):
 rs=sorted(int(r[num])/int(r[den]) for r in subset);return {'groups':len(rs),'numerator_faster_groups':sum(x<1 for x in rs),'nonfaster_groups':sum(x>=1 for x in rs),'ratio_median':statistics.median(rs),'ratio_min':min(rs),'ratio_max':max(rs),'ratio_p90':rs[(9*len(rs)-1)//10],'ratio_p95':rs[(95*len(rs)-1)//100],'total_cpu_numerator_ns':sum(int(r[num]) for r in subset),'total_cpu_denominator_ns':sum(int(r[den]) for r in subset)}
parts={'all':rows,'128':[r for r in rows if r[4]=='128'],'256':[r for r in rows if r[4]=='256']};parts.update({order:[r for r in rows if r[3]==order] for order in sorted(orders)})
comparisons={};pairs={'ln2_over_stock':(6,5),'combined_over_stock':(7,5),'combined_over_ln2':(7,6)}
for key,(num,den) in pairs.items():comparisons[key]={label:stats(subset,num,den) for label,subset in parts.items() if subset}
sha=lambda p:sha256(Path(p).read_bytes()).hexdigest();d={'schema':'trnm.bench-ln2-radix256-combined-three-arm-matched-cost.v1','scope':'isolated pinned E3 x64 BLOG, exact original 262 finite non-one sample; not BPRO or report','row_count':n,'matched_three_arm_groups':len(rows),'calls_each_arm':4*len(rows),'arm_identities':{'A_stock':sha('selfhost-stock.so'),'B_ln2_only':sha('selfhost-ln2-only.so'),'C_combined':sha('selfhost-candidate.so')},'all_six_order_permutations_each_case':True,'clock':'CLOCK_THREAD_CPUTIME_ID pinned permitted single CPU, one process, fresh backing per call, all six order permutations each row, four calls per arm','all_calls_complete_backing_equal':True,'comparisons':comparisons,'input_sha256':sha('matched-cost-input.raw'),'raw_sha256':sha(f),'source_sha256':sha('matched_three_arm.c'),'binary_sha256':sha('matched_three_arm'),'prior_full_combined_parity_sha256':sha('parity-result.json'),'whole_report_cost_closed':False,'production_activation':False};p=Path('matched-three-arm-result.json');p.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n');print({k:v['all'] for k,v in comparisons.items()});print('256 incremental',comparisons['combined_over_ln2']['256']);print('report',p.stat().st_size,sha(p))
