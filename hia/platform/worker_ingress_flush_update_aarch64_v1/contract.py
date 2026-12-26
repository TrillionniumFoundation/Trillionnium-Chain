"""Source and artifact contract for the pure ARM ingress flush update."""
from pathlib import Path
import json
import stat
from .authoring import ROOT, admit, identity, need, read

HERE = Path(__file__).resolve().parent
ENTRY = "hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py"
ENTRY_PIN = {"bytes": 20094, "sha256": "6ba169855e08db6c51dbc893cb87799e9e0965427aa4dd3963076ffc5d2a7e15"}
SYMBOL = "trnm_worker_ingress_flush_update_hia_v1"
OPERATIONS = {
    "update": {"source": "hia/platform/worker_ingress_flush_update/update.hepta",
               "identity": {"bytes": 103957, "sha256": "e6b385b91082cb977935fc379ec5ab245137e19c6cd0b98f4676b80fc841348b"}},
    "encoder": {"source": "hia/src/worker_agent/journal_ingress_encode.hepta",
                "identity": {"bytes": 45077, "sha256": "fe0f00f2b4897a12961b550246a35a3fb9207e074484f59dfd908b7242ed374e"}},
}


def jb(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def sources(compiler):
    api, proof = admit(compiler)
    paths = set(proof["sources"]) | {ENTRY, "hia/tools/direct_target.py",
        "hia/toolchain-targets.lock.json", "hia/platform/worker_clock_aarch64_v1/static_build.py",
        "hia/platform/worker_process_aarch64_v1/elf_binding.py"}
    for row in OPERATIONS.values():
        need(identity(read(ROOT / row["source"])) == row["identity"], "Original complete business source")
        _, composed = api.compose_source(ROOT / row["source"])
        paths.update(p.relative_to(ROOT).as_posix() for p, _ in composed)
    paths.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob("*") if p.is_file())
    result = {name: {"identity": identity(read(ROOT / name)),
                     "mode": stat.S_IMODE((ROOT / name).stat().st_mode)}
              for name in sorted(paths)}
    need(result[ENTRY] == {"identity": ENTRY_PIN, "mode": 0o644}, "Unmodified explicit actual-slice implementation")
    for name, pin in proof["sources"].items():
        need(result[name]["identity"] == pin, "Actual full current-authoring source union")
    return result, proof
