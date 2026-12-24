"""Author self-contained, wide-count V0 unsigned HIA; no runtime Python logic."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

FROZEN_COMPONENTS = "ddac130097d10d3cde9a4e4ceb3b78d0d15a787595834978003aad3a5157d8cd"
ENTRY = "src/release_bundle/unsigned_candidate_256.hepta"
NAME = "release_unsigned_full_v1.hepta"
FUNCTION = re.compile(r"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def original_functions(hia_root):
    hia_root = Path(hia_root)
    manifest = (hia_root / "components.json").read_bytes()
    if identity(manifest)["sha256"] != FROZEN_COMPONENTS:
        raise ValueError("Frozen component graph differs")
    includes = json.loads(manifest)["includes"]
    source_ids = {"hia/components.json": identity(manifest)}
    own = {}

    def read(name):
        if name not in own:
            raw = (hia_root / name).read_bytes()
            source_ids["hia/" + name] = identity(raw)
            found = {m[1]: m[0] for m in FUNCTION.finditer(raw.decode())}
            if len(found) != len(re.findall(rb"(?m)^fn ", raw)):
                raise ValueError("Ambiguous HIA functions: " + name)
            own[name] = found
        return own[name]

    result = dict(read(ENTRY))
    for row in includes[ENTRY]:
        dependency = read(row["source"])
        for name in row["functions"]:
            if name in result:
                raise ValueError("Duplicate frozen function: " + name)
            result[name] = dependency[name]
    return result, source_ids


ENTRY_PREFIX = '''fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  extent:usize = buffer.len(input)
  minimum:usize = const() {"value":1107}
  enough:bool = compare.ge(extent,minimum)
  branch enough header(input,output,scratch,extent) malformed()
block header(hi:readbuf,ho:mutbuf,hw:mutbuf,extent:usize)
  magic_at:u64 = const() {"value":1067}
  magic:u64 = call(hi,magic_at) {"function":"tr_read"}
  expected_magic:u64 = const() {"value":MAGIC_VALUE}
  magic_ok:bool = compare.eq(magic,expected_magic)
  n_at:usize = const() {"value":0}
  v_at:usize = const() {"value":2}
  name:u64 = call(hi,n_at) {"function":"rb_le16"}
  version:u64 = call(hi,v_at) {"function":"rb_le16"}
  max_name:u64 = const() {"value":512}
  max_version:u64 = const() {"value":256}
  name_ok:bool = compare.le(name,max_name)
  version_ok:bool = compare.le(version,max_version)
  text_ok:bool = bool.and(name_ok,version_ok)
  shape_ok:bool = bool.and(text_ok,magic_ok)
  dirty_at:usize = const() {"value":298}
  dirty:u8 = buffer.load(hi,dirty_at)
  max_bool:u8 = const() {"value":1}
  bool_ok:bool = compare.le(dirty,max_bool)
  good:bool = bool.and(shape_ok,bool_ok)
  branch good wide_counts(hi,ho,hw,extent,name,version) malformed()
block wide_counts(ci:readbuf,co:mutbuf,cw:mutbuf,extent:usize,name:u64,version:u64)
  art_at:u64 = const() {"value":1075}
  pkg_at:u64 = const() {"value":1083}
  req_at:u64 = const() {"value":1091}
  build_at:u64 = const() {"value":1099}
  a:u64 = call(ci,art_at) {"function":"tr_read"}
  p:u64 = call(ci,pkg_at) {"function":"tr_read"}
  r:u64 = call(ci,req_at) {"function":"tr_read"}
  c:u64 = call(ci,build_at) {"function":"tr_read"}
  start:u64 = const() {"value":1107}
  size:u64 = int.cast(extent) {"mode":"wrap"}
  remain:u64 = int.sub.checked(size,start)
  width:u64 = const() {"value":877}
  bound:u64 = int.div.checked(remain,width)
  fits:bool = compare.le(a,bound)
  branch fits wide_artifacts(ci,co,cw,name,version,a,p,r,c,start,size) malformed()
block wide_artifacts(ai:readbuf,ao:mutbuf,aw:mutbuf,n:u64,v:u64,a:u64,p:u64,r:u64,c:u64,ast:u64,size:u64)
  width:u64 = const() {"value":877}
  bytes:u64 = int.mul.checked(a,width)
  pst:u64 = int.add.checked(ast,bytes)
  remain:u64 = int.sub.checked(size,pst)
  pwidth:u64 = const() {"value":1351}
  bound:u64 = int.div.checked(remain,pwidth)
  fits:bool = compare.le(p,bound)
  branch fits wide_packages(ai,ao,aw,n,v,a,p,r,c,ast,pst,size) malformed()
block wide_packages(pi:readbuf,po:mutbuf,pw:mutbuf,n:u64,v:u64,a:u64,p:u64,r:u64,c:u64,ast:u64,pst:u64,size:u64)
  width:u64 = const() {"value":1351}
  bytes:u64 = int.mul.checked(p,width)
  kst:u64 = int.add.checked(pst,bytes)
  remain:u64 = int.sub.checked(size,kst)
  kwidth:u64 = const() {"value":772}
  bound:u64 = int.div.checked(remain,kwidth)
  fits:bool = compare.le(r,bound)
  branch fits wide_required(pi,po,pw,n,v,a,p,r,c,ast,pst,kst,size) malformed()
block wide_required(ri:readbuf,ro:mutbuf,rw:mutbuf,n:u64,v:u64,a:u64,p:u64,r:u64,c:u64,ast:u64,pst:u64,kst:u64,size:u64)
  width:u64 = const() {"value":772}
  bytes:u64 = int.mul.checked(r,width)
  fixed:u64 = int.add.checked(kst,bytes)
  remain:u64 = int.sub.checked(size,fixed)
  fixed_bytes:u64 = const() {"value":320}
  fits:bool = compare.ge(remain,fixed_bytes)
  branch fits wide_builder(ri,ro,rw,n,v,a,p,c,ast,pst,kst,fixed,size) malformed()
block wide_builder(bi:readbuf,bo:mutbuf,bw:mutbuf,n:u64,v:u64,a:u64,p:u64,c:u64,ast:u64,pst:u64,kst:u64,fixed:u64,size:u64)
  fixed_bytes:u64 = const() {"value":320}
  rows:u64 = int.add.checked(fixed,fixed_bytes)
  remain:u64 = int.sub.checked(size,rows)
  width:u64 = const() {"value":578}
  bound:u64 = int.div.checked(remain,width)
  fits:bool = compare.le(c,bound)
  branch fits wide_extent(bi,bo,bw,n,v,a,p,c,ast,pst,kst,fixed,rows,size,remain) malformed()
block wide_extent(ei:readbuf,eo:mutbuf,ew:mutbuf,n:u64,v:u64,a:u64,p:u64,c:u64,ast:u64,pst:u64,kst:u64,fixed:u64,rows:u64,size:u64,remain:u64)
  width:u64 = const() {"value":578}
  bytes:u64 = int.mul.checked(c,width)
  exact:bool = compare.eq(bytes,remain)
  branch exact wide_prepare(ei,eo,ew,n,v,a,p,c,ast,pst,kst,fixed,rows,size) malformed()
block wide_prepare(pi:readbuf,po:mutbuf,pw:mutbuf,n:u64,v:u64,a:u64,p:u64,c:u64,ast:u64,pst:u64,kst:u64,fixed:u64,rows:u64,size:u64)
  ready:u32 = call(pw,a,p,c) {"function":"full_prepare"}
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(ready,zero)
  branch okay wire(pi,po,pw,n,v,a,p,ast,pst,kst,fixed,c,fixed,rows,size) refused(ready)
'''.replace("MAGIC_VALUE", str(int.from_bytes(b"RBFULL01", "little")))


HELPERS = '''fn full_need(a:u64,p:u64,c:u64) -> (u64) effects(trap) entry(entry)
block entry(a:u64,p:u64,c:u64)
  ap:bool = compare.gt(a,p)
  first:u64 = select(ap,a,p)
  cp:bool = compare.gt(c,first)
  n:u64 = select(cp,c,first)
  width:u64 = const() {"value":48}
  fixed:u64 = const() {"value":3232}
  bytes:u64 = int.mul.checked(n,width)
  need:u64 = int.add.checked(bytes,fixed)
  ret(need)
end

fn full_prepare(work:mutbuf,a:u64,p:u64,c:u64) -> (u32) effects(read,write,trap) entry(entry)
block entry(work:mutbuf,a:u64,p:u64,c:u64)
  need:u64 = call(a,p,c) {"function":"full_need"}
  length:usize = buffer.len(work)
  have:u64 = int.cast(length) {"mode":"wrap"}
  enough:bool = compare.ge(have,need)
  branch enough layout(work,a,p,c,need) short()
block layout(w:mutbuf,a:u64,p:u64,c:u64,need:u64)
  ap:bool = compare.gt(a,p)
  first:u64 = select(ap,a,p)
  cp:bool = compare.gt(c,first)
  n:u64 = select(cp,c,first)
  transcript_base:u64 = const() {"value":3072}
  digest:u64 = const() {"value":32}
  index:u64 = const() {"value":8}
  digests:u64 = int.mul.checked(n,digest)
  indices:u64 = int.mul.checked(n,index)
  bank_a:u64 = int.add.checked(transcript_base,digests)
  bank_b:u64 = int.add.checked(bank_a,indices)
  retained:u64 = int.add.checked(bank_b,indices)
  n_at:u64 = const() {"value":2720}
  a_at:u64 = const() {"value":2728}
  b_at:u64 = const() {"value":2736}
  retain_at:u64 = const() {"value":2744}
  need_at:u64 = const() {"value":2752}
  _n:u64 = call(w,n_at,n) {"function":"tr_put"}
  _a:u64 = call(w,a_at,bank_a) {"function":"tr_put"}
  _b:u64 = call(w,b_at,bank_b) {"function":"tr_put"}
  _r:u64 = call(w,retain_at,retained) {"function":"tr_put"}
  _s:u64 = call(w,need_at,need) {"function":"tr_put"}
  result:u32 = const() {"value":0}
  ret(result)
block short()
  result:u32 = const() {"value":102}
  ret(result)
end

fn full_slot(work:mutbuf,offset:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(work:mutbuf,offset:u64)
  position:u64 = const() {"value":2744}
  base:u64 = call(work,position) {"function":"tr_get"}
  value:u64 = int.add.checked(base,offset)
  ret(value)
end
'''


def change_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Frozen HIA edit anchor differs: " + before[:100])
    return text.replace(before, after)


def unique_blocks(text):
    """Give authored block values function-wide SSA names, preserving labels."""
    chunks = re.split(r"(?m)(?=^block )", text)
    first = None
    transformed = []
    for index, chunk in enumerate(chunks[1:]):
        header = chunk.splitlines()[0]
        declarations = re.findall(r"(?<![A-Za-z_0-9])(\w+):(?:readbuf|mutbuf|usize|u64|u32|u8|bool)", header)
        declarations += re.findall(r"(?m)^  (\w+):(?:readbuf|mutbuf|usize|u64|u32|u8|bool) =", chunk)
        mapping = {name: f"full_b{index}_{name}" for name in declarations}
        if len(mapping) != len(declarations):
            raise ValueError("Duplicate authored SSA value")
        def rename(match):
            token = match[0]
            return token if token.startswith('"') else mapping.get(token, token)
        pattern = r'"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*'
        transformed.append(re.sub(pattern, rename, chunk))
        if first is None:
            first = re.sub(pattern, rename, chunks[0])
    return first + "".join(transformed)


def workspace_constants(body):
    current_work = None
    result = []
    for line in body.splitlines():
        if line.startswith("block "):
            parameters = re.findall(r"([A-Za-z_][A-Za-z_0-9]*):mutbuf", line)
            current_work = parameters[-1] if parameters else None
        match = re.fullmatch(r'  (\w+):u64 = const\(\) \{"value":(12288|14336|16352|16384|16416|16448|16480|16512)\}', line)
        if not match:
            result.append(line)
            continue
        if current_work is None:
            raise ValueError("No workspace for relocated constant: " + line)
        variable, old = match[1], int(match[2])
        if old in (12288, 14336):
            offset = 2728 if old == 12288 else 2736
            result.extend([f'  {variable}_slot:u64 = const() {{"value":{offset}}}',
                           f'  {variable}:u64 = call({current_work},{variable}_slot) {{"function":"tr_get"}}'])
        elif old == 16352:
            result.extend([f'  {variable}_zero:u64 = const() {{"value":0}}',
                           f'  {variable}_base:u64 = call({current_work},{variable}_zero) {{"function":"full_slot"}}',
                           f'  {variable}_width:u64 = const() {{"value":32}}',
                           f'  {variable}:u64 = int.sub.checked({variable}_base,{variable}_width)'])
        else:
            offset = old - 16384
            result.extend([f'  {variable}_offset:u64 = const() {{"value":{offset}}}',
                           f'  {variable}:u64 = call({current_work},{variable}_offset) {{"function":"full_slot"}}'])
    return "\n".join(result) + "\n"


def generate(hia_root):
    functions, sources = original_functions(hia_root)
    old = dict(functions)
    entry = functions["f0"]
    entry = unique_blocks(ENTRY_PREFIX) + entry[entry.index("block wire("):]
    entry = change_once(entry,
        '  valid:bool = call(fi,fc,ff) {"function":"prov_fixed_valid_at"}',
        '  fields_valid:bool = call(fi,fc,ff) {"function":"prov_fixed_valid_at"}\n'
        '  maximum_build:u64 = const() {"value":100000}\n'
        '  count_valid:bool = compare.le(fc,maximum_build)\n'
        '  valid:bool = bool.and(fields_valid,count_valid)')
    entry = change_once(entry, '  min_work:usize = const() {"value":16544}',
        '  needed:u64 = call(ca,cp,cc) {"function":"full_need"}\n'
        '  min_work:usize = int.cast(needed) {"mode":"wrap"}')
    functions["f0"] = entry
    functions["uc256_check"] = change_once(functions["uc256_check"],
        '  b3_min:usize = const() {"value":16544}',
        '  b3_min:usize = const() {"value":2760}')
    functions["uc256_check"] = change_once(functions["uc256_check"],
        'call(b6_p) {"function":"uc256_final_bank"}',
        'call(b6_w,b6_p) {"function":"uc256_final_bank"}')
    functions["uc256_final_bank"] = change_once(functions["uc256_final_bank"],
        'fn uc256_final_bank(b29_n:u64) -> (u64) effects() entry(entry)\nblock entry(b29_n:u64)',
        'fn uc256_final_bank(b29_w:mutbuf,b29_n:u64) -> (u64) effects(read,write,trap) entry(entry)\nblock entry(b29_w:mutbuf,b29_n:u64)')
    functions["up_header"] = change_once(functions["up_header"],
        '  rosters:bool = bool.and(art_present,sbom_present)',
        '  has_rosters:bool = bool.and(art_present,sbom_present)\n'
        '  max_art:u64 = const() {"value":4096}\n'
        '  max_pkg:u64 = const() {"value":100000}\n'
        '  art_count_valid:bool = compare.le(art,max_art)\n'
        '  pkg_count_valid:bool = compare.le(pkg,max_pkg)\n'
        '  counts_valid:bool = bool.and(art_count_valid,pkg_count_valid)\n'
        '  rosters:bool = bool.and(has_rosters,counts_valid)')
    functions["sb_hash_transcript"] = change_once(functions["sb_hash_transcript"],
        '  status:u64 = call(work,start,size) {"function":"tr_sha_update_work"}',
        '  status:u64 = call(work,start,size,size) {"function":"tr_sha_update_work_limit"}')
    functions["sb_hash_transcript"] = change_once(functions["sb_hash_transcript"],
        '  branch written finish(work) refused(status)\n'
        'block finish(state:mutbuf)\n'
        '  done:u64 = call(state) {"function":"tr_sha_final"}',
        '  branch written finish(work,size) refused(status)\n'
        'block finish(state:mutbuf,limit:u64)\n'
        '  done:u64 = call(state,limit) {"function":"tr_sha_final_limit"}')
    for name in ("f0", "uc256_sort", "uc256_final_bank", "uc128_fold", "uc128_derive", "uc_match_links", "uc_hash_bundle"):
        functions[name] = workspace_constants(functions[name])
    body = "hia-asm.v1 hepta.hia.program.v8 trnm_release_unsigned_full_v1\n"
    helper_text = "\n".join(unique_blocks(match[0]) for match in FUNCTION.finditer(HELPERS))
    body += "\n".join(functions.values()) + "\n" + helper_text
    provenance = {
        "schema": "trnm.release-unsigned-full-source.v1", "inputs": sources,
        "unchanged_function_bodies": {name: identity(text.encode()) for name, text in functions.items() if text == old[name]},
        "adapted_functions": [name for name in functions if functions[name] != old[name]],
        "added_functions": ["full_need", "full_prepare", "full_slot"],
        "source": identity(body.encode()), "old_sources_modified": False,
        "maximum_artifacts": 4096, "maximum_packages": 100000,
        "maximum_build_inputs": 100000, "required_package_count_limit": None,
        "workspace": "3232 + 48 * max(artifacts, packages, build_inputs)",
        "unsigned_only": True, "callback_quorum_integrated": False,
        "whole_crate_qualified": False, "production_activation": False,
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
    contract = args.output / "hia/platform/release_unsigned_full_v1/source-binding.json"
    encoded = json.dumps(provenance, indent=2, sort_keys=True) + "\n"
    if args.check:
        if path.read_text() != source or contract.read_text() != encoded:
            raise ValueError("Generated wide-count HIA source differs")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        contract.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        contract.write_text(encoded)
    print(json.dumps({"source": provenance["source"], "functions": len(provenance["unchanged_function_bodies"]) + len(provenance["adapted_functions"]) + 3}))


if __name__ == "__main__":
    main()
