"""Bind the private append-history state kernel to frozen checkpoint HIA."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

ORIGINAL_HEAD = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
ENTRY = "src/release_bundle/pq_bundle_checkpoint.hepta"
NAME = "pq_bundle_owned_state_v1.hepta"
FUNCTION = re.compile(r"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")
FROZEN_INPUTS = {
    "components.json": "ddac130097d10d3cde9a4e4ceb3b78d0d15a787595834978003aad3a5157d8cd",
    ENTRY: "a423935319d0e1fc19e794977a5c211057b9abcee49bede6c051e68a42d92cec",
    "src/crypto/sha256_stream.hepta": "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
    "src/crypto/ml_dsa.hepta": "783dbcdd70bbf64c7a1f9f3ed14df78762d21b212be0671b12bc76abc8522358",
    "src/release_bundle/artifact_header.hepta": "b0632a1cd5acdf14f22afb2fbfefbf7c2f1a7ca9ba7faa4a679f0d75ececdbe9",
    "src/release_bundle/bundle_binding.hepta": "c700085c079914a7e4799e65002ff443b754a4eb3dc48984826af4bc9f8ded3f",
    "src/release_bundle/sbom_digest.hepta": "acefb203f3b6f6995a34c5911ccb83e887f9cdfbd08ecd2656b86baa920daa3d",
    "src/release_bundle/pq_bundle_state.hepta": "4442ef5abfcb8e6d9a535641818313733a80a81d3ca5a6a703b0ce39e2de8430",
    "src/release_bundle/pq_signing_message.hepta": "cb5553b301169686e64755977869d49984251d038270fb9bcb3db8845d4ddd30",
}


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def original_functions(hia_root):
    hia_root = Path(hia_root)
    captured = {}

    def read(name):
        raw = (hia_root / name).read_bytes()
        if name not in FROZEN_INPUTS or identity(raw)["sha256"] != FROZEN_INPUTS[name]:
            raise ValueError("Frozen checkpoint input differs: " + name)
        captured["hia/" + name] = identity(raw)
        return raw

    manifest = json.loads(read("components.json"))

    def functions(name):
        raw = read(name)
        matches = list(FUNCTION.finditer(raw.decode()))
        found = {match[1]: match[0] for match in matches}
        if len(found) != len(matches) or len(matches) != len(re.findall(rb"(?m)^fn ", raw)):
            raise ValueError("Ambiguous frozen function boundary: " + name)
        return found

    result = functions(ENTRY)
    for row in manifest["includes"][ENTRY]:
        dependency = functions(row["source"])
        for name in row["functions"]:
            if name in result:
                raise ValueError("Duplicate frozen checkpoint function: " + name)
            result[name] = dependency[name]
    if set(captured) != {"hia/" + name for name in FROZEN_INPUTS}:
        raise ValueError("Frozen checkpoint source closure differs")
    callees = set(re.findall(r'"function":"([A-Za-z_][A-Za-z_0-9]*)"', "".join(result.values())))
    if not callees <= result.keys():
        raise ValueError("Incomplete frozen checkpoint function closure")
    return result, captured


def change_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Frozen checkpoint edit anchor differs")
    return text.replace(before, after)


def generate(hia_root):
    functions, sources = original_functions(hia_root)
    old = dict(functions)
    ordered = functions["rs_sorted_history"]
    begin = ordered.index("  branch role_typed prior(")
    end = ordered.index("block valid()", begin)
    functions["rs_sorted_history"] = ordered[:begin] + '''  branch role_typed advance(ri,rc,ridx) invalid()
block advance(ai:readbuf,ac:u64,aidx:u64)
  one_step:u64 = const() {"value":1}
  next:u64 = int.add.wrap(aidx,one_step)
  jump loop(ai,ac,next)
''' + ordered[end:]
    functions["rs_has_content"] = change_once(
        functions["rs_has_content"],
        "  branch is_node compare_digest(si,sc,sidx,row) absent()\n",
        '''  branch is_node compare_digest(si,sc,sidx,row) advance(si,sc,sidx)
block advance(ai:readbuf,ac:u64,aidx:u64)
  step:u64 = const() {"value":1}
  next_scan:u64 = int.add.wrap(aidx,step)
  jump loop(ai,ac,next_scan)
''',
    )
    functions["rs_validate"] = change_once(
        functions["rs_validate"],
        '  anchor_nonzero:bool = call(ai,trusted_tip) {"function":"rac_nonzero_digest"}\n'
        '  anchor_current:bool = bool.and(anchor_match,anchor_nonzero)\n'
        '  branch anchor_current events(ai,arows) stale_snapshot()\n',
        '  branch anchor_match events(ai,arows) stale_snapshot()\n',
    )
    entry = functions["f0"]
    entry = change_once(entry,
        "  branch added finalize(so,sw,snapshot_zero) internal()\n"
        "block finalize(fo:mutbuf,fw:mutbuf,final_zero:u64)",
        "  branch added finalize(si,so,sw,snapshot_zero) internal()\n"
        "block finalize(fi:readbuf,fo:mutbuf,fw:mutbuf,final_zero:u64)")
    entry = change_once(entry,
        "  branch complete publish(fo,fw) internal()\n"
        "block publish(published_out:mutbuf,published_work:mutbuf)",
        "  branch complete publish(fi,fo,fw) internal()\n"
        "block publish(published_in:readbuf,published_out:mutbuf,published_work:mutbuf)")
    entry = change_once(entry,
        '  snapshot_at:u64 = const() {"value":32}\n'
        '  _identity:u64 = call(published_work,published_out,snapshot_at) {"function":"sb_copy_digest"}\n',
        '''  history_at:usize = const() {"value":332}
  history_count:u64 = call(published_in,history_at) {"function":"rb_le16"}
  found:bool = call(published_in,history_count) {"function":"rs_has_content"}
  found_one:u64 = const() {"value":1}
  found_zero:u64 = const() {"value":0}
  marker:u64 = select(found,found_one,found_zero)
  flag_at:u64 = const() {"value":32}
  zero_at_40:u64 = const() {"value":40}
  zero_at_48:u64 = const() {"value":48}
  zero_at_56:u64 = const() {"value":56}
  _flag:u64 = call(published_out,flag_at,marker) {"function":"tr_put"}
  _zero_40:u64 = call(published_out,zero_at_40,found_zero) {"function":"tr_put"}
  _zero_48:u64 = call(published_out,zero_at_48,found_zero) {"function":"tr_put"}
  _zero_56:u64 = call(published_out,zero_at_56,found_zero) {"function":"tr_put"}
''')
    functions["f0"] = entry
    body = "hia-asm.v1 hepta.hia.program.v8 trnm_pq_bundle_owned_state_v1\n"
    body += "\n".join(functions.values())
    adapted = [name for name in functions if functions[name] != old[name]]
    if adapted != ["f0", "rs_validate", "rs_sorted_history", "rs_has_content"] or len(functions) != 31:
        raise ValueError("Unexpected owned-state semantic change")
    provenance = {
        "schema": "trnm.pq-bundle-owned-state-source.v1",
        "original_head": ORIGINAL_HEAD,
        "original_entry": "hia/" + ENTRY,
        "inputs": sources,
        "source": identity(body.encode()),
        "function_count": len(functions),
        "unchanged_function_bodies": {
            name: identity(text.encode()) for name, text in functions.items() if text == old[name]
        },
        "adapted_functions": adapted,
        "adapted_function_bodies": {
            name: {"original": identity(old[name].encode()), "owned": identity(functions[name].encode())}
            for name in adapted
        },
        "added_functions": [],
        "old_sources_modified": False,
        "input_bytes": "334 + 33 * history_count",
        "maximum_history_count": 4096,
        "history_roles": [1, 2, 3, 4],
        "history_order": "Preserve the exclusive owner's append order; no sorting or deduplication",
        "content_search": "Scan all rows for matching NodeSoftware content; skip other roles",
        "output_bytes": 64,
        "output_layout": {"0..31": "checkpoint", "32": "HIA history membership bit", "33..63": "zero"},
        "workspace_bytes": 1504,
        "rs_validate_and_business_check_order_unchanged": False,
        "business_check_order_after_private_projection_unchanged": True,
        "private_checkpoint_projection": "Two tips copied from the same exclusive owner must agree; no extra nonzero checkpoint rule",
        "private_owner_projection_only": True,
        "caller_supplied_snapshot_is_authority": False,
        "callback_quorum_integrated": False,
        "accept_bundle_integrated": False,
        "whole_crate_qualified": False,
        "production_activation": False,
    }
    return body, provenance


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hia-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source, provenance = generate(args.hia_root)
    path = args.output / "hia/src/release_bundle" / NAME
    binding = args.output / "hia/platform/pq_release_bundle_v1/state-source-binding.json"
    encoded = json.dumps(provenance, indent=2, sort_keys=True) + "\n"
    if args.check:
        if path.read_bytes() != source.encode() or binding.read_bytes() != encoded.encode():
            raise ValueError("Generated private owned-state source or binding differs")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        binding.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        binding.write_text(encoded)
    print(json.dumps({"source": provenance["source"], "functions": provenance["function_count"]}))


if __name__ == "__main__":
    main()
