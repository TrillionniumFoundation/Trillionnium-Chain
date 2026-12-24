"""Author the private HIA business bindings around one real bundle callback."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path


AUTHORED = '''fn f0(input:readbuf,output:mutbuf,work:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,work:mutbuf)
  size:usize = buffer.len(input)
  zero:usize = const() {"value":0}
  present:bool = compare.gt(size,zero)
  branch present mode(input) bad()
block mode(input:readbuf)
  at:usize = const() {"value":0}
  value:u8 = buffer.load(input,at)
  zero:u8 = const() {"value":0}
  outer:bool = compare.eq(value,zero)
  branch outer outer_call(input) second(input,value)
block outer_call(input:readbuf)
  code:u32 = call(input) {"function":"gb_outer"}
  ret(code)
block second(input:readbuf,value:u8)
  one:u8 = const() {"value":1}
  callback:bool = compare.eq(value,one)
  branch callback callback_call(input) third(input,value)
block callback_call(input:readbuf)
  code:u32 = call(input) {"function":"gb_callback"}
  ret(code)
block third(input:readbuf,value:u8)
  two:u8 = const() {"value":2}
  locator:bool = compare.eq(value,two)
  branch locator locator_call(input) fourth(input,value)
block locator_call(input:readbuf)
  code:u32 = call(input) {"function":"gb_locator"}
  ret(code)
block fourth(input:readbuf,value:u8)
  three:u8 = const() {"value":3}
  consume:bool = compare.eq(value,three)
  branch consume consume_call(input) bad()
block consume_call(input:readbuf)
  code:u32 = call(input) {"function":"gb_consume"}
  ret(code)
block bad()
  code:u32 = const() {"value":104}
  ret(code)
end

fn gb_equal(input:readbuf,left:u64,right:u64,size:u64) -> (bool) effects(read,trap) entry(entry)
block entry(input:readbuf,left:u64,right:u64,size:u64)
  order:u64 = call(input,left,right,size,size) {"function":"sb_compare"}
  equal:u64 = const() {"value":1}
  result:bool = compare.eq(order,equal)
  ret(result)
end

fn gb_outer(input:readbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf)
  size:usize = buffer.len(input)
  need:usize = const() {"value":81}
  exact:bool = compare.eq(size,need)
  branch exact binding(input) bad()
block binding(input:readbuf)
  role_at:u64 = const() {"value":1}
  role:u64 = call(input,role_at) {"function":"tr_read"}
  node:u64 = const() {"value":1}
  expected:u64 = const() {"value":9}
  actual:u64 = const() {"value":41}
  width:u64 = const() {"value":32}
  matches:bool = call(input,expected,actual,width) {"function":"gb_equal"}
  allowed:bool = compare.eq(role,node)
  bound:bool = bool.and(matches,allowed)
  branch bound presence(input) binding_error()
block presence(input:readbuf)
  at:u64 = const() {"value":73}
  present:u64 = call(input,at) {"function":"tr_read"}
  zero:u64 = const() {"value":0}
  exists:bool = compare.ne(present,zero)
  ok:u32 = const() {"value":0}
  missing:u32 = const() {"value":4}
  result:u32 = select(exists,ok,missing)
  ret(result)
block binding_error()
  code:u32 = const() {"value":23}
  ret(code)
block bad()
  code:u32 = const() {"value":104}
  ret(code)
end

fn gb_callback(input:readbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf)
  size:usize = buffer.len(input)
  need:usize = const() {"value":201}
  exact:bool = compare.eq(size,need)
  branch exact identity(input) bad()
block identity(input:readbuf)
  expected:u64 = const() {"value":1}
  actual:u64 = const() {"value":33}
  width:u64 = const() {"value":32}
  same:bool = call(input,expected,actual,width) {"function":"gb_equal"}
  branch same counts(input) refused()
block counts(input:readbuf)
  at:u64 = const() {"value":65}
  count:u64 = call(input,at) {"function":"tr_read"}
  zero:u64 = const() {"value":0}
  max:u64 = const() {"value":16}
  positive:bool = compare.gt(count,zero)
  bounded:bool = compare.le(count,max)
  valid:bool = bool.and(positive,bounded)
  branch valid loop(input,count,zero) refused()
block loop(input:readbuf,count:u64,index:u64)
  done:bool = compare.eq(count,index)
  branch done accepted() signature_size(input,count,index)
block signature_size(input:readbuf,count:u64,index:u64)
  width:u64 = const() {"value":8}
  base:u64 = const() {"value":73}
  off:u64 = int.mul.wrap(index,width)
  at:u64 = int.add.wrap(base,off)
  length:u64 = call(input,at) {"function":"tr_read"}
  expected:u64 = const() {"value":3309}
  same:bool = compare.eq(length,expected)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(index,one)
  branch same loop(input,count,next) refused()
block accepted()
  code:u32 = const() {"value":0}
  ret(code)
block refused()
  code:u32 = const() {"value":24}
  ret(code)
block bad()
  code:u32 = const() {"value":104}
  ret(code)
end

fn gb_locator(input:readbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf)
  size:usize = buffer.len(input)
  need:usize = const() {"value":65}
  exact:bool = compare.eq(size,need)
  branch exact binding(input) bad()
block binding(input:readbuf)
  expected:u64 = const() {"value":1}
  actual:u64 = const() {"value":33}
  width:u64 = const() {"value":32}
  same:bool = call(input,expected,actual,width) {"function":"gb_equal"}
  ok:u32 = const() {"value":0}
  wrong:u32 = const() {"value":24}
  result:u32 = select(same,ok,wrong)
  ret(result)
block bad()
  code:u32 = const() {"value":104}
  ret(code)
end

fn gb_consume(input:readbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf)
  size:usize = buffer.len(input)
  min:usize = const() {"value":457}
  enough:bool = compare.ge(size,min)
  branch enough extent(input,size) bad()
block extent(input:readbuf,size:usize)
  at:u64 = const() {"value":1}
  count:u64 = call(input,at) {"function":"tr_read"}
  max:u64 = const() {"value":16}
  zero:u64 = const() {"value":0}
  positive:bool = compare.gt(count,zero)
  bounded:bool = compare.le(count,max)
  valid:bool = bool.and(positive,bounded)
  branch valid frame(input,size,count) bad()
block frame(input:readbuf,size:usize,count:u64)
  width:u64 = const() {"value":6698}
  base:u64 = const() {"value":457}
  rows:u64 = int.mul.wrap(count,width)
  need:u64 = int.add.wrap(base,rows)
  wide:u64 = int.cast(size) {"mode":"wrap"}
  exact:bool = compare.eq(need,wide)
  branch exact roots(input,count) bad()
block roots(input:readbuf,count:u64)
  expected:u64 = const() {"value":9}
  actual:u64 = const() {"value":41}
  width:u64 = const() {"value":32}
  same:bool = call(input,expected,actual,width) {"function":"gb_equal"}
  branch same messages(input,count) refused()
block messages(input:readbuf,count:u64)
  expected:u64 = const() {"value":73}
  actual:u64 = const() {"value":257}
  width:u64 = const() {"value":184}
  same:bool = call(input,expected,actual,width) {"function":"gb_equal"}
  branch same roles(input,count) refused()
block roles(input:readbuf,count:u64)
  expected_at:u64 = const() {"value":441}
  actual_at:u64 = const() {"value":449}
  expected:u64 = call(input,expected_at) {"function":"tr_read"}
  actual:u64 = call(input,actual_at) {"function":"tr_read"}
  same:bool = compare.eq(expected,actual)
  zero:u64 = const() {"value":0}
  branch same loop(input,count,zero) refused()
block loop(input:readbuf,count:u64,index:u64)
  done:bool = compare.eq(count,index)
  branch done accepted() signature(input,count,index)
block signature(input:readbuf,count:u64,index:u64)
  width:u64 = const() {"value":6698}
  base:u64 = const() {"value":457}
  half:u64 = const() {"value":3349}
  offset:u64 = int.mul.wrap(index,width)
  expected:u64 = int.add.wrap(base,offset)
  actual:u64 = int.add.wrap(expected,half)
  same:bool = call(input,expected,actual,half) {"function":"gb_equal"}
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(index,one)
  branch same loop(input,count,next) refused()
block accepted()
  code:u32 = const() {"value":0}
  ret(code)
block refused()
  code:u32 = const() {"value":22}
  ret(code)
block bad()
  code:u32 = const() {"value":104}
  ret(code)
end
'''


def generate(hia_root):
    helper = Path(__file__).with_name("generate_release_unsigned_full_v1.py")
    spec = importlib.util.spec_from_file_location("guard_source_helpers", helper)
    shared = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    frozen, inputs = shared.original_functions(hia_root)
    added = [shared.unique_blocks(match[0]) for match in shared.FUNCTION.finditer(AUTHORED)]
    source = "hia-asm.v1 hepta.hia.program.v8 trnm_pq_bundle_guard_v1\n"
    source += "\n".join(added + [frozen["tr_read"], frozen["sb_compare"]])
    binding = {"schema": "trnm.pq-bundle-private-guard-source.v1", "inputs": inputs,
        "unchanged_function_bodies": {name: shared.identity(frozen[name].encode()) for name in ("tr_read", "sb_compare")},
        "added_functions": [match[1] for match in shared.FUNCTION.finditer(AUTHORED)],
        "source": shared.identity(source.encode()), "old_sources_modified": False,
        "private_same_call_projection_only": True, "external_quorum_token": False,
        "actual_signed_execution_qualified": False, "production_activation": False}
    return source, binding


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hia-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source, binding = generate(args.hia_root)
    code = args.output / "hia/src/release_bundle/pq_bundle_guard_v1.hepta"
    contract = args.output / "hia/platform/pq_release_bundle_v1/guard-source-binding.json"
    encoded = json.dumps(binding, indent=2, sort_keys=True) + "\n"
    if args.check:
        if code.read_text() != source or contract.read_text() != encoded:
            raise ValueError("Generated private guard differs")
    else:
        code.parent.mkdir(parents=True, exist_ok=True)
        contract.parent.mkdir(parents=True, exist_ok=True)
        code.write_text(source)
        contract.write_text(encoded)
    print(json.dumps(binding["source"], sort_keys=True))


if __name__ == "__main__":
    main()
