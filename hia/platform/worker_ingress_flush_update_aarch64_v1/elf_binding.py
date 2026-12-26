"""Reuse the complete original ARM text/PLT/RX validator with isolated dependencies."""
from pathlib import Path
from types import FunctionType
from hia.platform.worker_journal_ingress_snapshot_aarch64_static_v1 import elf_binding as original
from . import contract as c

SHARED = "hia/platform/worker_journal_ingress_snapshot_aarch64_static_v1/elf_binding.py"
SHARED_PIN = {"bytes": 7644, "sha256": "d7679ed64a4599b4987b30b4b15c1d415a8e16696324bce11fdea655af02b30a"}
ELF_SOURCE = "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/elf_binding.py"
ELF_PIN = {"bytes": 4911, "sha256": "faa0474641e256c7cac806c8f3a29765243a80a67ec94ab99bbdd4e1691a313a"}
CONTRACT_SOURCE = "hia/platform/worker_journal_ingress_snapshot_aarch64_v1/contract.py"
CONTRACT_PIN = {"bytes": 12453, "sha256": "d5a18d7a5e033c2b8fceb71bf1f7cc5396cdcb95d2b1f043275da80bf8f9cefd"}
elf = original.elf


def dependencies():
    for name, pin in ((SHARED, SHARED_PIN), (ELF_SOURCE, ELF_PIN), (CONTRACT_SOURCE, CONTRACT_PIN)):
        c.need(c.identity(c.read(c.ROOT / name)) == pin, "Complete unchanged ELF dependency")
    c.need(Path(original.__file__).resolve() == c.ROOT / SHARED, "Actual original ELF helper")
    return [SHARED, ELF_SOURCE, CONTRACT_SOURCE]


def scope_for(raw):
    dependencies()
    header, sections, symbols, _ = elf(raw)
    c.need(header[1] == 1 and header[2] == 183 and sections[".text"]["flags"] == 6,
           "Original complete AArch64 relocatable text")
    imports = tuple(sorted({s["name"] for s in symbols[".symtab"]
                            if s["name"] and s["section"] == "UND"}))
    c.need(imports and set(imports) <= {"abort", "memcpy", "memset"},
           "Only actual original HIA platform imports")
    scope = dict(vars(original), IMPORTS=imports, INTERNALS=(), READER_SECTIONS=())
    for name in ("file_rx_mapping", "plt_entries", "bind_object"):
        function = getattr(original, name)
        scope[name] = FunctionType(function.__code__, scope, function.__name__,
                                   function.__defaults__, function.__closure__)
    return scope, imports


def bind(raw, image, role):
    scope, imports = scope_for(raw)
    plt = scope["plt_entries"](image)
    result = scope["bind_object"](raw, image, role, plt)
    result["runtime_imports"] = list(imports)
    result["shared_validator"] = SHARED_PIN
    return result
