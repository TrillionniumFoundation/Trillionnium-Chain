"""Bind private ML-DSA-65 key preparation and cached verification to frozen HIA.

Generation and source checks are not signature execution or owner qualification.
The locked original Rust package supplies the precise cache contract, not code
copied into the HIA mathematical implementation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile
import tomllib

ORIGINAL_HEAD = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
CRATE_SHA = "add6b9d92e496f16f4526d68ff29da1483aba4b119baeab8bed3b9e3544a6f3d"
FUNCTION = re.compile(r"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")
CALL = re.compile(r'"function":"([A-Za-z_][A-Za-z_0-9]*)"')
CACHE_BYTES = 36992
WORK_BYTES = 32768
PREPARE_NAME = "ml_dsa65_prepared_key_v1"
VERIFY_NAME = "ml_dsa65_cached_verify_v1"
BINDING_PATH = "hia/platform/pq_release_bundle_prepared_v1/cache-source-binding.json"
PINNED = {
    "hia/src/crypto/ml_dsa.hepta": "783dbcdd70bbf64c7a1f9f3ed14df78762d21b212be0671b12bc76abc8522358",
    "hia/src/crypto/ml_dsa_owner.hepta": "596b66b565ca27fc3479379ccb8440207adffc182a7fd796267ea8699cba2a05",
    "hia/src/crypto/ml_dsa_poly.hepta": "95997b9573cd8b23c78358796531bb2fd7512d0e6e8f4c7123c9966573c5b3e2",
    "hia/src/crypto/keccak_stream.hepta": "c385ce2f0625fcf5be69150c8bea2c67639720fae259b4a29b563287c8a904ea",
    "hia/src/crypto/pq_frame.hepta": "8f2d27766e7cfec3db30d01ee20bf681b3ccc8cb80a741c9f86a61b9ad0b746e",
    "hia/src/crypto/sha256_stream.hepta": "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
    "hia/src/crypto/pq_auth_owner.hepta": "f32a87be2c8f6aee783cdde4975b1b1e15e39525dd0d791a4d10507dbdb6f32c",
    "trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs": "536270dab4fd54a243a10c90eff2a4269911ad1537196dc937b6e3a33082929b",
    "trillionnium/crates/trnm-release-bundle/src/pq_release.rs": "eb17390e1d16fe7fa82c773c0ed81004374687469f6081a2ad5ce9bd7d87ac9b",
    "trillionnium/Cargo.lock": "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f",
}
CONTRACT_MEMBERS = {
    "ml-dsa-0.1.1/src/verifying.rs": "966ac3d6f20db9c200755302fce29826211eed2a03a99a7c214fc12cad678eca",
    "ml-dsa-0.1.1/src/param.rs": "380a16fbb93ef547bc6a51b79eb6b4af90f81523712e38c4844f4d0918181623",
    "ml-dsa-0.1.1/src/ntt.rs": "6461fa2933c816906a9baae09df8b6f989a2e9e058fd7607cdc7c8951100af06",
    "ml-dsa-0.1.1/src/algebra.rs": "2c5c902059ced62998f707f78dd1d2e2be83765b9de5b8722223d5bbb94c7238",
    "ml-dsa-0.1.1/src/sampling.rs": "daaa1ab98853f43087e6977565e96e295c0b6304420700219d6e0aa20dc4ddf2",
}

PREPARE = '''fn f0(input:readbuf,cache:mutbuf,work:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,cache:mutbuf,work:mutbuf)
  input_size:usize = buffer.len(input)
  expected:usize = const() {"value":2014}
  exact:bool = compare.eq(input_size,expected)
  branch exact tag_check(input,cache,work) malformed()
block tag_check(input:readbuf,cache:mutbuf,work:mutbuf)
  start:u64 = const() {"value":0}
  actual:u64 = call(input,start) {"function":"md_read64"}
  expected:u64 = const() {"value":@PREPARE_TAG@}
  exact:bool = compare.eq(actual,expected)
  branch exact capacity_check(input,cache,work) malformed()
block capacity_check(input:readbuf,cache:mutbuf,work:mutbuf)
  cache_size:usize = buffer.len(cache)
  work_size:usize = buffer.len(work)
  cache_need:usize = const() {"value":36992}
  work_need:usize = const() {"value":32768}
  cache_fits:bool = compare.ge(cache_size,cache_need)
  work_fits:bool = compare.ge(work_size,work_need)
  enough:bool = bool.and(cache_fits,work_fits)
  branch enough initialize(input,cache,work) short()
block initialize(input:readbuf,cache:mutbuf,work:mutbuf)
  start:usize = const() {"value":0}
  cache_size:usize = const() {"value":36992}
  work_size:usize = const() {"value":32768}
  zero:u8 = const() {"value":0}
  _ = buffer.fill_range(cache,start,cache_size,zero)
  _ = buffer.fill_range(work,start,work_size,zero)
  code:u64 = call(input,cache,work) {"function":"pc_prepare"}
  okay:u64 = const() {"value":0}
  success:bool = compare.eq(code,okay)
  branch success clear_work(work,code) invalidate(cache,work,code)
block invalidate(cache:mutbuf,work:mutbuf,code:u64)
  start:usize = const() {"value":0}
  extent:usize = const() {"value":36992}
  zero:u8 = const() {"value":0}
  _ = buffer.fill_range(cache,start,extent,zero)
  jump clear_work(work,code)
block clear_work(work:mutbuf,code:u64)
  start:usize = const() {"value":0}
  extent:usize = const() {"value":32768}
  zero:u8 = const() {"value":0}
  _ = buffer.fill_range(work,start,extent,zero)
  result:u32 = int.cast(code) {"mode":"wrap"}
  ret(result)
block malformed()
  code:u32 = const() {"value":100}
  ret(code)
block short()
  code:u32 = const() {"value":102}
  ret(code)
end

fn pc_prepare(input:readbuf,cache:mutbuf,work:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(input:readbuf,cache:mutbuf,work:mutbuf)
  spki:u64 = const() {"value":40}
  size:u64 = const() {"value":1974}
  code:u64 = call(input,spki,size,work) {"function":"pf_key_id"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay compare_pin(input,cache,work) fail(code)
block compare_pin(input:readbuf,cache:mutbuf,work:mutbuf)
  equal:bool = call(input,work) {"function":"pc_pin"}
  branch equal prepare_tr(input,cache,work) wrong_pin()
block prepare_tr(input:readbuf,cache:mutbuf,work:mutbuf)
  from:u64 = const() {"value":8}
  to:u64 = const() {"value":16}
  size:u64 = const() {"value":32}
  copied:u64 = call(input,from,cache,to,size) {"function":"md_copy"}
  code:u64 = call(input,cache,work) {"function":"pc_tr"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay prepare_matrix(input,cache,work) fail(code)
block prepare_matrix(input:readbuf,cache:mutbuf,work:mutbuf)
  code:u64 = call(input,cache,work) {"function":"pc_prepare_matrix"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay prepare_t1(input,cache,work) fail(code)
block prepare_t1(input:readbuf,cache:mutbuf,work:mutbuf)
  code:u64 = call(input,cache,work) {"function":"pc_prepare_t1"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay commit_cache(cache) fail(code)
block commit_cache(cache:mutbuf)
  at_param:usize = const() {"value":8}
  param:u64 = const() {"value":65}
  wrote_param:u32 = call(cache,at_param,param) {"function":"kf_store64"}
  at_size:usize = const() {"value":48}
  size:u64 = const() {"value":36992}
  wrote_size:u32 = call(cache,at_size,size) {"function":"kf_store64"}
  at_version:usize = const() {"value":56}
  version:u64 = const() {"value":1}
  wrote_version:u32 = call(cache,at_version,version) {"function":"kf_store64"}
  at_tag:usize = const() {"value":0}
  tag:u64 = const() {"value":@CACHE_TAG@}
  wrote_tag:u32 = call(cache,at_tag,tag) {"function":"kf_store64"}
  okay:u64 = const() {"value":0}
  ret(okay)
block wrong_pin()
  code:u64 = const() {"value":3}
  ret(code)
block fail(code:u64)
  ret(code)
end

fn pc_pin(input:readbuf,work:mutbuf) -> (bool) effects(read,trap) entry(entry)
block entry(input:readbuf,work:mutbuf)
  zero:u64 = const() {"value":0}
  jump scan(input,work,zero,zero)
block scan(input:readbuf,work:mutbuf,index:u64,difference:u64)
  count:u64 = const() {"value":32}
  more:bool = compare.lt(index,count)
  branch more compare_byte(input,work,index,difference) finish(difference)
block compare_byte(input:readbuf,work:mutbuf,index:u64,difference:u64)
  expected_base:u64 = const() {"value":8}
  digest_base:u64 = const() {"value":1168}
  expected_at:u64 = int.add.wrap(expected_base,index)
  digest_at:u64 = int.add.wrap(digest_base,index)
  expected_offset:usize = int.cast(expected_at) {"mode":"wrap"}
  digest_offset:usize = int.cast(digest_at) {"mode":"wrap"}
  expected_byte:u8 = buffer.load(input,expected_offset)
  digest_byte:u8 = buffer.load(work,digest_offset)
  xor_byte:u8 = bit.xor(expected_byte,digest_byte)
  xor_value:u64 = int.cast(xor_byte) {"mode":"wrap"}
  next_difference:u64 = bit.or(difference,xor_value)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(index,one)
  jump scan(input,work,next,next_difference)
block finish(difference:u64)
  zero:u64 = const() {"value":0}
  equal:bool = compare.eq(difference,zero)
  ret(equal)
end

fn pc_copy_between(source:mutbuf,start:u64,target:mutbuf,destination:u64,size:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(source:mutbuf,start:u64,target:mutbuf,destination:u64,size:u64)
  reader:readbuf = borrow.read(source)
  result:u64 = call(reader,start,target,destination,size) {"function":"md_copy"}
  _ = loan.end(reader)
  ret(result)
end

fn pc_tr(input:readbuf,cache:mutbuf,work:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(input:readbuf,cache:mutbuf,work:mutbuf)
  mode:u32 = const() {"value":6}
  initialized:u32 = call(work,mode) {"function":"keccak_init"}
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(initialized,zero)
  branch okay absorb_pk(input,cache,work) fail()
block absorb_pk(input:readbuf,cache:mutbuf,work:mutbuf)
  begin:usize = const() {"value":62}
  end:usize = const() {"value":2014}
  absorbed:u32 = call(work,input,begin,end) {"function":"keccak_update"}
  expected:u32 = const() {"value":1952}
  okay:bool = compare.eq(absorbed,expected)
  branch okay finalize_pk(cache,work) fail()
block finalize_pk(cache:mutbuf,work:mutbuf)
  finalized:u32 = call(work) {"function":"keccak_finalize"}
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(finalized,zero)
  branch okay squeeze_tr(cache,work) fail()
block squeeze_tr(cache:mutbuf,work:mutbuf)
  at:u64 = const() {"value":512}
  count:u64 = const() {"value":64}
  code:u64 = call(work,at,count) {"function":"md_squeeze_work"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay retain_tr(cache,work) fail()
block retain_tr(cache:mutbuf,work:mutbuf)
  from:u64 = const() {"value":512}
  to:u64 = const() {"value":64}
  count:u64 = const() {"value":64}
  result:u64 = call(work,from,cache,to,count) {"function":"pc_copy_between"}
  ret(result)
block fail()
  code:u64 = const() {"value":9}
  ret(code)
end

fn pc_prepare_matrix(input:readbuf,cache:mutbuf,work:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(input:readbuf,cache:mutbuf,work:mutbuf)
  zero:u64 = const() {"value":0}
  jump row_loop(input,cache,work,zero)
block row_loop(input:readbuf,cache:mutbuf,work:mutbuf,row:u64)
  rows:u64 = const() {"value":6}
  more:bool = compare.lt(row,rows)
  branch more begin_columns(input,cache,work,row) finish()
block begin_columns(input:readbuf,cache:mutbuf,work:mutbuf,row:u64)
  zero:u64 = const() {"value":0}
  jump column_loop(input,cache,work,row,zero)
block column_loop(input:readbuf,cache:mutbuf,work:mutbuf,row:u64,column:u64)
  columns:u64 = const() {"value":5}
  more:bool = compare.lt(column,columns)
  branch more expand_polynomial(input,cache,work,row,column) next_row(input,cache,work,row)
block expand_polynomial(input:readbuf,cache:mutbuf,work:mutbuf,row:u64,column:u64)
  public_key:u64 = const() {"value":62}
  code:u64 = call(input,public_key,work,row,column) {"function":"md_sample_a"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay retain_polynomial(input,cache,work,row,column) fail(code)
block retain_polynomial(input:readbuf,cache:mutbuf,work:mutbuf,row:u64,column:u64)
  columns:u64 = const() {"value":5}
  row_index:u64 = int.mul.wrap(row,columns)
  index:u64 = int.add.wrap(row_index,column)
  width:u64 = const() {"value":1024}
  offset:u64 = int.mul.wrap(index,width)
  base:u64 = const() {"value":128}
  destination:u64 = int.add.wrap(base,offset)
  temporary:u64 = const() {"value":3072}
  copied:u64 = call(work,temporary,cache,destination,width) {"function":"pc_copy_between"}
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(column,one)
  jump column_loop(input,cache,work,row,next)
block next_row(input:readbuf,cache:mutbuf,work:mutbuf,row:u64)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(row,one)
  jump row_loop(input,cache,work,next)
block finish()
  code:u64 = const() {"value":0}
  ret(code)
block fail(code:u64)
  ret(code)
end

fn pc_prepare_t1(input:readbuf,cache:mutbuf,work:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(input:readbuf,cache:mutbuf,work:mutbuf)
  zero:u64 = const() {"value":0}
  jump row_loop(input,cache,work,zero)
block row_loop(input:readbuf,cache:mutbuf,work:mutbuf,row:u64)
  rows:u64 = const() {"value":6}
  more:bool = compare.lt(row,rows)
  branch more transform_row(input,cache,work,row) finish()
block transform_row(input:readbuf,cache:mutbuf,work:mutbuf,row:u64)
  public_key:u64 = const() {"value":62}
  code:u64 = call(input,public_key,work,row) {"function":"md_t1_row"}
  zero:u64 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay retain_row(input,cache,work,row) fail(code)
block retain_row(input:readbuf,cache:mutbuf,work:mutbuf,row:u64)
  width:u64 = const() {"value":1024}
  offset:u64 = int.mul.wrap(row,width)
  cache_base:u64 = const() {"value":30848}
  destination:u64 = int.add.wrap(cache_base,offset)
  work_base:u64 = const() {"value":20480}
  source:u64 = int.add.wrap(work_base,offset)
  copied:u64 = call(work,source,cache,destination,width) {"function":"pc_copy_between"}
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(row,one)
  jump row_loop(input,cache,work,next)
block finish()
  code:u64 = const() {"value":0}
  ret(code)
block fail(code:u64)
  ret(code)
end
'''

VERIFY = '''fn f0(cache:readbuf,packet:mutbuf,work:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(cache:readbuf,packet:mutbuf,work:mutbuf)
  size:usize = buffer.len(work)
  needed:usize = const() {"value":32768}
  fits:bool = compare.ge(size,needed)
  branch fits prepare_work(cache,packet,work) short()
block prepare_work(cache:readbuf,packet:mutbuf,work:mutbuf)
  start:usize = const() {"value":0}
  size:usize = const() {"value":32768}
  zero:u8 = const() {"value":0}
  _ = buffer.fill_range(work,start,size,zero)
  reader:readbuf = borrow.read(packet)
  result:u32 = call(cache,reader,work) {"function":"pc_verify_input"}
  _ = loan.end(reader)
  _ = buffer.fill_range(work,start,size,zero)
  ret(result)
block short()
  code:u32 = const() {"value":102}
  ret(code)
end

fn pc_verify_input(cache:readbuf,input:readbuf,work:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(cache:readbuf,input:readbuf,work:mutbuf)
  cache_size:usize = buffer.len(cache)
  packet_size:usize = buffer.len(input)
  cache_need:usize = const() {"value":36992}
  packet_min:usize = const() {"value":3365}
  packet_max:usize = const() {"value":1048576}
  cache_fits:bool = compare.ge(cache_size,cache_need)
  packet_fits:bool = compare.ge(packet_size,packet_min)
  packet_bounded:bool = compare.le(packet_size,packet_max)
  packet_valid:bool = bool.and(packet_fits,packet_bounded)
  enough:bool = bool.and(cache_fits,packet_valid)
  branch enough tag_check(cache,input,work,packet_size) malformed()
block tag_check(cache:readbuf,input:readbuf,work:mutbuf,packet_size:usize)
  start:u64 = const() {"value":0}
  cache_actual:u64 = call(cache,start) {"function":"md_read64"}
  packet_actual:u64 = call(input,start) {"function":"md_read64"}
  cache_expected:u64 = const() {"value":@CACHE_TAG@}
  packet_expected:u64 = const() {"value":@VERIFY_TAG@}
  cache_match:bool = compare.eq(cache_actual,cache_expected)
  packet_match:bool = compare.eq(packet_actual,packet_expected)
  both:bool = bool.and(cache_match,packet_match)
  branch both cache_fields(cache,input,work,packet_size) malformed()
block cache_fields(cache:readbuf,input:readbuf,work:mutbuf,packet_size:usize)
  param_at:u64 = const() {"value":8}
  extent_at:u64 = const() {"value":48}
  version_at:u64 = const() {"value":56}
  param:u64 = call(cache,param_at) {"function":"md_read64"}
  extent:u64 = call(cache,extent_at) {"function":"md_read64"}
  version:u64 = call(cache,version_at) {"function":"md_read64"}
  expected_param:u64 = const() {"value":65}
  expected_extent:u64 = const() {"value":36992}
  expected_version:u64 = const() {"value":1}
  param_match:bool = compare.eq(param,expected_param)
  extent_match:bool = compare.eq(extent,expected_extent)
  version_match:bool = compare.eq(version,expected_version)
  two:bool = bool.and(param_match,extent_match)
  all:bool = bool.and(two,version_match)
  branch all packet_fields(cache,input,work,packet_size) malformed()
block packet_fields(cache:readbuf,input:readbuf,work:mutbuf,packet_size:usize)
  signature_at:u64 = const() {"value":40}
  message_at:u64 = const() {"value":48}
  signature_size:u64 = call(input,signature_at) {"function":"md_read64"}
  message_size:u64 = call(input,message_at) {"function":"md_read64"}
  expected_signature:u64 = const() {"value":3309}
  packet_size64:u64 = int.cast(packet_size) {"mode":"wrap"}
  header_and_signature:u64 = const() {"value":3365}
  remaining:u64 = int.sub.wrap(packet_size64,header_and_signature)
  signature_matches:bool = compare.eq(signature_size,expected_signature)
  message_matches:bool = compare.eq(message_size,remaining)
  exact:bool = bool.and(signature_matches,message_matches)
  branch exact compare_identity(cache,input,work,message_size) malformed()
block compare_identity(cache:readbuf,input:readbuf,work:mutbuf,message_size:u64)
  same:bool = call(cache,input) {"function":"pc_same_key"}
  branch same verify_signature(cache,input,work,message_size) wrong_key()
block verify_signature(cache:readbuf,input:readbuf,work:mutbuf,message_size:u64)
  parameter:u64 = const() {"value":65}
  cache_origin:u64 = const() {"value":0}
  signature:u64 = const() {"value":56}
  message:u64 = const() {"value":3365}
  result:u64 = call(cache,input,input,work,parameter,cache_origin,signature,message,message_size) {"function":"pc_verify_parts"}
  code:u32 = int.cast(result) {"mode":"wrap"}
  ret(code)
block malformed()
  code:u32 = const() {"value":100}
  ret(code)
block wrong_key()
  code:u32 = const() {"value":3}
  ret(code)
end

fn pc_same_key(cache:readbuf,input:readbuf) -> (bool) effects(read,trap) entry(entry)
block entry(cache:readbuf,input:readbuf)
  zero:u64 = const() {"value":0}
  jump scan(cache,input,zero,zero)
block scan(cache:readbuf,input:readbuf,index:u64,difference:u64)
  count:u64 = const() {"value":32}
  more:bool = compare.lt(index,count)
  branch more compare_byte(cache,input,index,difference) finish(difference)
block compare_byte(cache:readbuf,input:readbuf,index:u64,difference:u64)
  cache_base:u64 = const() {"value":16}
  input_base:u64 = const() {"value":8}
  cache_at:u64 = int.add.wrap(cache_base,index)
  input_at:u64 = int.add.wrap(input_base,index)
  cache_offset:usize = int.cast(cache_at) {"mode":"wrap"}
  input_offset:usize = int.cast(input_at) {"mode":"wrap"}
  cache_byte:u8 = buffer.load(cache,cache_offset)
  input_byte:u8 = buffer.load(input,input_offset)
  xor_byte:u8 = bit.xor(cache_byte,input_byte)
  xor_value:u64 = int.cast(xor_byte) {"mode":"wrap"}
  next_difference:u64 = bit.or(difference,xor_value)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(index,one)
  jump scan(cache,input,next,next_difference)
block finish(difference:u64)
  zero:u64 = const() {"value":0}
  equal:bool = compare.eq(difference,zero)
  ret(equal)
end

fn pc_load_a(cache:readbuf,unused:u64,work:mutbuf,row:u64,column:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(cache:readbuf,unused:u64,work:mutbuf,row:u64,column:u64)
  columns:u64 = const() {"value":5}
  row_index:u64 = int.mul.wrap(row,columns)
  index:u64 = int.add.wrap(row_index,column)
  width:u64 = const() {"value":1024}
  shift:u64 = int.mul.wrap(index,width)
  base:u64 = const() {"value":128}
  source:u64 = int.add.wrap(base,shift)
  temporary:u64 = const() {"value":3072}
  code:u64 = call(cache,source,work,temporary,width) {"function":"md_copy"}
  ret(code)
end

fn pc_t1_cached(cache:readbuf,unused:u64,work:mutbuf,row:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(cache:readbuf,unused:u64,work:mutbuf,row:u64)
  width:u64 = const() {"value":1024}
  shift:u64 = int.mul.wrap(row,width)
  cache_base:u64 = const() {"value":30848}
  work_base:u64 = const() {"value":20480}
  source:u64 = int.add.wrap(cache_base,shift)
  destination:u64 = int.add.wrap(work_base,shift)
  code:u64 = call(cache,source,work,destination,width) {"function":"md_copy"}
  ret(code)
end
'''


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(okay, message):
    if not okay:
        raise ValueError(message)


def functions(text):
    found = list(FUNCTION.finditer(text))
    result = {match[1]: match[0] for match in found}
    require(len(result) == len(found) == len(re.findall(r"(?m)^fn ", text)),
            "Ambiguous function boundary")
    return result


def unique_blocks(text):
    """Keep authored source readable; make every SSA name function-unique."""
    chunks = re.split(r"(?m)(?=^block )", text)
    first, result = None, []
    for index, chunk in enumerate(chunks[1:]):
        header = chunk.splitlines()[0]
        declarations = re.findall(
            r"(?<![A-Za-z_0-9])(\w+):(?:readbuf|mutbuf|usize|u64|u32|u8|bool)", header)
        declarations += re.findall(
            r"(?m)^  (\w+):(?:readbuf|mutbuf|usize|u64|u32|u8|bool) =", chunk)
        mapping = {name: f"cache_b{index}_{name}" for name in declarations}
        require(len(mapping) == len(declarations), "Duplicate authored SSA value")

        def rename(match):
            token = match[0]
            return token if token.startswith('"') else mapping.get(token, token)

        pattern = r'"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*'
        result.append(re.sub(pattern, rename, chunk))
        if first is None:
            first = re.sub(pattern, rename, chunks[0])
    require(first is not None, "Missing authored function block")
    return first + "".join(result)


def change_once(text, before, after):
    require(text.count(before) == 1, "Frozen mathematical edit anchor differs")
    return text.replace(before, after)


def renamed(text, before, after):
    return change_once(text, "fn " + before + "(", "fn " + after + "(")


def source_inputs(hia_root, locked_crate):
    repository = Path(hia_root).resolve().parent
    captured, library, origins = {}, {}, {}
    for name, expected in PINNED.items():
        raw = (repository / name).read_bytes()
        captured[name] = identity(raw)
        require(captured[name]["sha256"] == expected, "Frozen cache input differs: " + name)
        if name.endswith(".hepta"):
            for function, body in functions(raw.decode()).items():
                if function == "f0":
                    continue
                require(function not in library, "Duplicate frozen helper: " + function)
                library[function], origins[function] = body, name
    lock = tomllib.loads((repository / "trillionnium/Cargo.lock").read_text())
    matches = [row for row in lock["package"] if row["name"] == "ml-dsa"]
    require(len(matches) == 1 and matches[0]["version"] == "0.1.1"
            and matches[0]["checksum"] == CRATE_SHA, "Original locked ML-DSA contract differs")
    archive = Path(locked_crate)
    raw = archive.read_bytes()
    require(identity(raw)["sha256"] == CRATE_SHA, "Locked original crate archive differs")
    members = {}
    with tarfile.open(archive, "r:gz") as tar:
        for name, expected in CONTRACT_MEMBERS.items():
            member = tar.getmember(name)
            require(member.isfile(), "Original contract member is not a regular file")
            value = tar.extractfile(member).read()
            members[name] = identity(value)
            require(members[name]["sha256"] == expected, "Original cache contract member differs")
    return library, origins, captured, {"archive": identity(raw), "members": members}


def authored(text):
    for name, value in (("PREPARE_TAG", b"P65PREP1"), ("CACHE_TAG", b"P65CACHE"),
                        ("VERIFY_TAG", b"P65VRFY1")):
        text = text.replace("@" + name + "@", str(int.from_bytes(value, "little")))
    return {name: unique_blocks(body) for name, body in functions(text).items()}


def cached_functions(library):
    adapted = {}
    matrix = renamed(library["md_matrix_row"], "md_matrix_row", "pc_matrix_row")
    adapted["pc_matrix_row"] = change_once(
        matrix, '"function":"md_sample_a"', '"function":"pc_load_a"')
    reconstruct = renamed(library["md_reconstruct_row"], "md_reconstruct_row", "pc_reconstruct_row")
    reconstruct = change_once(reconstruct, '"function":"md_matrix_row"', '"function":"pc_matrix_row"')
    adapted["pc_reconstruct_row"] = change_once(
        reconstruct, '"function":"md_t1_row"', '"function":"pc_t1_cached"')
    original = library["mo_mu"]
    first_suffix = original.index("block b8(v83:readbuf,v84:readbuf,v85:mutbuf,v88:u64,v89:u64)\n")
    prefix = '''fn pc_mu(v0:readbuf,v1:readbuf,v2:mutbuf,v3:u64,v4:u64,v5:u64,v6:u64) -> (u64) effects(read,write,trap) entry(cache_entry)
block cache_entry(v0:readbuf,v1:readbuf,v2:mutbuf,v3:u64,v4:u64,v5:u64,v6:u64)
  cache_tr_at:u64 = const() {"value":64}
  work_tr_at:u64 = const() {"value":512}
  tr_size:u64 = const() {"value":64}
  tr_copied:u64 = call(v0,cache_tr_at,v2,work_tr_at,tr_size) {"function":"md_copy"}
  jump b8(v0,v1,v2,v5,v6)
'''
    adapted["pc_mu"] = prefix + original[first_suffix:]
    verify = renamed(library["mo_verify_parts"], "mo_verify_parts", "pc_verify_parts")
    verify = change_once(verify, '"function":"mo_mu"', '"function":"pc_mu"')
    adapted["pc_verify_parts"] = change_once(
        verify, '"function":"md_reconstruct_row"', '"function":"pc_reconstruct_row"')
    return adapted


def compose(name, custom, library, origins, adaptations):
    result = dict(custom)
    pending = list(result)
    while pending:
        function = pending.pop()
        for callee in CALL.findall(result[function]):
            if callee in result:
                continue
            require(callee in library, "Missing frozen helper: " + callee)
            result[callee] = library[callee]
            pending.append(callee)
    require(set(CALL.findall("".join(result.values()))) <= result.keys(), "Incomplete HIA closure")
    source = "hia-asm.v1 hepta.hia.program.v8 trnm_" + name + "\n"
    source += "\n".join(result.values())
    originals = {function: {"source": origins[function], **identity(body.encode())}
                 for function, body in result.items() if function not in custom}
    binding = {
        "source": identity(source.encode()),
        "function_count": len(result),
        "unchanged_function_bodies": originals,
        "authored_functions": sorted(set(custom) - set(adaptations)),
        "adapted_functions": {
            function: {
                "original_name": original,
                "original_source": origins[original],
                "original_function": identity(library[original].encode()),
                "generated_function": identity(custom[function].encode()),
            } for function, original in adaptations.items()
        },
        "closed_function_names": sorted(result),
        "core_checked": False,
        "native_compiled": False,
        "signature_execution": False,
    }
    return source, binding


def generate(hia_root, locked_crate):
    library, origins, captured, rust_contract = source_inputs(hia_root, locked_crate)
    prepare_custom = authored(PREPARE)
    verify_custom = authored(VERIFY)
    verify_custom.update(cached_functions(library))
    adaptations = {
        "pc_matrix_row": "md_matrix_row",
        "pc_reconstruct_row": "md_reconstruct_row",
        "pc_mu": "mo_mu",
        "pc_verify_parts": "mo_verify_parts",
    }
    prepare, prep_binding = compose(PREPARE_NAME, prepare_custom, library, origins, {})
    verify, verify_binding = compose(VERIFY_NAME, verify_custom, library, origins, adaptations)
    verify_names = set(verify_binding["closed_function_names"])
    require(not verify_names.intersection(
        {"md_sample_a", "md_t1_row", "mo_mu", "md_matrix_row", "pf_key_id", "tr_sha_init"}),
        "Cached verification still contains original key expansion")
    require({"md_sample_a", "md_t1_row", "pf_key_id"} <= set(prep_binding["closed_function_names"]),
            "Preparation omits original key computations")
    binding = {
        "schema": "trnm.ml-dsa65-prepared-source.v1",
        "status": "SOURCE_ONLY_RUNTIME_NOT_RUN",
        "original_head": ORIGINAL_HEAD,
        "original_binding": [
            "PqNativeVerifier::from_pinned_spki -> VerifyingKey<MlDsa65>::new_from_slice",
            "ml-dsa 0.1.1 VerifyingKey::decode -> new_expand_a -> PrecomputedValues::new",
            "PqNativeVerifier::verify_exact_message -> VerifyingKey::verify -> raw_verify_mu",
        ],
        "inputs": captured,
        "locked_original_crate": rust_contract,
        "programs": {PREPARE_NAME: prep_binding, VERIFY_NAME: verify_binding},
        "cache": {
            "bytes": CACHE_BYTES, "tag": "P65CACHE", "private_owned_value_only": True,
            "layout": [
                {"offset": 0, "bytes": 8, "value": "ready tag, written last"},
                {"offset": 8, "bytes": 8, "value": "u64le parameter 65"},
                {"offset": 16, "bytes": 32, "value": "SPKI-derived and caller-pinned key ID"},
                {"offset": 48, "bytes": 8, "value": "u64le extent 36992"},
                {"offset": 56, "bytes": 8, "value": "u64le private format version 1"},
                {"offset": 64, "bytes": 64, "value": "tr = SHAKE256(raw public key, 64)"},
                {"offset": 128, "bytes": 30720,
                 "value": "A_hat, row-major 6 by 5, 256 little-endian u32 coefficients per polynomial"},
                {"offset": 30848, "bytes": 6144,
                 "value": "t1_2d_hat, 6 rows, 256 little-endian u32 coefficients per polynomial"},
            ],
            "includes_raw_public_key": False,
            "includes_signature_or_authorization_result": False,
        },
        "preparation": {
            "input_bytes": 2014, "tag": "P65PREP1",
            "input_layout": {"0..7": "tag", "8..39": "independent expected key ID",
                             "40..2013": "exact 1974-byte SPKI"},
            "workspace_bytes": WORK_BYTES,
            "matrix_polynomials_expanded_once": 30,
            "t1_rows_decoded_shifted_and_transformed_once": 6,
            "tr_computed_once": True,
            "ready_tag_published_after_all_derivations": True,
            "cache_cleared_after_admitted_business_failure": True,
        },
        "verification": {
            "input_parameter_order": ["immutable cache", "packet borrowed read-only", "mutable work"],
            "packet_tag": "P65VRFY1", "fixed_packet_bytes": 3365,
            "packet_layout": {"0..7": "tag", "8..39": "held key ID",
                              "40..47": "u64le signature bytes, exactly 3309",
                              "48..55": "u64le message bytes",
                              "56..3364": "actual signature", "3365..": "exact message"},
            "packet_extent_max": 1048576,
            "extent_reason": "Frozen keccak_update end-offset limit; this is a private release-message primitive, not unbounded general PqNativeVerifier qualification",
            "workspace_bytes": WORK_BYTES,
            "cached_regions_copied_to_original_workspace": True,
            "raw_key_rehashed": False,
            "matrix_reexpanded": False,
            "t1_redecoded_or_retransformed": False,
            "per_signature_work": [
                "original hint and z decoding and bounds",
                "mu from cached tr, pure-ML-DSA empty context, actual message",
                "original c sampling and NTT(c)",
                "original NTT(z), A_hat*z, c_hat*t1_2d_hat",
                "original inverse NTT, hint recovery, w1 encoding, challenge hash comparison",
            ],
            "zero_status_meaning": "This call actually completed signature mathematics; never an imported verified flag",
            "workspace_after_business_return": "first 32768 bytes zero",
        },
        "owner_integration": {
            "implemented": False,
            "requires": [
                "New private immutable cache sidecar owned with the exact actual verifier map",
                "Complete new root preparation before any successful rotation map publication",
                "Old cache map retained throughout outstanding owner borrows; failed rotation keeps old map",
                "Current authorization, signature outcomes and checkpoint state are never cached",
            ],
            "existing_root_capacity_changed": False,
            "existing_max_key_count_for_memory_arithmetic_only": 80,
            "maximum_cache_payload_for_existing_5_by_16_keys": 80 * CACHE_BYTES,
        },
        "original_rust_differential": False,
        "prepared_expansion_work_equivalence_qualified": False,
        "whole_owner_gate": False,
        "service_budget_qualified": False,
        "production_activation": False,
        "old_sources_modified": False,
        "global_component_graph_modified": False,
    }
    return {PREPARE_NAME: prepare, VERIFY_NAME: verify}, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hia-root", type=Path, required=True)
    parser.add_argument("--ml-dsa-crate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sources, binding = generate(args.hia_root, args.ml_dsa_crate)
    files = {"hia/src/crypto/" + name + ".hepta": text.encode() for name, text in sources.items()}
    files[BINDING_PATH] = (json.dumps(binding, indent=2, sort_keys=True) + "\n").encode()
    for name, raw in files.items():
        path = args.output / name
        if args.check:
            require(path.read_bytes() == raw, "Generated cache source or binding differs: " + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print(json.dumps({"status": "SOURCE_BYTES_MATCH" if args.check else "SOURCE_GENERATED",
        "programs": {name: binding["programs"][name]["source"] for name in sources},
        "runtime_executed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
