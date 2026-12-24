"""Exact outer inverse for the ordinary directory-sync consumer substitution."""
from pathlib import Path
import hashlib
import json
SELECTED={"bytes":397031,"sha256":"637993f5af7b625d754c207eda5000ed230d526bb09a5f13485c5329a9ca6073"}
PARENT={"bytes":397038,"sha256":"e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0"}
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def recover_store(raw):
    info=json.loads(Path(__file__).with_name("store_inverse.json").read_text())
    if info.get("schema")!="trnm.node-directory-sync.store-inverse.v1" or info["selected"]!=SELECTED or info["parent"]!=PARENT:
        raise ValueError("directory sync inverse contract differs")
    if identity(raw)!=SELECTED:
        raise ValueError("current directory sync store identity differs")
    new=bytes.fromhex(info["selected_region_hex"])
    old=bytes.fromhex(info["parent_region_hex"])
    if raw.count(new)!=1:
        raise ValueError("selected directory sync region differs")
    before,after=raw.split(new)
    if identity(before)!=info["prefix"] or identity(after)!=info["suffix"]:
        raise ValueError("directory sync unchanged source regions differ")
    parent=before+old+after
    if identity(parent)!=PARENT:
        raise ValueError("complete cleanup predecessor differs")
    return parent
def verified_store(root):
    path=Path(root)/"trillionnium/crates/trnm-pon-node/src/store.rs"
    return recover_store(path.read_bytes())
