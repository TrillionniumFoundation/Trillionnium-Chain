"""Fourth-block reconciliation of independent teacher removal and four-way offer prices."""
from pathlib import Path
import sys

from arrival_accounts import summarize
from arrival_exact import PANELS,body,get,guard,observe
from local_price import build

SOURCE = "415c2709d141cde15dc4fd17b740a7de41514c7ba9c023462970dfe125fa5edb"
REMOVAL = "c678f9b001ab0c1ad24c713bb2699a6c93aa4e33a096e7e63a15e289e8a9d5f7"
MARKET = "d63a59c2fb982d0576a4d894ead7153af2d0bdcb8414f43765fd5d9c494eac9c"
TESTS = {**PANELS,"f":(SOURCE,"fourth")}


def check(folder):
    independently = observe(folder,TESTS)
    new = independently["outcomes"]["f"]
    checks = get(folder/"massive_guard_exit.json",REMOVAL)["witnesses"]
    guard(len(checks)==8,"states")
    for i in range(8):
        rec = independently["models"][str(i)]
        ref = checks[str(i)]
        guard((rec["size"],rec["terms"])==(ref["size"],len(ref["support"])),"sponsors")
        for mode in ("direct","guarded"):
            guard(ref[mode]==new[mode][str(i)],"all decisions")
    accounting = summarize(new)
    local = build(folder,TESTS,MARKET)
    return dict(panel=SOURCE,certified=independently["models"],outcomes=new,
                accounts=accounting,local_certified=local["certified"],
                local_table=local["table"],fixed=local["prices"]["tests"]["f"])


if __name__=="__main__":
    sys.stdout.buffer.write(body(check(Path(sys.argv[1])))+b"\n")
