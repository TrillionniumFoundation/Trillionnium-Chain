"""Additional untimed readback for the real first → second mask change."""
from dataclasses import fields
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
import argparse
import json
import sys
import tempfile

from model_reader import Reader,Binding,_Prepared
from reader_plan import PRIOR,check,encode
from measure_reader import Counter,restore,same_body


def immutable(reader,refs):
    check(type(reader._entries) is MappingProxyType,"read-only map")
    for key in refs:
        model=reader._entries[key]
        check(type(model) is _Prepared and type(model).__dataclass_params__.frozen and
              type(key) is Binding and type(key).__dataclass_params__.frozen and
              all(type(getattr(key,f.name)) is bytes for f in fields(key)),"frozen identities")
        check(type(model.matrices) is tuple and len(model.matrices)==5 and
              all(type(m) is tuple and len(m)==771 and all(type(x) is int for x in m)
                  for m in model.matrices),"tuple matrices")
        check(type(model.enabled) is tuple and all(type(v) is int for v in model.enabled),
              "immutable slots")


def run(repo):
    evo,models,inputs,groups,answers,original=restore(repo)
    from replay_net import Corpus,VECTORS,read,compact
    vector=json.loads((repo/VECTORS/"model-evolution-v5.json").read_bytes())
    meta=json.loads((PRIOR/"evidence.json").read_bytes())["chain"]
    history=read(Corpus(repo),"chain","observations/history")
    family=bytes.fromhex(vector["context"]["family"])
    refs=[]
    keys=["first","second"]
    masks=[]
    predictions=[]
    paths=[]
    observations=[]
    with tempfile.TemporaryDirectory(prefix="mask-readback-") as temp:
        for index,name in enumerate(keys):
            public=vector[name]
            observed=history["rounds"][index]
            check(observed["current"]==public["release"] and
                  observed["release_observations"][-1][-4:]==[6,12,12,True] and
                  history["network"]==meta["receipts"]["network"]=="deae775d6a3727ddfcf43dbcb6e9fb9f43173196c22958e4f4ce8735a9ed9f07",
                  "paired historical observations")
            key=Binding(bytes.fromhex(history["network"]),family,bytes.fromhex(public["release"]),
                        bytes.fromhex(public["artifact"]))
            refs.append(key)
            data=bytes.fromhex(public["model"])
            path=Path(temp)/(name+".ilm3")
            path.write_bytes(data)
            paths.append(path)
            entry=evo.decode_model(data,family)
            out=evo.predictions(*entry,[r["x"] for r in inputs])
            check(sha256(compact(out)).hexdigest()==meta["observed"]["predictions"][name],
                  "original model answers")
            predictions.append(out)
            masks.append(entry[1])
        check(masks==[7,2],"observed enabled-slot change")
        for segmented in (False,True):
            count=Counter(evo)
            reader=Reader(count,refs,paths,True)
            immutable(reader,refs)
            slots=[list(reader._entries[k].enabled) for k in refs]
            check(slots==[[0,1,2],[1]],"active slots")
            delivered=[]
            calls=0
            for ids in groups:
                for role in (0,1,0):
                    chunks=[ids]
                    if segmented:
                        chunks=[ids[i:i+3] for i in range(0,len(ids),3)]
                    for chunk in chunks:
                        output=reader.predict(refs[role],[inputs[j]["x"] for j in chunk])
                        check(output==[predictions[role][j] for j in chunk],"role and output sequence")
                        delivered.extend(output)
                        calls+=1
            reader.close()
            check(reader.closed and count.record()==[2,2,0,1170],"new decoding after reopening")
            observations.append(dict(calls=calls,outputs=len(delivered),counts=count.record(),
                                     returned=sha256(bytes(delivered)).hexdigest()))
        check(observations[0]["returned"]==observations[1]["returned"],"same responses")
    return dict(body=same_body(evo),slots=slots,masks=masks,network=history["network"],
                releases=[v.release.hex() for v in refs],observations=observations)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--repo",required=True,type=Path)
    args=cli.parse_args()
    sys.stdout.buffer.write(encode(run(args.repo.resolve())))
