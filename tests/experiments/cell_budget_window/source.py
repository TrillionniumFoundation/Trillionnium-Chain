"""Link the same public development fixture to a separate sponsor schedule."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "cell_budget_recovery"
sys.path.insert(0,str(BASE))
from build import probe, require, sha


def section(text, start, end):
    p = text.index(start)
    return text[p:text.index(end,p+len(start))]


def driver():
    original = probe().decode()
    require(sha(original.encode())=="b69ac85e8a3adfc9076b3a97a2ef897e1eba41fd4931ed8c393375889584ee51",
            "original development fixture")
    # Preserve the request, readback and budget observation logic. Reuse the
    # same development transaction builder with explicit sender sequence.
    source = original[:original.index("// This development-only sponsor")]
    source += section(original,"fn read_complete(","fn main()")
    source += original[original.index("fn public(who:"):]
    tx = section(original, "    let network = node.settings().network();", "    let parent = node.active()")
    source += """
fn task_packet(node: &Node, nonce: u64) -> (NativeFundingSourceV1, Vec<u8>) {
    let amount = 200u64;
""" + tx + """
    (NativeFundingSourceV1::Task(task),transaction.encode().unwrap())
}
"""
    # Extract the repair request constructor without the previous one-block
    # funding policy. The scheduler supplies one distinct task per member.
    plan = section(original, "        let operation = [101", "        let first = node")
    plan = plan.replace("        let task = fund(node, 200);", "")
    require("fund(" not in plan, "separate sponsor")
    source += """
fn contract_for(owner: &CellVersionRetentionStoreV3, req: &NativeCellVersionRetentionRequestV3,
                i: usize, task: NativeFundingSourceV1) -> NativeCellVersionRepairRequestV3 {
    let object = &req.contract.objects[i];
    let root = req.contract.operation;
""" + plan + """
    plan
}
"""
    return source.encode() + (HERE/"schedule.rs").read_bytes()
