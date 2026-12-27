"""Stage only the public role files and run sequential byte-exact replays."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

from play import HERE,KEY,POLICIES
from pipes import hx,require

DEFAULT = HERE.parent
if not (DEFAULT/"cell_v10b_passive_replica").is_dir():
    DEFAULT = HERE.parents[1]/"Chain/tests/experiments"


def main(args):
    sys.path.insert(0,str(args.experiments/"cell_v10b_split_metadata"))
    import bundle
    raw,offers = bundle.materialize(args.experiments/"cell_v10b_passive_replica")
    require(bundle.content_id(raw)==KEY,"public identifier")
    args.out.mkdir(exist_ok=False)
    with TemporaryDirectory(dir=args.temp) as tmp:
        work = Path(tmp)
        for i,site in enumerate(offers):
            if i<2:
                (work/f"m{i}").write_bytes(base64.b64decode(site["share"]))
            for label,src in site["streams"].items():
                data = zlib.decompress(base64.b64decode(src))
                (work/f"slot{label[1]}").write_bytes(data)
        require(sum(f.stat().st_size for f in work.iterdir())==226138,"staging")
        result = subprocess.check_output([sys.executable,"-I","-B",str(HERE/"play.py")],cwd=work)
    docs = json.loads(result)
    sources = [HERE/"play.py",HERE/"run.py",HERE.parent/"cell_v10b_pipe_handoff/consumer.py",
               HERE.parent/"cell_v10b_pipe_handoff/pipes.py",HERE.parent/"cell_v10b_recovery_io/repair.py",
               args.experiments/"cell_v10b_split_metadata/bundle.py"]
    for p in POLICIES:
        doc = docs[p]
        doc.update(policy=p,python=sys.version.split()[0],code={f.name:hx(f.read_bytes()) for f in sources})
        line = json.dumps(doc,separators=(",",":"))+"\n"
        (args.out/f"{p}.json").write_text(line)
        print(p,len(doc["rows"]),len(line))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--temp",type=Path,default=Path("/dev/shm"))
    parser.add_argument("--experiments",type=Path,default=DEFAULT)
    main(parser.parse_args())
