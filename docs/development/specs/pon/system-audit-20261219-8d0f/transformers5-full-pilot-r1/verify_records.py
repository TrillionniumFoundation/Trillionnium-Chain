import base64,hashlib,json,sys,tarfile
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
if sys.flags.optimize:raise SystemExit('optimized mode forbidden')
def require(ok,why):
 if not ok:raise ValueError(why)
def digest(b):return hashlib.sha256(b).hexdigest()
root=Path(sys.argv[1] if len(sys.argv)>1 else '.')
provenance=json.loads((root/'provenance.json').read_bytes())
archive=root/'original-records.tar.xz'
raw=archive.read_bytes()
require(len(raw)==provenance['public_archive']['bytes'] and digest(raw)==provenance['public_archive']['sha256'],'archive identity')
require(len(raw)<=1048576,'bounded compressed archive')
manifest_raw=(root/'REPRESENTATION_MANIFEST.json').read_bytes()
require(digest(manifest_raw)==provenance['public_representation_manifest_sha256'],'manifest identity')
manifest=json.loads(manifest_raw)
expected={x['path']:x for x in manifest['members']}
require(len(expected)==len(manifest['members'])==101,'original member roster')
values={}
with tarfile.open(archive,'r:xz') as tar:
 members=tar.getmembers()
 require(len(members)==102 and len({m.name for m in members})==102,'public member roster')
 require(sum(m.size for m in members)<=4*1024**2,'bounded member payload')
 for m in members:
  require(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts,'regular relative member')
  data=tar.extractfile(m).read()
  require(len(data)==m.size,'member size')
  if m.name=='REPRESENTATION_MANIFEST.json':
   require(data==manifest_raw,'embedded manifest')
  else:
   require(m.name in expected,'unexpected member')
   row=expected[m.name]
   require(len(data)==row['public_bytes'] and digest(data)==row['public_sha256'],'member identity:'+m.name)
   values[m.name]=data
require(set(values)==set(expected),'complete public roster')
read=lambda name:json.loads(values['execution/'+name])
result=read('result.json');assessment=read('run/assessment.json');plan=read('run/experiment-plan.json')
phases=read('run/phase-outcomes.json');ledger=read('trial-ledger-inspect.stdout')
require(result['state']=='COMPLETE_ORIGINAL_FULL_PILOT_UNQUALIFIED' and result['production_qualified'] is False,'original terminal scope')
require(len(phases)==12 and all(p['outcome']=='success' and p['exit_code']==0 for p in phases),'twelve actual phases')
require(len(result['source_before'])==40 and result['source_before']==result['source_after_pilot']==result['source_after'],'source invariance')
require(len(result['phase_readbacks'])==12 and all(p['source_snapshot_matches'] for p in result['phase_readbacks']),'phase source readbacks')
require(ledger['spent']==1 and list(ledger['attempts'].values())==['complete-unqualified'],'spent original ledger')
logical=read('trial-ledger.logical.json')
require(logical['schema']=='trnm-ledger-complete-logical-record-representation-v1','logical ledger representation')
require(logical['original_database']['sha256']=='1fc1af465e0c40580941fd62534a0dc43a091c5169957a495b4f1046459dbafe','original database identity')
require(logical['replayable_database'] is False and logical['redacted_payload_hash_chain_revalidated'] is False,'logical ledger qualification')
tables={t['name']:t for t in logical['tables']}
require(set(tables)=={'events','policy'} and len(tables['events']['rows'])==27 and len(tables['policy']['rows'])==1,'complete logical rows')
require(len(logical['changes'])==1,'one hostname substitution')
change=logical['changes'][0]
require(change['table']=='events' and change['column']=='payload' and change['json_field']==['host'],'limited hostname field')
def cell_value(c):
 if c['sqlite_type']=='blob':return base64.b64decode(c['base64'],validate=True)
 return c['value']
events=[{k:cell_value(v) for k,v in r.items()} for r in tables['events']['rows']]
matched=[r for r in events if r['seq']==change['row_key']['seq']]
require(len(matched)==1 and json.loads(matched[0]['payload'])['host']=='[operator-host]','public hostname placeholder')

require(Counter(x['partition'] for x in plan['tasks'])=={'training':12,'calibration':4,'evaluation':4},'original finite task counts')
tasks={t['id']:t for t in plan['tasks']}
scores={};constant_yes={}
for role in plan['participants']:
 rows=read('run/evaluate-'+role+'/predictions.json')
 require(len(rows)==8 and len({x['task'] for x in rows})==8,'original prediction count')
 groups=defaultdict(lambda:defaultdict(list))
 for row in rows:
  task=tasks[row['task']]
  require(task['partition'] in ('calibration','evaluation') and row['role']==role,'task context')
  require(digest(task['expected_output'].encode())==task['target_output_sha256'],'target bytes')
  decoded=row['response']['decoded_outputs']
  require(len(decoded)==1 and digest(decoded[0].encode())==row['output_sha256'],'actual output bytes')
  require(row['generated_tokens']==8,'generation count')
  groups[task['partition']][task['source_group']].append(int(row['output_sha256']==task['target_output_sha256']))
 scores[role]={}
 for partition in ('calibration','evaluation'):
  g=groups[partition]
  require(len(g)==2 and all(len(v)==2 for v in g.values()),'source-group denominator')
  value=sum((Fraction(sum(v),len(v)) for v in g.values()),Fraction())/len(g)
  scores[role][partition]=[value.numerator,value.denominator]
 constant_yes[role]=all(row['response']['decoded_outputs']==['yes'] for row in rows)
require(scores==assessment['scores'],'original score arithmetic')
controls=[r for r in plan['participants'] if r!='candidate']
gain=Fraction(*scores['candidate']['evaluation'])-max(Fraction(*scores[r]['evaluation']) for r in controls)
require([gain.numerator,gain.denominator]==assessment['gain_vs_strongest_evaluation_control']==[0,1],'strongest-control gain')
require(all(constant_yes[r] for r in ('candidate','fresh-budget-matched-lora','budget-matched-full-tune')),'retained constant-output observation')
for flag in ('adoption','reward','no_update','public_network_ready','authenticated_inference_accepted','independent_accepted','prospective_accepted','public_reward_eligible','complete_economic_cost','complete_release_evaluation','actual_token_schedule_verified'):
 require(assessment[flag] is False,'qualification must stay false:'+flag)
print(json.dumps({'state':'RETAINED_RECORD_BINDINGS_AND_ARITHMETIC_VERIFIED','public_members':102,'original_record_members':101,'phases':12,'scores':scores,'gain_vs_strongest_control':[0,1],'three_trained_roles_all_yes':True,'native_rerun':False,'production_qualified':False},sort_keys=True))
