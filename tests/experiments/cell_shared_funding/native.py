"""Generate two ordinary development version requests with stable member bindings."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PARENT=HERE.parent/"cell_budget_recovery"
sys.path.insert(0,str(PARENT))
from build import probe, require, sha


def driver():
    original=probe().decode()
    require(sha(original.encode())=="b69ac85e8a3adfc9076b3a97a2ef897e1eba41fd4931ed8c393375889584ee51",
            "base probe")
    # The first version uses the unmodified development request. The second
    # advances model generation and independently varies the three files.
    code=original[:original.index("// This development-only sponsor")]
    read=original[original.index("fn read_complete("):original.index("fn main()")]
    read=read.replace("req: &NativeCellVersionRetentionRequestV3,",
                      "c: &CellVersionRetentionContractV3, mask: u8,")
    read=read.replace("let c = &req.contract;","")
    read=read.replace("vec![byte;", "vec![content_byte(byte - 17, mask);")
    helpers=original[original.index("fn public(who:"):]
    second=helpers[helpers.index("fn version_material("):helpers.index("fn funded_version(")]
    second=second.replace("fn version_material(directory: &Path)", "fn next_material(directory: &Path, mask: u8)")
    second=second.replace("vec![17 + index;", "vec![content_byte(index, mask);")
    second=second.replace("base.context().clone(),\n        2,", "base.context().clone(),\n        3,")
    require("base.context().clone(),\n        3," in second, "new generation")
    return (code+read+helpers+"\n"+second).encode()+(HERE/"renew.rs").read_bytes()
