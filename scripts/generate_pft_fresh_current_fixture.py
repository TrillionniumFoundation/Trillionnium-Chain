"""New independently framed synthetic PFT fixture; never accesses historical objects."""
import hashlib, json, struct
from pathlib import Path
import sys
root=Path(sys.argv[1]); root.mkdir()
sha=lambda b:hashlib.sha256(b).digest()
pin=lambda s:sha(b"fresh-pft-20261225-v1:"+s.encode())
hexpin=lambda s:pin(s).hex()
canon=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
be16=lambda n:struct.pack(">H",n)
be32=lambda n:struct.pack(">I",n)
be64=lambda n:struct.pack(">Q",n)
frame=lambda b:be32(len(b))+b
family="hcsn-pft-readout-research-v1"
W=[[2,-3],[5,7]]
X=[[11,13],[-17,19]]
X2=[[1,2],[3,4]]
matrix_bytes=lambda x:b''.join(struct.pack("<d",i) for row in x for i in row)
oracle=lambda x:[sum(x[i][k]*W[k][j] for k in range(2)) for i in range(2) for j in range(2)]
contract=dict(schema="pft-online-statistics-v1",model_family=family,epoch=20261225,parent_model_sha256=hexpin("parent"),feature_program_sha256=hexpin("feature-program"),normalization_sha256=hexpin("normalization"),objective_sha256=hexpin("objective"),time_semantics_sha256=hexpin("time-semantics"),dimension=2,outputs=2,regularizer=1.0,dtype="float64",aggregation="sum-f64-canonical-batch-id",statistics_validation="augmented-psd-rtol-1e-10-v1")
craw=canon(contract);csha=sha(craw)
hraw=canon(dict(contract_sha256=csha.hex(),batches=[["fresh-public-integer-control",hexpin("batch")]]))
cand=canon(dict(schema="pft-online-candidate-v1",contract=contract,contract_sha256=csha.hex(),contract_canonical_json=craw.decode(),head=sha(hraw).hex(),revision=1,head_material_canonical_json=hraw.decode(),count=2,weight_shape=[2,2],weight=W,weight_encoding="float64-le-c-rowmajor",weight_sha256=sha(matrix_bytes(W)).hex()))
(root/"fresh-candidate.json").write_bytes(cand)
def features(x,tag):
 ids=[hexpin(tag+"-row0"),hexpin(tag+"-row1")]
 f=canon(dict(schema="pft-feature-input-v1",model_family=family,request_id=hexpin(tag+"-request"),contract_sha256=csha.hex(),feature_program_sha256=hexpin("feature-program"),normalization_sha256=hexpin("normalization"),time_semantics_sha256=hexpin("time-semantics"),source_sha256=hexpin(tag+"-source"),row_ids=ids,features=x))
 expected=dict(candidate_sha256=sha(cand).hex(),contract_sha256=csha.hex(),head=sha(hraw).hex(),weight_sha256=sha(matrix_bytes(W)).hex(),feature_program_sha256=hexpin("feature-program"),normalization_sha256=hexpin("normalization"),time_semantics_sha256=hexpin("time-semantics"),parent_model_sha256=hexpin("parent"),objective_sha256=hexpin("objective"),request_id=hexpin(tag+"-request"),source_sha256=hexpin(tag+"-source"),row_ids_sha256=sha(canon(ids)).hex(),feature_packet_sha256=sha(f).hex(),feature_binary_sha256=sha(matrix_bytes(x)).hex(),integer_oracle=oracle(x))
 (root/("fresh-"+tag+".json")).write_bytes(f)
 (root/("fresh-"+tag+"-expected.json")).write_bytes(canon(expected))
features(X,"first");features(X2,"second")
context=lambda base,parent,tokenizer,layout,runtime:bytes([len(family)])+family.encode()+base+parent+tokenizer+layout+runtime
def tcm(ctx,payload):
 parts=[payload[i:i+16384] for i in range(0,len(payload),16384)]
 wire=b"TCM1"+ctx+be64(len(payload))+sha(payload)+be32(16384)+be32(len(parts))+b"".join(be32(len(p))+sha(p) for p in parts)
 return sha(b"trnm.cell-manifest.v1\0"+wire),wire
def closure(ctx,generation,loader,path,role,payload):
 mid,manifest=tcm(ctx,payload); path=path.encode()
 release=b"TCR1"+ctx+be32(1)+mid
 wire=b"TCD1"+be64(generation)+loader+frame(release)+be16(1)+be16(0)+be16(1)+be16(len(path))+path+bytes([role])+mid+sha(payload)+be64(len(payload))+be16(0)
 return wire,(mid,manifest)
envctx=context(*(pin("env-"+key) for key in ("base","parent","tokenizer","layout","runtime")))
env,envmanifest=closure(envctx,1,pin("env-loader"),"runtime.bin",6,b"fresh-pft-authorized-synthetic-environment-v1")
env_id=sha(b"trnm.cell-dependency-closure.v1\0"+env)
tokenizer=sha(b"trnm.pft.expanded-features-no-tokenizer.v1\0")
modelctx=context(pin("parent"),pin("model-parent-context"),tokenizer,csha,env_id)
def profile(kind):
 return sha(b"\0".join([kind.encode(),family.encode(),b"trnm.pft.native-pinned-json-loader.v1",b"trnm.pft.binary64-rounded-products-exact-sum-rne.v1"])+b"\0")
def version(kind,generation,lineage=()):
 ctx=context(pin("parent"),lineage[0] if lineage else pin("model-parent-context"),tokenizer,csha,env_id)
 model,modelmanifest=closure(ctx,generation,profile(kind),"pft/online-candidate.json",1,cand)
 root=b"TMR1"+frame(model)+sha(b"trnm.cell-model-router-roster.v1\0"+be16(0))+bytes([len(lineage)])+b"".join(lineage)
 version=b"TCV1"+frame(root)+frame(env)+be16(2)+b"".join(frame(w) for _,w in sorted([modelmanifest,envmanifest]))
 return version,sha(b"trnm.cell-model-release-root.v1\0"+root)
readout="trnm.pft.selected-research-readout.v1"
v,mid=version(readout,2)
successor,sid=version(readout,3,(mid,))
inspect,iid=version("trnm.pft.selected-candidate-profile.v1",2)
for label,data,modelid in [('readout',v,mid),('successor',successor,sid),('inspection',inspect,iid)]:
 (root/("fresh-"+label+"-wire.json")).write_bytes(canon({"wire_hex":data.hex(),"wire_sha256":sha(data).hex(),"commitment_sha512":hashlib.sha512(b"TRNM/Cell/CompleteVersion/v1\0"+data).hexdigest(),"model_root_sha256":modelid.hex()}))
print("fresh authored fixture",oracle(X),oracle(X2),len(list(root.iterdir())))
