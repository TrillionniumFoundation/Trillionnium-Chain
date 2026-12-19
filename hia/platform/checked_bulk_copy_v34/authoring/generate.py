"""Derive checked distinct-owner copy helpers with original invalid-range behavior."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import types

HERE = Path(__file__).resolve().parent.parent
CORE_SHA = "4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8"
AUTHOR_SHA = "c11c9a272b9fd23b0b475c4761f7221d09c2625a18dc3285cda92a0d0d4986f1"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def derive(root):
    hia = Path(root).resolve(strict=True) / "hia"
    core_path = hia / "src/control_plane/core.hepta"
    author_path = hia / "platform/generation_streaming_prepare_v32/authoring/unique_ssa.py"
    core, author = core_path.read_bytes(), author_path.read_bytes()
    if digest(core) != CORE_SHA or digest(author) != AUTHOR_SHA:
        raise ValueError("Pinned copy or SSA authoring source changed")
    unique = types.ModuleType("g34_pinned_unique_ssa")
    unique.__file__ = str(author_path)
    exec(compile(author, str(author_path), "exec", dont_inherit=True), unique.__dict__)
    parts = ["hia-asm.v1 hepta.hia.program.v8 trnm_checked_bulk_copy_v34\n"]
    for old, name, legacy, mutable in (("cp_copy", "g34_copy", "g34_scalar_copy", False),
                                      ("cp_wout", "g34_wout", "g34_scalar_wout", True)):
        found = list(re.finditer(r"(?ms)^fn " + old + r"\([^\n]*\n.*?^end(?:\n|$)", core.decode()))
        if len(found) != 1:
            raise ValueError("Ambiguous original helper: " + old)
        scalar = found[0].group().replace("fn " + old + "(", "fn " + legacy + "(", 1)
        parts.extend((wrapper(name, mutable, legacy, unique), scalar))
    if core_path.read_bytes() != core or author_path.read_bytes() != author:
        raise ValueError("Pinned input changed during derivation")
    return "".join(parts).rstrip() + "\n"


def wrapper(name, mutable, legacy, unique):
    kind = "mutbuf" if mutable else "readbuf"
    sig = f"r:{kind},so:u64,d:mutbuf,do:u64,n:u64"
    carry = "r,so,d,do,n"
    blocks = [
        f"fn {name}({sig}) -> (u64) effects(read,write,trap) entry(entry)",
        f"block entry({sig})", '  zero:u64 = const() {"value":0}',
        "  empty:bool = compare.eq(n,zero)",
        f"  branch empty done({carry}) source_offset({carry})",
        f"block source_offset({sig})", "  sl:usize = buffer.len(r)",
        '  sl64:u64 = int.cast(sl) {"mode":"wrap"}',
        "  good:bool = compare.le(so,sl64)",
        f"  branch good destination_offset({carry}) legacy({carry})",
        f"block destination_offset({sig})", "  dl:usize = buffer.len(d)",
        '  dl64:u64 = int.cast(dl) {"mode":"wrap"}',
        "  good:bool = compare.le(do,dl64)",
        f"  branch good source_length({carry}) legacy({carry})",
        f"block source_length({sig})", "  sl:usize = buffer.len(r)",
        '  sl64:u64 = int.cast(sl) {"mode":"wrap"}',
        "  left:u64 = int.sub.wrap(sl64,so)", "  good:bool = compare.le(n,left)",
        f"  branch good destination_length({carry}) legacy({carry})",
        f"block destination_length({sig})", "  dl:usize = buffer.len(d)",
        '  dl64:u64 = int.cast(dl) {"mode":"wrap"}',
        "  left:u64 = int.sub.wrap(dl64,do)", "  good:bool = compare.le(n,left)",
        f"  branch good copy({carry}) legacy({carry})",
        f"block copy({sig})", '  si:usize = int.cast(so) {"mode":"wrap"}',
        '  di:usize = int.cast(do) {"mode":"wrap"}',
        '  ni:usize = int.cast(n) {"mode":"wrap"}',
    ]
    if mutable:
        blocks += ["  input:readbuf = borrow.read(r)",
                   "  _ = buffer.copy_range(d,input,di,si,ni)", "  _ = loan.end(input)"]
    else:
        blocks += ["  _ = buffer.copy_range(d,r,di,si,ni)"]
    blocks += [f"  jump done({carry})", f"block legacy({sig})",
               f'  result:u64 = call({carry}) {{"function":"{legacy}"}}',
               "  ret(result)", f"block done({sig})",
               "  result:u64 = int.add.wrap(do,n)", "  ret(result)", "end"]
    return unique.unique_blocks("\n".join(blocks) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = derive(args.reference_root)
    path = HERE / "copy.hepta"
    if args.check:
        if path.read_text() != content:
            raise ValueError("Checked copy source differs from its exact derivation")
    else:
        if path.exists():
            raise FileExistsError(path)
        path.write_text(content)
    print(json.dumps({"path": str(path), "bytes": len(content.encode()),
                      "sha256": digest(content.encode()), "native_executed": False}))


if __name__ == "__main__":
    main()
