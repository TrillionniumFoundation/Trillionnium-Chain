"""Derive a separately named fold using checked distinct-owner bulk copies."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent.parent
ORIGINAL = "platform/generation_streaming_prepare_v32/fold.hepta"
DESTINATION = "platform/generation_streaming_bulk_fold_v34/fold.hepta"
COPY = "platform/checked_bulk_copy_v34/copy.hepta"
ORIGINAL_SHA = "171a3d0bb5edaa17f7460f247d4a0e5df2c88ec2ca5da34293e7cba42936cf68"
IMPORT_SHA = "798b547abb59bbbb511b6187ec7ed217daddd2e4be7ea600a07d1203b539382c"
COPY_SHA = "84fd757449b1fd36897dda3fdd9932501c38e32ded3f63e2aca12075773d6fba"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def derive(reference_root):
    root = Path(reference_root).resolve(strict=True) / "hia"
    original = (root / ORIGINAL).read_bytes()
    manifest_bytes = (root / "components.json").read_bytes()
    imports = json.loads(manifest_bytes)["includes"][ORIGINAL]
    imported = json.dumps(imports, sort_keys=True, separators=(",", ":")).encode()
    copier = (HERE.parent / "checked_bulk_copy_v34/copy.hepta").read_bytes()
    if sha(original) != ORIGINAL_SHA or sha(imported) != IMPORT_SHA or sha(copier) != COPY_SHA:
        raise ValueError("The exact published fold, imports or checked copy source changed")
    text = original.decode()
    header, body = text.split("\n", 1)
    if header != "hia-asm.v1 hepta.hia.program.v8 trnm_generation_streaming_fold_v32":
        raise ValueError("The original fold program identity changed")
    names = re.findall(r"(?m)^fn ([A-Za-z_][A-Za-z0-9_]*)\(", body)
    if len(names) != 17 or len(set(names)) != 17 or names[0] != "f0":
        raise ValueError("The original fold function roster changed")
    renames = {}
    for name in names[1:]:
        if not name.startswith("g32_"):
            raise ValueError("An original owned function has another namespace")
        renamed = "g34f_" + name.removeprefix("g32_")
        if body.count("fn " + name + "(") != 1:
            raise ValueError("An owned fold declaration is not unique")
        body = body.replace("fn " + name + "(", "fn " + renamed + "(")
        body = body.replace('"function":"' + name + '"', '"function":"' + renamed + '"')
        renames[name] = renamed
    replacements = {}
    for name, replacement in (("cp_copy", "g34_copy"), ("cp_wout", "g34_wout")):
        token = '"function":"' + name + '"'
        count = body.count(token)
        if not count:
            raise ValueError("An original owned copy call disappeared")
        body = body.replace(token, '"function":"' + replacement + '"')
        replacements[name] = {"replacement": replacement, "call_sites": count}
    # Imported V32 dispatch/reducer functions retain their exact source and
    # original cp_copy/cp_wout calls. Only this new fold's owned calls change.
    selected = [*imports, {"source": COPY, "functions": [
        "g34_copy", "g34_scalar_copy", "g34_wout", "g34_scalar_wout"]}]
    fragment = {DESTINATION: selected, COPY: []}
    native = "hia-asm.v1 hepta.hia.program.v8 trnm_generation_streaming_bulk_fold_v34\n" + body
    construction = {
        "schema": "trnm.hia.streaming-bulk-fold-derivation.v34",
        "original_source": {"path": "hia/" + ORIGINAL, "bytes": len(original), "sha256": sha(original)},
        "original_imports_sha256": sha(imported), "checked_copy_sha256": sha(copier),
        "owned_function_renames": renames, "owned_copy_replacements": replacements,
        "imported_components_modified": False, "original_sources_modified": False,
        "same_owner_overlap_qualified": False, "native_execution_qualified": False,
        "public_node_qualified": False, "production_activation": False,
    }
    if (root / ORIGINAL).read_bytes() != original or (root / "components.json").read_bytes() != manifest_bytes:
        raise ValueError("The original reference changed during derivation")
    return {"fold.hepta": native, "component-fragment.json": json.dumps(fragment, indent=2, sort_keys=True) + "\n",
            "derivation.json": json.dumps(construction, indent=2) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    derived = derive(args.reference_root)
    for name, text in derived.items():
        path = HERE / name
        if args.check:
            if path.read_text() != text:
                raise ValueError("The authored bulk fold differs: " + name)
        else:
            if path.exists():
                raise FileExistsError(path)
            path.write_text(text)
    print(json.dumps({"files": {name: {"bytes": len(text.encode()), "sha256": sha(text.encode())}
                                for name, text in derived.items()}, "native_execution_qualified": False}))


if __name__ == "__main__":
    main()
