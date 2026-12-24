"""Bind GP21 to the complete frozen V12 transaction and recovery hash sources."""
import hashlib
import json
from pathlib import Path

from hia.platform.generation_sqlite_prepare_owner_v12.binding import bind_sources as bind_previous
from hia.platform.generation_sqlite_fenced_prepare_v21.authoring.generate_core import derive

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BINDING_SHA256 = "0e226901481b99c695e5af5b22f996506556e1ce4996bd3d4d96f95a058a5651"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def bind_sources():
    inputs = bind_previous()
    binding = (HERE / "binding.json").read_bytes()
    need(sha(binding) == BINDING_SHA256, "V21 frozen-source roster changed")
    for relative, digest in json.loads(binding)["pins"].items():
        path = ROOT / relative
        need(not path.is_symlink(), "Linked V21 frozen input")
        raw = path.read_bytes()
        need(sha(raw) == digest, "V21 frozen dependency changed: " + relative)
        need(path not in inputs or inputs[path] == raw, "V21 conflicting dependency bytes")
        inputs[path] = raw
    for path in HERE.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and "qualification" not in path.parts:
            need(not path.is_symlink(), "Linked V21 source")
            inputs[path] = path.read_bytes()
    for name, authored in derive().items():
        need(inputs[HERE / name] == authored.encode(), "Authored V21 unit changed: " + name)
    graph_path = ROOT / "hia/components.json"
    raw = graph_path.read_bytes()
    graph = json.loads(raw)
    fragment = json.loads(inputs[HERE / "component-fragment.json"])
    need(len(fragment) == 2 and all(graph["includes"].get(name) == rows
                                   for name, rows in fragment.items()),
         "V21 explicit include graph differs")
    inputs[graph_path] = raw
    return inputs
