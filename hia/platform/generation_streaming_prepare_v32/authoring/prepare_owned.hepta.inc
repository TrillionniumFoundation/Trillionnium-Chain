fn g32p_identity_owned(c:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(c:mutbuf)
  size:usize = const() {"value":866}
  event:buffer,okay:bool = buffer.try_new(size)
  branch okay work(c,event) bad_event(event)
block work(c:mutbuf,event:buffer)
  size:usize = const() {"value":1328}
  arena:buffer,okay:bool = buffer.try_new(size)
  branch okay fill(c,event,arena) bad_work(event,arena)
block fill(c:mutbuf,event:buffer,arena:buffer)
  target:mutbuf = borrow.mut(event)
  from:u64 = const() {"value":512}
  into:u64 = const() {"value":217}
  n:u64 = const() {"value":569}
  _copied:u64 = call(c,from,target,into,n) {"function":"cp_wout"}
  _ = loan.end(target)
  input:readbuf = borrow.read(event)
  work:mutbuf = borrow.mut(arena)
  okay:bool = call(input,work) {"function":"gev2_prepare_id"}
  _ = loan.end(input)
  branch okay retain(c,event,arena,work) hash_failed(event,arena,work)
block retain(c:mutbuf,event:buffer,arena:buffer,work:mutbuf)
  from:u64 = const() {"value":1168}
  into:u64 = const() {"value":1088}
  n:u64 = const() {"value":32}
  _copied:u64 = call(work,from,c,into,n) {"function":"cp_wout"}
  _ = loan.end(work)
  _ = owner.drop(arena)
  _ = owner.drop(event)
  code:u32 = const() {"value":0}
  ret(code)
block hash_failed(event:buffer,arena:buffer,work:mutbuf)
  _ = loan.end(work)
  jump bad_work(event,arena)
block bad_work(event:buffer,arena:buffer)
  _ = owner.drop(arena)
  jump bad_event(event)
block bad_event(event:buffer)
  _ = owner.drop(event)
  code:u32 = const() {"value":199}
  ret(code)
end

fn g32p_fence_owned(c:mutbuf,s:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(c:mutbuf,s:mutbuf)
  size:usize = const() {"value":132}
  frame:buffer,okay:bool = buffer.try_new(size)
  branch okay work(c,s,frame) bad_frame(frame)
block work(c:mutbuf,s:mutbuf,frame:buffer)
  size:usize = const() {"value":133120}
  arena:buffer,okay:bool = buffer.try_new(size)
  branch okay fill(c,s,frame,arena) bad_work(frame,arena)
block fill(c:mutbuf,s:mutbuf,frame:buffer,arena:buffer)
  target:mutbuf = borrow.mut(frame)
  cfg:u64 = const() {"value":1120}
  journal:u64 = const() {"value":1224}
  zero:u64 = const() {"value":0}
  cfg_n:u64 = const() {"value":100}
  hash_n:u64 = const() {"value":32}
  _cfg:u64 = call(c,cfg,target,zero,cfg_n) {"function":"cp_wout"}
  _journal:u64 = call(c,journal,target,cfg_n,hash_n) {"function":"cp_wout"}
  _ = loan.end(target)
  input:readbuf = borrow.read(frame)
  work:mutbuf = borrow.mut(arena)
  code:u32 = call(input,work) {"function":"generation_recovery_hash_context"}
  _ = loan.end(input)
  width:u32 = const() {"value":64}
  okay:bool = compare.eq(code,width)
  branch okay checkpoint(c,s,frame,arena,work) hash_failed(frame,arena,work)
block checkpoint(c:mutbuf,s:mutbuf,frame:buffer,arena:buffer,work:mutbuf)
  from:u64 = const() {"value":131168}
  into:u64 = const() {"value":3200}
  n:u64 = const() {"value":64}
  _copy:u64 = call(work,from,c,into,n) {"function":"cp_wout"}
  code:u32 = call(c,s,work) {"function":"g32p_checkpoint"}
  _ = loan.end(work)
  _ = owner.drop(arena)
  _ = owner.drop(frame)
  ret(code)
block hash_failed(frame:buffer,arena:buffer,work:mutbuf)
  _ = loan.end(work)
  jump bad_work(frame,arena)
block bad_work(frame:buffer,arena:buffer)
  _ = owner.drop(arena)
  jump bad_frame(frame)
block bad_frame(frame:buffer)
  _ = owner.drop(frame)
  code:u32 = const() {"value":199}
  ret(code)
end

fn g32p_root_owned(c:mutbuf,s:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(c:mutbuf,s:mutbuf)
  size:usize = const() {"value":986}
  frame:buffer,okay:bool = buffer.try_new(size)
  branch okay output(c,s,frame) bad_frame(frame)
block output(c:mutbuf,s:mutbuf,frame:buffer)
  size:usize = const() {"value":40}
  result:buffer,okay:bool = buffer.try_new(size)
  branch okay work(c,s,frame,result) bad_output(frame,result)
block work(c:mutbuf,s:mutbuf,frame:buffer,result:buffer)
  size:usize = const() {"value":1328}
  arena:buffer,okay:bool = buffer.try_new(size)
  branch okay fill(c,s,frame,result,arena) bad_work(frame,result,arena)
block fill(c:mutbuf,s:mutbuf,frame:buffer,result:buffer,arena:buffer)
  target:mutbuf = borrow.mut(frame)
  filled:u32 = call(c,s,target) {"function":"g32p_pack_root"}
  _ = loan.end(target)
  input:readbuf = borrow.read(frame)
  output:mutbuf = borrow.mut(result)
  work:mutbuf = borrow.mut(arena)
  code:u32 = call(input,output,work) {"function":"g32p_hash_row"}
  _ = loan.end(work)
  _ = loan.end(input)
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay retain(c,frame,result,arena,output) hash_failed(frame,result,arena,output)
block retain(c:mutbuf,frame:buffer,result:buffer,arena:buffer,output:mutbuf)
  from:u64 = const() {"value":8}
  into:u64 = const() {"value":3264}
  n:u64 = const() {"value":32}
  _copy:u64 = call(output,from,c,into,n) {"function":"cp_wout"}
  _ = loan.end(output)
  _ = owner.drop(arena)
  _ = owner.drop(result)
  _ = owner.drop(frame)
  code:u32 = const() {"value":0}
  ret(code)
block hash_failed(frame:buffer,result:buffer,arena:buffer,output:mutbuf)
  _ = loan.end(output)
  jump bad_work(frame,result,arena)
block bad_work(frame:buffer,result:buffer,arena:buffer)
  _ = owner.drop(arena)
  jump bad_output(frame,result)
block bad_output(frame:buffer,result:buffer)
  _ = owner.drop(result)
  jump bad_frame(frame)
block bad_frame(frame:buffer)
  _ = owner.drop(frame)
  code:u32 = const() {"value":199}
  ret(code)
end
