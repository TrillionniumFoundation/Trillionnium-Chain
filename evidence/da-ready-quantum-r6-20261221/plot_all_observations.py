"""All frozen observations; no native run, filtering or fitted trend."""
from pathlib import Path
import hashlib,json,statistics,sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
root,out=map(Path,sys.argv[1:3])
order=['A1','B1','B2','A2'];modes=['window_w64','parallel_1_w64','parallel_2_w64']
payloads=[8388608,33554432];rows={};identities=[]
for name in order:
 raw=(root/name/'native.stdout').read_bytes();items=[json.loads(x) for x in raw.decode().splitlines() if x.strip()]
 obs=[r['observation'] for r in items if r.get('event')=='observation']
 assert len(items)==42 and len(obs)==36
 keys={(r['payload_bytes'],r['mode'],r['source_budget_on'],r['repeat']) for r in obs}
 assert keys=={(p,m,b,i) for p in payloads for m in modes for b in [False,True] for i in range(3)}
 assert all(r['status']=='PASS_LOCAL_OBSERVATION' for r in obs)
 for r in obs:
  calculated=r['payload_bytes']*1e9/(2**20*r['complete_transfer_wall_ns'])
  assert abs(calculated-r['verified_goodput_mib_s'])<=1e-10*max(1,calculated)
 rows[name]=obs;identities.append({'cohort':name,'raw_sha256':hashlib.sha256(raw).hexdigest()})
batch=[r['ready_batch_publication'] for name in ['B1','B2'] for r in rows[name] if r['mode'].startswith('parallel_')]
batch_totals={'observations':len(batch),'chunks':sum(r['published_chunks'] for r in batch),'batches':sum(r['successful_batches'] for r in batch),'largest':max(r['largest_batch'] for r in batch)}
assert batch_totals=={'observations':48,'chunks':240,'batches':208,'largest':2}
a_batch=[r['ready_batch_publication'] for name in ['A1','A2'] for r in rows[name] if r['mode'].startswith('parallel_')]
a_totals={'chunks':sum(r['published_chunks'] for r in a_batch),'batches':sum(r['successful_batches'] for r in a_batch)}
assert a_totals=={'chunks':240,'batches':237}
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','font.family':'DejaVu Sans'})
fig,axes=plt.subplots(2,3,figsize=(12.8,7.5),sharey=True)
colors={False:'#a85c13',True:'#126d9e'};markers={False:'^',True:'o'}
upper=max(r['verified_goodput_mib_s'] for a in rows.values() for r in a)*1.1;summaries=[]
for pi,payload in enumerate(payloads):
 for mi,mode in enumerate(modes):
  ax=axes[pi,mi];ax.axvspan(.5,2.5,color='#edf3f6',zorder=0)
  for budget in [False,True]:
   medians=[]
   for x,name in enumerate(order):
    data=sorted((r for r in rows[name] if (r['payload_bytes'],r['mode'],r['source_budget_on'])==(payload,mode,budget)),key=lambda r:r['repeat'])
    values=[r['verified_goodput_mib_s'] for r in data];assert len(values)==3;medians.append(statistics.median(values))
    ax.scatter([x-.09,x,x+.09],values,c=colors[budget],marker=markers[budget],s=20,alpha=.42,zorder=2)
   ax.plot(range(4),medians,color=colors[budget],marker=markers[budget],linewidth=1.5,markersize=5,label='Budget '+('on' if budget else 'off'),zorder=3)
   summaries.append({'payload_bytes':payload,'mode':mode,'source_budget_on':budget,'medians':dict(zip(order,medians))})
  ax.set_title(f'{payload//(2**20)} MiB | '+['Window control','One peer','Two peers'][mi],loc='left',fontweight='bold',fontsize=11)
  ax.set_xticks(range(4),order);ax.set_xlim(-.3,3.3);ax.set_ylim(0,upper)
  ax.grid(axis='y',color='#dce1e4',linewidth=.6);ax.set_axisbelow(True)
  if mi==0:ax.set_ylabel('Verified goodput (MiB/s)')
  if pi==1:ax.set_xlabel('Chronological invocation')
handles,labels=axes[0,0].get_legend_handles_labels()
fig.legend(handles,labels,loc='upper right',bbox_to_anchor=(.985,.968),frameon=False,ncol=2)
fig.suptitle('R6 fixed service quantum on ext4: all 144 observations',x=.065,y=.975,ha='left',fontsize=17,fontweight='bold')
fig.text(.065,.918,'A = Q1; B = Q64. Same counting entry and binary. Lines join within-invocation medians.',fontsize=10)
fig.text(.065,.885,'Actual publication: Q1 240 chunks / 237 batches; Q64 240 chunks / 208 batches. Throughput remains mixed.',fontsize=10,color='#404b52')
fig.text(.065,.035,'Dots: all 3 observations per condition and invocation. Two complete invocations per arm; observations share source owners.\nWindow control is unchanged; Q bounds step calls per peer / round, not frames. Local TCP, synthetic tensor, warm/unspecified cache.',fontsize=9,color='#404b52')
fig.subplots_adjust(left=.065,right=.985,bottom=.15,top=.85,hspace=.35,wspace=.17)
out.parent.mkdir(parents=True,exist_ok=True);fig.savefig(out,dpi=200,facecolor='white');fig.savefig(out.with_suffix('.svg'),facecolor='white')
meta={'schema':'r6-complete-abba-figure-v1','observations':144,'discarded':0,'native_executions_added':0,'source_identities':identities,'batch_totals_B':batch_totals,'batch_totals_A':a_totals,'condition_summaries':summaries,'png_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
out.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
print(json.dumps({'png':str(out),'bytes':out.stat().st_size,'observations':144,'sha256':meta['png_sha256']}))
