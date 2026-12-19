fn g12_make_initial(r:readbuf,s:mutbuf,w:mutbuf,n:u64) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(r:readbuf,s:mutbuf,w:mutbuf,n:u64)
  prefix:u64 = const() {"value":760}
  total:u64 = int.add.wrap(n,prefix)
  size:usize = int.cast(total) {"mode":"wrap"}
  frame:buffer,created:bool = buffer.try_new(size)
  branch created execute(r,s,w,n,frame) exhausted(s,frame)
block execute(er:readbuf,es:mutbuf,ew:mutbuf,en:u64,ef:buffer)
  destination:mutbuf = borrow.mut(ef)
  framed:u64 = call(er,es,destination,en) {"function":"g12_make_pack"}
  _ = loan.end(destination)
  captured:readbuf = borrow.read(ef)
  code:u32 = call(captured,es,ew) {"function":"gp12_make"}
  _ = loan.end(captured)
  clearing:mutbuf = borrow.mut(ef)
  erased:u64 = call(clearing) {"function":"g12_clear"}
  _ = loan.end(clearing)
  _ = owner.drop(ef)
  result:u32 = call(es,code) {"function":"g12_made"}
  ret(result)
block exhausted(xs:mutbuf,xf:buffer)
  _ = owner.drop(xf)
  code_x:u32 = const() {"value":104}
  zero_x:u64 = const() {"value":0}
  result_x:u32 = call(xs,code_x,zero_x) {"function":"g12_finish"}
  ret(result_x)
end

fn g12_validate(r:readbuf,s:mutbuf,w:mutbuf,n:u64,after:bool) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(r:readbuf,s:mutbuf,w:mutbuf,n:u64,after:bool)
  prefix:u64 = const() {"value":172}
  total:u64 = int.add.wrap(n,prefix)
  size:usize = int.cast(total) {"mode":"wrap"}
  frame:buffer,created:bool = buffer.try_new(size)
  branch created packet(r,s,w,n,after,frame) frame_oom(s,after,frame)
block packet(pr:readbuf,ps:mutbuf,pw:mutbuf,pn:u64,pa:bool,pf:buffer)
  size_p:usize = const() {"value":6221}
  packet:buffer,created_p:bool = buffer.try_new(size_p)
  branch created_p execute(pr,ps,pw,pn,pa,pf,packet) packet_oom(ps,pa,pf,packet)
block execute(er:readbuf,es:mutbuf,ew:mutbuf,en:u64,ea:bool,ef:buffer,ep:buffer)
  frame_mut:mutbuf = borrow.mut(ef)
  framed:u64 = call(er,es,frame_mut,en) {"function":"g12_readback_pack"}
  _ = loan.end(frame_mut)
  frame_read:readbuf = borrow.read(ef)
  packet_mut:mutbuf = borrow.mut(ep)
  code:u32 = call(frame_read,packet_mut,ew) {"function":"gr8_readback"}
  _ = loan.end(packet_mut)
  _ = loan.end(frame_read)
  packet_read:readbuf = borrow.read(ep)
  result:u32 = call(packet_read,es,code,ea) {"function":"g12_validated"}
  _ = loan.end(packet_read)
  frame_clear:mutbuf = borrow.mut(ef)
  erased_frame:u64 = call(frame_clear) {"function":"g12_clear"}
  _ = loan.end(frame_clear)
  _ = owner.drop(ef)
  packet_clear:mutbuf = borrow.mut(ep)
  erased_packet:u64 = call(packet_clear) {"function":"g12_clear"}
  _ = loan.end(packet_clear)
  _ = owner.drop(ep)
  ret(result)
block frame_oom(fs:mutbuf,fa:bool,ff:buffer)
  _ = owner.drop(ff)
  before_f:u32 = const() {"value":104}
  after_f:u32 = const() {"value":106}
  code_f:u32 = select(fa,after_f,before_f)
  zero_f:u64 = const() {"value":0}
  result_f:u32 = call(fs,code_f,zero_f) {"function":"g12_finish"}
  ret(result_f)
block packet_oom(xs:mutbuf,xa:bool,xf:buffer,xp:buffer)
  _ = owner.drop(xp)
  _ = owner.drop(xf)
  before_x:u32 = const() {"value":104}
  after_x:u32 = const() {"value":106}
  code_x:u32 = select(xa,after_x,before_x)
  zero_x:u64 = const() {"value":0}
  result_x:u32 = call(xs,code_x,zero_x) {"function":"g12_finish"}
  ret(result_x)
end

fn g12_write32(s:mutbuf,at:u64,value:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(s:mutbuf,at:u64,value:u64)
  _ = call(s,at,value) {"function":"gpo_put32"}
  zero:u64 = const() {"value":0}
  ret(zero)
end
