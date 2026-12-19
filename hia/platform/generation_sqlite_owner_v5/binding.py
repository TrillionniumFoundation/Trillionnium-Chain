"""Bind the retained initializer and held owner without modifying them."""
import hashlib
import json
from pathlib import Path
import re

from hia.platform.generation_sqlite_owner_v4.binding import bind_sources as bind_configured

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
EXPECTED = {
  "schema": "trnm.hia.generation-owner-initialized-bindings.v5",
  "initializer_source": "platform/generation_sqlite_initialize_v2/initialize.hepta",
  "initializer_sha256": "54a282c012f2e7d0462208a0496303c79ac227cb46520e7b630298035a0d8dac",
  "entry_sha256": "09f97d7a86be8d259dc6683923aa7a6a5f9c0c5b3413229bd51bf2186b904521",
  "alias": "gvi_initialize",
  "private_terminal": 25
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def bind_sources():
    inputs = bind_configured()
    paths = [HERE / name for name in (
        "binding.json", "binding.py", "owner.hepta", "initialize.hepta",
        "initialize_binding.hepta", "snapshot.hepta", "carrier.c", "api.h",
        "exports.map", "component-fragment.json",
    )]
    original = HIA / EXPECTED["initializer_source"]
    paths.append(original)
    for path in paths:
        need(not path.is_symlink(), "Linked initialized-owner source")
        raw = path.read_bytes()
        need(path not in inputs or inputs[path] == raw, "Conflicting initialized-owner source")
        inputs[path] = raw
    need(json.loads(inputs[HERE / "binding.json"]) == EXPECTED,
         "Initialized-owner binding inventory differs")
    raw = inputs[original]
    need(sha(raw) == EXPECTED["initializer_sha256"], "Retained initializer source changed")
    bodies = re.findall(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", raw)
    need(len(bodies) == 1 and sha(bodies[0]) == EXPECTED["entry_sha256"],
         "Retained initialization entry differs")
    header = b"hia-asm.v1 hepta.hia.program.v8 trnm_generation_held_initialization_binding_v5\n"
    expected = header + bodies[0].replace(b"fn f0(", b"fn gvi_initialize(", 1)
    need(inputs[HERE / "initialize_binding.hepta"] == expected,
         "Initialization delegate changed its retained body")
    fragment = json.loads(inputs[HERE / "component-fragment.json"])
    need(set(fragment) == {"schema", "includes"} and
         fragment["schema"] == "trnm.hia.component-includes-fragment.v1",
         "Malformed initialized-owner component fragment")
    names = {f"platform/generation_sqlite_owner_v5/{name}.hepta"
             for name in ("owner", "initialize", "initialize_binding", "snapshot")}
    need(set(fragment["includes"]) == names, "Initialized-owner source roster differs")
    manifest_path = HIA / "components.json"
    need(not manifest_path.is_symlink(), "Linked global component manifest")
    manifest = manifest_path.read_bytes()
    declared = json.loads(manifest)["includes"]
    for name, includes in fragment["includes"].items():
        need(declared.get(name) == includes, "Initialized-owner declarations are not integrated: " + name)
    inputs[manifest_path] = manifest
    return inputs
