"""Standalone application carrier and paired selection for the synthetic migration study."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MIG = HERE.parent/"cell_v10b_version_migration"
sys.path.insert(0, str(MIG))
from cases import cases, body, TOTAL
from oracle import field, num, describe, h
from study import sha, require

ARMS = ["packed", "spread", "dense", "missing", "checked"]
FAMILY = b"sparse-transfer-demo-v1"
TAG = b"SRU1"
LIMIT = 16384


def target(name):
    return "spread" if name in ("missing", "checked") else name


def carrier(table, name):
    if name == "dense":
        return None
    parent, child = table["parent"]["pins"], table[name]["pins"]
    prefix = TAG+bytes.fromhex(parent["v3"]+child["v3"])+num(4, 4)
    values = body(name, False)
    positions = range(100, 104) if name == "packed" else range(200, 4193278, 1048576)
    payload = prefix+b"".join(num(i, 4)+values[i*4:i*4+4] for i in positions)
    ctx = field(FAMILY, 1)+b"".join(bytes([i])*32 for i in range(11, 16))
    m = describe(ctx, b"update.bin", 6, payload)
    require(len(payload) == 168 and m[7] == len(payload), "small body")
    return {"pins": [m[0].hex(), m[5].hex(), h(m[4]).hex(), h(payload).hex()],
            "size": len(payload), "manifest_len": len(m[1]), "info": m[4]}


def fragments(root):
    from study_cases import support
    files = support(root)
    code = files.pop("migrate.rs")
    require(sha(code) == "b11e9a75886bb51d900e6811766b972ac6b1d4828d3b9bc1646d0c4184362275",
            "unchanged migration control")
    text = code.decode()
    # The unchanged consumer makes all original V3 calls even after reconstruction.
    files["baseline.rs"] = text[text.index('include!("foundation.rs")'):text.index("fn lineage")].encode()
    files["delta.rs"] = (HERE/"delta.rs").read_bytes()
    return files
