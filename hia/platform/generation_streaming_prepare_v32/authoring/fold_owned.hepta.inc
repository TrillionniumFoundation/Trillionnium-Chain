fn g32_hash_owned(s:mutbuf,w:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(s:mutbuf,w:mutbuf)
  at:u64 = const() {"value":464}
  n:u64 = call(s,at) {"function":"cp_get"}
  header:u64 = const() {"value":120}
  total:u64 = int.add.wrap(header,n)
  size:usize = int.cast(total) {"mode":"wrap"}
  frame:buffer,made:bool = buffer.try_new(size)
  branch made output(s,w,n,frame) frame_oom(s,frame)
block output(s:mutbuf,w:mutbuf,n:u64,frame:buffer)
  size:usize = const() {"value":40}
  result:buffer,made:bool = buffer.try_new(size)
  branch made pack(s,w,n,frame,result) result_oom(s,frame,result)
block pack(s:mutbuf,w:mutbuf,n:u64,frame:buffer,result:buffer)
  target:mutbuf = borrow.mut(frame)
  journal:u64 = const() {"value":128}
  zero:u64 = const() {"value":0}
  hash:u64 = const() {"value":32}
  _journal:u64 = call(s,journal,target,zero,hash) {"function":"cp_wout"}
  prior:u64 = const() {"value":64}
  _prior:u64 = call(s,prior,target,hash,hash) {"function":"cp_wout"}
  row:u64 = const() {"value":528384}
  seq:u64 = call(s,row) {"function":"cp_get"}
  _seq:u64 = call(target,prior,seq) {"function":"cp_put"}
  seen_at:u64 = const() {"value":40}
  seen:u64 = call(s,seen_at) {"function":"cp_get"}
  seen_into:u64 = const() {"value":72}
  _seen:u64 = call(target,seen_into,seen) {"function":"cp_put"}
  count_at:u64 = const() {"value":48}
  count:u64 = call(s,count_at) {"function":"cp_get"}
  count_into:u64 = const() {"value":80}
  _count:u64 = call(target,count_into,count) {"function":"cp_put"}
  root:u64 = const() {"value":528392}
  root_into:u64 = const() {"value":88}
  _root:u64 = call(s,root,target,root_into,hash) {"function":"cp_wout"}
  payload:u64 = const() {"value":528432}
  payload_into:u64 = const() {"value":120}
  _payload:u64 = call(s,payload,target,payload_into,n) {"function":"cp_wout"}
  _ = loan.end(target)
  input:readbuf = borrow.read(frame)
  out:mutbuf = borrow.mut(result)
  code:u32 = call(input,out,w) {"function":"gr8_row"}
  _ = loan.end(out)
  _ = loan.end(input)
  _ = owner.drop(result)
  _ = owner.drop(frame)
  zero_code:u32 = const() {"value":0}
  okay:bool = compare.eq(code,zero_code)
  branch okay success() classify(s,code)
block classify(s:mutbuf,code:u32)
  sequence:u32 = const() {"value":1}
  bad_sequence:bool = compare.eq(code,sequence)
  branch bad_sequence sequence_error(s) root_check(s,code)
block sequence_error(s:mutbuf)
  reason:u64 = const() {"value":20}
  code:u32 = call(s,reason) {"function":"g32_invalid"}
  ret(code)
block root_check(s:mutbuf,code:u32)
  root:u32 = const() {"value":2}
  bad_root:bool = compare.eq(code,root)
  branch bad_root root_error(s) internal(s,code)
block root_error(s:mutbuf)
  reason:u64 = const() {"value":18}
  code:u32 = call(s,reason) {"function":"g32_invalid"}
  ret(code)
block internal(s:mutbuf,code:u32)
  wide:u64 = int.cast(code) {"mode":"wrap"}
  prefix:u64 = const() {"value":2000}
  diagnostic:u64 = int.add.wrap(prefix,wide)
  failed:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  ret(failed)
block success()
  code:u32 = const() {"value":0}
  ret(code)
block result_oom(s:mutbuf,frame:buffer,result:buffer)
  _ = owner.drop(result)
  _ = owner.drop(frame)
  diagnostic:u64 = const() {"value":2104}
  code:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  ret(code)
block frame_oom(s:mutbuf,frame:buffer)
  _ = owner.drop(frame)
  diagnostic:u64 = const() {"value":2104}
  code:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  ret(code)
end

fn g32_codec_owned(s:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(s:mutbuf)
  at:u64 = const() {"value":464}
  n:u64 = call(s,at) {"function":"cp_get"}
  size:usize = int.cast(n) {"mode":"wrap"}
  event:buffer,made:bool = buffer.try_new(size)
  branch made output(s,n,event) bad_event(s,event)
block output(s:mutbuf,n:u64,event:buffer)
  size:usize = const() {"value":64}
  packet:buffer,made:bool = buffer.try_new(size)
  branch made capture(s,n,event,packet) bad_packet(s,event,packet)
block capture(s:mutbuf,n:u64,event:buffer,packet:buffer)
  target:mutbuf = borrow.mut(event)
  from:u64 = const() {"value":528432}
  zero:u64 = const() {"value":0}
  _copy:u64 = call(s,from,target,zero,n) {"function":"cp_wout"}
  _ = loan.end(target)
  input:readbuf = borrow.read(event)
  error:mutbuf = borrow.mut(packet)
  code:u32 = call(input,error) {"function":"g32c_validate"}
  _ = loan.end(input)
  zero_code:u32 = const() {"value":0}
  success:bool = compare.eq(code,zero_code)
  branch success accepted(event,packet,error) refused(s,event,packet,error,code)
block accepted(event:buffer,packet:buffer,error:mutbuf)
  _ = loan.end(error)
  _ = owner.drop(packet)
  _ = owner.drop(event)
  code:u32 = const() {"value":0}
  ret(code)
block refused(s:mutbuf,event:buffer,packet:buffer,error:mutbuf,code:u32)
  zero:u64 = const() {"value":0}
  target:u64 = const() {"value":600800}
  n:u64 = const() {"value":64}
  _copy:u64 = call(error,zero,s,target,n) {"function":"cp_wout"}
  _ = loan.end(error)
  _ = owner.drop(packet)
  _ = owner.drop(event)
  one:u32 = const() {"value":1}
  selected:bool = compare.eq(code,one)
  branch selected publish(s) internal(s)
block publish(s:mutbuf)
  phase_at:u64 = const() {"value":0}
  failed:u64 = const() {"value":15}
  kind_at:u64 = const() {"value":8}
  codec:u64 = const() {"value":4}
  _phase:u64 = call(s,phase_at,failed) {"function":"cp_put"}
  _kind:u64 = call(s,kind_at,codec) {"function":"cp_put"}
  code:u32 = const() {"value":1}
  ret(code)
block internal(s:mutbuf)
  detail:u64 = const() {"value":3201}
  code:u32 = call(s,detail) {"function":"g32_protocol"}
  ret(code)
block bad_packet(s:mutbuf,event:buffer,packet:buffer)
  _ = owner.drop(packet)
  jump bad_event(s,event)
block bad_event(s:mutbuf,event:buffer)
  _ = owner.drop(event)
  detail:u64 = const() {"value":3204}
  code:u32 = call(s,detail) {"function":"g32_protocol"}
  ret(code)
end
fn g32_apply_owned(s:mutbuf,bank:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(s:mutbuf,bank:mutbuf)
  count_at:u64 = const() {"value":24}
  count:u64 = call(s,count_at) {"function":"cp_get"}
  ops_at:u64 = const() {"value":32}
  ops:u64 = call(s,ops_at) {"function":"cp_get"}
  event_at:u64 = const() {"value":464}
  event:u64 = call(s,event_at) {"function":"cp_get"}
  record_width:u64 = const() {"value":64}
  operation_width:u64 = const() {"value":32}
  header:u64 = const() {"value":935}
  records_n:u64 = int.mul.wrap(count,record_width)
  operations_n:u64 = int.mul.wrap(ops,operation_width)
  prefix:u64 = int.add.wrap(header,event)
  middle:u64 = int.add.wrap(prefix,records_n)
  total:u64 = int.add.wrap(middle,operations_n)
  size:usize = int.cast(total) {"mode":"wrap"}
  projection:buffer,made:bool = buffer.try_new(size)
  branch made allocate_result(s,bank,projection) projection_oom(s,projection)
block allocate_result(s:mutbuf,bank:mutbuf,projection:buffer)
  size:usize = const() {"value":293}
  result:buffer,made:bool = buffer.try_new(size)
  branch made allocate_work(s,bank,projection,result) result_oom(s,projection,result)
block allocate_work(s:mutbuf,bank:mutbuf,projection:buffer,result:buffer)
  size:usize = const() {"value":1328}
  work:buffer,made:bool = buffer.try_new(size)
  branch made hash(s,bank,projection,result,work) work_oom(s,projection,result,work)
block hash(s:mutbuf,bank:mutbuf,projection:buffer,result:buffer,work:buffer)
  scratch:mutbuf = borrow.mut(work)
  code:u32 = call(s,scratch) {"function":"g32_hash_owned"}
  _ = loan.end(scratch)
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay codec(s,bank,projection,result,work) release(projection,result,work,code)
block codec(s:mutbuf,bank:mutbuf,projection:buffer,result:buffer,work:buffer)
  code:u32 = call(s) {"function":"g32_codec_owned"}
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay project(s,bank,projection,result,work) release(projection,result,work,code)
block project(s:mutbuf,bank:mutbuf,projection:buffer,result:buffer,work:buffer)
  target:mutbuf = borrow.mut(projection)
  framed:u32 = call(s,bank,target) {"function":"g32_projection"}
  _ = loan.end(target)
  input:readbuf = borrow.read(projection)
  output:mutbuf = borrow.mut(result)
  scratch:mutbuf = borrow.mut(work)
  code:u32 = call(input,output,scratch) {"function":"g32_dispatch"}
  _ = loan.end(scratch)
  _ = loan.end(output)
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay accepted(s,bank,projection,result,work,input) refused(s,projection,result,work,input,code)
block accepted(s:mutbuf,bank:mutbuf,projection:buffer,result:buffer,work:buffer,input:readbuf)
  _ = loan.end(input)
  output:mutbuf = borrow.mut(result)
  code:u32 = call(s,bank,output) {"function":"g32_retain"}
  _ = loan.end(output)
  jump release(projection,result,work,code)
block refused(s:mutbuf,projection:buffer,result:buffer,work:buffer,input:readbuf,code:u32)
  reason:u64 = call(input,code) {"function":"g32_dispatch_error"}
  _ = loan.end(input)
  maximum:u64 = const() {"value":18446744073709551615}
  unmapped:bool = compare.eq(reason,maximum)
  branch unmapped internal(s,projection,result,work,code) invalid(s,projection,result,work,reason)
block invalid(s:mutbuf,projection:buffer,result:buffer,work:buffer,reason:u64)
  code:u32 = call(s,reason) {"function":"g32_invalid"}
  jump release(projection,result,work,code)
block internal(s:mutbuf,projection:buffer,result:buffer,work:buffer,code:u32)
  wide:u64 = int.cast(code) {"mode":"wrap"}
  base:u64 = const() {"value":3000}
  diagnostic:u64 = int.add.wrap(base,wide)
  failed:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  jump release(projection,result,work,failed)
block release(projection:buffer,result:buffer,work:buffer,code:u32)
  _ = owner.drop(work)
  _ = owner.drop(result)
  _ = owner.drop(projection)
  ret(code)
block work_oom(s:mutbuf,projection:buffer,result:buffer,work:buffer)
  diagnostic:u64 = const() {"value":3104}
  code:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  jump release(projection,result,work,code)
block result_oom(s:mutbuf,projection:buffer,result:buffer)
  _ = owner.drop(result)
  _ = owner.drop(projection)
  diagnostic:u64 = const() {"value":3104}
  code:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  ret(code)
block projection_oom(s:mutbuf,projection:buffer)
  _ = owner.drop(projection)
  diagnostic:u64 = const() {"value":3104}
  code:u32 = call(s,diagnostic) {"function":"g32_protocol"}
  ret(code)
end
