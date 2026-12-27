"""Reconcile two original readers against a losslessly retained historical campaign."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

HERE=Path(__file__).resolve().parent
HEAD="1a446a79700cc093a2b1a7f10367ef4a5ddbd680"
TREE="928b180bf769a813e5643827329667cb11f2a3a5"
ARCHIVE="eeb6d78ac6dcbeae9e1415799529a298b28f4851467cddc4157ce5b58dc9de52"
MANIFEST="b3b39e41871226124faa13de899315b36bf977d50ea5b39497e206db3cbccb3c"
FILE="evidence/chain-six-full-20261108/archives/github-native-campaign-original-text-f3.tar.xz"


def require(x,k):
    if not x:
        raise ValueError(k)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def subset(archive,dest):
    require(sha(archive.read_bytes())==ARCHIVE,"archived candidate source")
    dest.mkdir()
    mapping={}
    raws={}
    with tarfile.open(archive,mode="r|xz")as f:
        for x in f:
            if not x.name.startswith("github-artifact/") or not x.isfile():
                continue
            n=x.name.split("/",1)[1]
            require(n not in mapping,"one file per descriptor")
            data=f.extractfile(x).read()
            d=sha(data)
            if n=="artifact-files.json":
                require(d==MANIFEST,"pinned original manifest")
                raws[n]=data
                continue
            mapping[n]=(len(data),d)
            if "/"not in n or n in {f"run-{i}-raw/report.json"for i in range(1,4)}:
                raws[n]=data
    raw=raws.pop("artifact-files.json")
    files=json.loads(raw)["files"]
    inventory={v["path"]:(v["bytes"],v["sha256"])for v in files}
    require(len(inventory)==len(files)==1765 and all(inventory[k]==v for k,v in mapping.items()),
            "all retained identities agree")
    manifest=dict(path="artifact-files.json",bytes=len(raw),sha256=MANIFEST)
    (dest/manifest["path"]).write_bytes(raw)
    selected=[]
    refs={}
    for i,(name,blob)in enumerate(sorted(raws.items())):
        wire=f"payload-{i}"
        refs[name]=dest/wire
        refs[name].write_bytes(blob)
        size,d=mapping[name]
        selected.append(dict(original_path=name,retained_path=wire,bytes=size,sha256=d,
                             encoding="identity",retained_bytes=size,retained_sha256=d))
    retention=dict(schema="pon-original-native-campaign-retained-subset-v1",coverage="retained-subset",
        source=dict(head=HEAD,tree=TREE),original_manifest=manifest,
        original_artifact_file_count=len(files),files=selected)
    (dest/"retention.json").write_text(json.dumps(retention,sort_keys=True))
    return refs,dict(total=len(files),retained=len(mapping),selected=len(selected),
                     present_bytes=sum(v[0]for v in mapping.values()),
                     listed_bytes=sum(v[0]for v in inventory.values()))


def readers(root):
    sys.path[:0]=[str(root/"scripts"),str(root/"scripts/ci")]
    import read_validated_business_goodput as good
    import throughput_cost_coverage as cost
    return good,cost


EXTRA={
    "42575267109": [
        "1c7fb03b50aed4eb106918ee210fe0e00de642a93347b79d7e448ac247ce67ca",
        "047b5d8c4461b0be889f96a43ec9de5a3af51af8938ae150d735eaffa29b1201",
        "e2a02f9271b49f146e70806c8a66e161b5973971",
        "86d2014b560659106b3af6e6c19e1f82a290a60e"
    ],
    "42579873262": [
        "a7818050d5c5e6b419d85e303a9e950573e65d97a108eed79822aee550e8ddb5",
        "0a96b4a066fea5aa1adc5843f84d8fc0e8056ae11daebad1b4d3787fa69f2a40",
        "097f59f505f8ec42f72e3b8255e6cb7822a70646",
        "4b1eb80fa88b0b8f98d216247f7b8bce2df73f20"
    ],
    "42591962205": [
        "370731a2a9dcfef17ba76376823aa992e670657e1b62fe1f81f24c3a10345aef",
        "9710a213553110e9347790a34775d92d9ba20d55a7f13a5e633e78ea0d63689b",
        "0746a462e80067b78317597f2fa4bacf5e3db958",
        "03c69f3120a84f49fd7a76d9564bba4ef0c4b24e"
    ]
}
SOURCES={
    "scripts/read_validated_business_goodput.py": "b2c09b1176d9eb44c6212599c100aa7d1b695f92a4485c6200f2e665b606d357",
    "scripts/read_original_native_campaign.py": "4381e3af6dac9ea2301cb78ff1761628a3b0e236750d1f291f4d51118c31b417",
    "scripts/pon_public_v3_phase_read.py": "13716cafe28a6ecda2eafe0173566f38841e2da890bb68dfe67a0ef14f482e8d",
    "scripts/pon_w1_cost_matrix_reader.py": "6a967274b93394494a2606c08173d4c755f255742bdca6cecd9665ce9f3686fa",
    "scripts/run_pon_w1_native_campaign.py": "eff0930837331f08882a0d69a6909e8f8dda2b23dad58cf0e6bc60d175f0a431",
    "scripts/ci/throughput_cost_coverage.py": "1d11e8d815cd5c9f912f7ccf2bf6882684782086d53bb1fbaeab5a7540b805e6",
    "scripts/ci/read_native_cache_observation.py": "66da3ae13ded590fbef939233a158a9ca9ad38567f70a89d9796f01bbdab1e3b",
    "formal/pon-nakamoto-v1/contract_wire.py": "cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6"
}
RUN="42518203879"
PARENT="evidence/chain-campaign-qrom-readback-20261109/raw"
SHARED="retained-original-members.tar.gz"


def retained(archive,dest,identity):
    require(sha(archive.read_bytes())==identity,"exact public retained subset")
    dest.mkdir()
    with tarfile.open(archive,mode="r|gz") as t:
        for x in t:
            if x.isfile():
                p=dest/x.name
                require(not Path(x.name).is_absolute()and p.resolve().is_relative_to(dest.resolve())
                        and not p.exists(),"fresh subset path")
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(t.extractfile(x).read())
    d=json.loads((dest/"retention.json").read_bytes())
    original=json.loads((dest/"artifact-files.json").read_bytes())["files"]
    require(all(v["encoding"]=="identity"for v in d["files"]),"literal reports")
    refs={v["original_path"]:dest/v["retained_path"]for v in d["files"]}
    return refs,dict(total=len(original),retained=len(refs),selected=len(refs),
                     present_bytes=sum(v["bytes"]for v in d["files"]),
                     listed_bytes=sum(v["bytes"]for v in original))


def project(readers,root,archives=None):
    import tempfile
    from cost_ledger import assemble
    good,cost=readers
    bindings={RUN:[ARCHIVE,MANIFEST,HEAD,TREE],**EXTRA}
    all_rows=[]
    for run,(stamp,expected,head,tree)in bindings.items():
        name=FILE if run==RUN else f"{PARENT}/run-{run}/{SHARED}"
        file=(root/name)if archives is None else archives/(run+(".tar.xz"if run==RUN else ".tar.gz"))
        with tempfile.TemporaryDirectory()as p:
            folder=Path(p)/"bundle"
            refs,counts=subset(file,folder)if run==RUN else retained(file,folder,stamp)
            primary=good.read_bundle(folder,expected,head,tree,retained_subset=True)
            details=[]
            for n in range(1,4):
                raw=refs[f"run-{n}-raw/report.json"]
                details.append(cost.read_coverage(raw,refs["source-before-campaigns.json"],
                    refs[f"run-{n}-source-after.json"],expected_report_sha256=sha(raw.read_bytes()),
                    head=head,tree=tree))
            all_rows.append(assemble(run,counts,primary,details))
    return all_rows


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--archives",type=Path)
    args=parser.parse_args()
    root=args.source.resolve()
    for path,stamp in SOURCES.items():
        require(sha((root/path).read_bytes())==stamp,"reader source "+path)
    print(json.dumps(project(readers(root),root,args.archives),sort_keys=True,separators=(",",":")))
