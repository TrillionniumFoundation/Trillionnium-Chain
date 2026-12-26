"""Check the sole shell entry and complete native private Core partition."""
from hia.platform.worker_process_aarch64_v1 import elf_binding as original

need, identity = original.need, original.ident


def owner(raw, public, core_functions):
    parts = original.elf_parts(raw)
    need(parts["header"][0] == 1 and parts["header"][9] == 0,
         "relocatable shell object without loaded segments required")
    need(parts["names"].count(".text") == 1, "one shell text section required")
    text_index = parts["names"].index(".text")
    text = parts["section"](text_index)
    need([(i, section[2]) for i, section in enumerate(parts["sections"])
          if section[2] & 2] == [(text_index, 6)], "undeclared shell allocation")
    functions = [symbol for symbol in parts["symbols"] if symbol["type"] == 2]
    private = ["__hia_aarch64_fn_" + str(index) for index in range(core_functions)]
    need(sorted(symbol["name"] for symbol in functions) == sorted([public, *private]),
         "complete private shell Core and entry roster differs")
    cursor = 0
    for symbol in sorted(functions, key=lambda row: row["value"]):
        need(symbol["index"] == text_index and symbol["value"] == cursor
             and symbol["size"] > 0 and symbol["size"] % 4 == 0,
             "shell functions do not partition every instruction")
        if symbol["name"] == public:
            need(symbol["bind"] == 1 and symbol["other"] == 0,
                 "shell entry must remain global with default visibility")
        else:
            need(symbol["bind"] == 0 and symbol["other"] == 2,
                 "original shell Core must remain local and hidden")
        cursor += symbol["size"]
    need(cursor == len(text), "unowned shell text bytes")
    need([s["name"] for s in parts["symbols"] if s["bind"] == 1 and s["index"]]
         == [public], "shell object exports another ABI")
    imports = sorted(s["name"] for s in parts["symbols"]
                     if s["name"] and s["bind"] == 1 and not s["index"])
    need(imports == ["abort"], "shell imports an undeclared runtime function")
    for row in parts["relocations"]:
        need(row["type"] == 283 and row["addend"] == 0
             and row["target_section"] == text_index
             and row["symbol"]["name"] in ["abort", *private],
             "shell relocation is not an original private Core or abort CALL26")
    return {"object": identity(raw), "public": public, "private_core": private,
            "imports": imports, "text": identity(text), "functions": functions,
            "relocations": parts["relocations"], "complete_function_partition": True}
