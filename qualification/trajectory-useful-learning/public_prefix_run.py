"""Use the existing native writer and compare the two readers on one synthetic history."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from capacity_v3_owner_experiment import NativeRefusal
from checkpoint_transport import ZERO,checkpoint_bytes,identity
from public_prefix import Single
from public_segments import Segments
from public_segments_cost import metrics,size
import public_segments_run as driver
from public_step import require


def spawn(binary,base,stage,i,rank="-",salt=0):
    return subprocess.Popen([sys.executable,"-B",__file__,"worker",binary,base,stage,str(i),rank,str(salt)],
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)


def variants(binary,base,scope):
    refused = []
    for i,name,offset in [(0,"snapshot",83),(0,"head",55),(7,"head",17),(16,"snapshot",72),
                          (1,"suffix",100),(20,"suffix",900),(31,"suffix",1460),(32,"suffix",84)]:
        file = base/"published"/str(i)/name
        old = file.read_bytes()
        data = bytearray(old)
        data[offset] ^= 1
        try:
            file.write_bytes(data)
            for cls in (Segments,Single):
                c = cls(binary,base,scope)
                try:
                    c.load(scope)
                except (ValueError,NativeRefusal):
                    continue
                raise ValueError("changed segment accepted")
        finally:
            file.write_bytes(old)
        refused.append([i,name,offset])
    return refused


def measure(binary,reverse):
    scope,profile = [identity(["public segment test",x]) for x in ("local","profile")]
    rows,times = [],[]
    with TemporaryDirectory(prefix="prefix-study-") as folder:
        base = Path(folder)
        writer = Single(binary,base,scope)
        writer.register()
        current = None
        for i in range(33):
            if i:
                target = checkpoint_bytes(scope,profile,i-1,current[640:] if current else ZERO,
                                          identity(["state",i]),identity(["event",i]))
                writer.compare_and_advance(current,target)
                current = target
            methods = [("all",Segments),("single",Single)]
            row = dict(n=i,writer=metrics(writer))
            timer = dict(n=i)
            for label,cls in methods[::-1] if (i+int(reverse))%2 else methods:
                client = cls(binary,base,scope)
                start = perf_counter_ns()
                result = client.load(scope)
                timer[label] = perf_counter_ns()-start
                require(result==current and size(base/"work")==0,"wrong recovery")
                row[label] = metrics(client)
            require(row["single"]==[168+1461*i,1,1461*i,1],"one replay")
            require(row["all"]==[168+1629*i,i+1,1461*i*(i+1)//2,i+1],"reference")
            rows.append(row)
            times.append(timer)
        refused = variants(binary,base,scope)
        require(writer.load(scope)==current,"unrestored original after controls")
    return dict(rows=rows,refused=refused),times


def suite(binary):
    with patch.object(driver,"Segments",Single),patch.object(driver,"spawn",spawn):
        record = driver.run(binary)
    old = json.loads(Path(__file__).with_name("public_segments_results.json").read_bytes())
    require(record==old,"process results differ")
    return record


if __name__=="__main__":
    if sys.argv[1]=="worker":
        with patch.object(driver,"Segments",Single):
            driver.worker(*sys.argv[2:])
    else:
        binary = Path(sys.argv[1]).resolve()
        require(sys.argv[3] in ("a","b"),"order")
        result,times = measure(binary,sys.argv[3]=="b")
        result["process"] = suite(binary)
        with Path(sys.argv[2]).open("x") as f:
            print(json.dumps(times,indent=2,sort_keys=True),file=f)
        print(json.dumps(result,indent=2,sort_keys=True))
