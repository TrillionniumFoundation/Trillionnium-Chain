fn gc11_compute(r:readbuf,s:mutbuf,w:mutbuf,n:u64) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(r:readbuf,s:mutbuf,w:mutbuf,n:u64)
  prefix:u64 = const() {"value":172}
  size64:u64 = int.add.wrap(n,prefix)
  size:usize = int.cast(size64) {"mode":"wrap"}
  frame:buffer,created:bool = buffer.try_new(size)
  branch created packet(r,s,w,n,frame) frame_oom(s,frame)
block packet(pr:readbuf,ps:mutbuf,pw:mutbuf,pn:u64,pf:buffer)
  packet_size:usize = const() {"value":6221}
  packet_owner:buffer,packet_created:bool = buffer.try_new(packet_size)
  branch packet_created execute(pr,ps,pw,pn,pf,packet_owner) packet_oom(ps,pf,packet_owner)
block execute(er:readbuf,es:mutbuf,ew:mutbuf,en:u64,ef:buffer,ep:buffer)
  frame_mut:mutbuf = borrow.mut(ef)
  framed:u64 = call(er,es,frame_mut,en) {"function":"gc11_pack"}
  _ = loan.end(frame_mut)
  frame_read:readbuf = borrow.read(ef)
  packet_mut:mutbuf = borrow.mut(ep)
  folded:u32 = call(frame_read,packet_mut,ew) {"function":"gc11_fold_run"}
  _ = loan.end(packet_mut)
  _ = loan.end(frame_read)
  point_read:readbuf = borrow.read(ep)
  decision:u32 = call(point_read,es,folded) {"function":"gc11_after_point"}
  _ = loan.end(point_read)
  project_code:u32 = const() {"value":200}
  projection:bool = compare.eq(decision,project_code)
  branch projection project(es,ew,ef,ep) complete(es,ef,ep,decision)
block project(js:mutbuf,jw:mutbuf,jf:buffer,jp:buffer)
  jr:readbuf = borrow.read(jf)
  jo:mutbuf = borrow.mut(jp)
  jcode:u32 = call(jr,jo,jw) {"function":"gr8_readback"}
  _ = loan.end(jo)
  _ = loan.end(jr)
  jump complete(js,jf,jp,jcode)
block complete(complete_s:mutbuf,complete_f:buffer,complete_p:buffer,complete_code:u32)
  packet_read:readbuf = borrow.read(complete_p)
  result:u32 = call(packet_read,complete_s,complete_code) {"function":"gc11_candidate"}
  _ = loan.end(packet_read)
  frame_clear:mutbuf = borrow.mut(complete_f)
  cleared_frame:u64 = call(frame_clear) {"function":"gc11_clear"}
  _ = loan.end(frame_clear)
  _ = owner.drop(complete_f)
  packet_clear:mutbuf = borrow.mut(complete_p)
  cleared_packet:u64 = call(packet_clear) {"function":"gc11_clear"}
  _ = loan.end(packet_clear)
  _ = owner.drop(complete_p)
  ret(result)
block frame_oom(fs:mutbuf,ff:buffer)
  _ = owner.drop(ff)
  frame_failure:u32 = const() {"value":104}
  frame_zero:u64 = const() {"value":0}
  frame_result:u32 = call(fs,frame_failure) {"function":"gc11_fail"}
  ret(frame_result)
block packet_oom(xs:mutbuf,xf:buffer,xp:buffer)
  _ = owner.drop(xp)
  _ = owner.drop(xf)
  packet_failure:u32 = const() {"value":104}
  packet_zero:u64 = const() {"value":0}
  packet_result:u32 = call(xs,packet_failure) {"function":"gc11_fail"}
  ret(packet_result)
end
fn gc11_fold_run(entry__r:readbuf,entry__o:mutbuf,entry__w:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(entry__r:readbuf,entry__o:mutbuf,entry__w:mutbuf)
  entry__code:u32,entry__limit:u64,entry__count:u64 = call(entry__r) {"function":"gr8_shape"}
  entry__zero:u32 = const() {"value":0}
  entry__valid:bool = compare.eq(entry__code,entry__zero)
  branch entry__valid state(entry__r,entry__o,entry__w,entry__limit,entry__count) refused(entry__code)
block state(state__sr:readbuf,state__so:mutbuf,state__sw:mutbuf,state__sl:u64,state__sc:u64)
  state__width:usize = const() {"value":65536}
  state__state_owner:buffer,state__created:bool = buffer.try_new(state__width)
  branch state__created maps(state__sr,state__so,state__sw,state__sl,state__sc,state__state_owner) state_oom(state__state_owner)
block maps(maps__mr:readbuf,maps__mo:mutbuf,maps__mw:mutbuf,maps__ml:u64,maps__mc:u64,maps__ms:buffer)
  maps__header:u64 = const() {"value":256}
  maps__stride:u64 = const() {"value":648}
  maps__operation_size:u64 = const() {"value":131072}
  maps__records_size:u64 = int.mul.wrap(maps__ml,maps__stride)
  maps__operation_at:u64 = int.add.wrap(maps__header,maps__records_size)
  maps__width:u64 = int.add.wrap(maps__operation_at,maps__operation_size)
  maps__extent:usize = int.cast(maps__width) {"mode":"wrap"}
  maps__map_owner:buffer,maps__created:bool = buffer.try_new(maps__extent)
  branch maps__created directory(maps__mr,maps__mo,maps__mw,maps__ml,maps__mc,maps__operation_at,maps__ms,maps__map_owner) maps_oom(maps__ms,maps__map_owner)
block directory(directory__dr:readbuf,directory__do0:mutbuf,directory__dw:mutbuf,directory__dl:u64,directory__dc:u64,directory__dops:u64,directory__ds:buffer,directory__dm:buffer)
  directory__width:usize = const() {"value":256}
  directory__directory_owner:buffer,directory__created:bool = buffer.try_new(directory__width)
  branch directory__created packet(directory__dr,directory__do0,directory__dw,directory__dl,directory__dc,directory__dops,directory__ds,directory__dm,directory__directory_owner) directory_oom(directory__ds,directory__dm,directory__directory_owner)
block packet(packet__pr:readbuf,packet__po:mutbuf,packet__pw:mutbuf,packet__pl:u64,packet__pc:u64,packet__pops:u64,packet__ps:buffer,packet__pm:buffer,packet__pd:buffer)
  packet__width:usize = const() {"value":8192}
  packet__packet_owner:buffer,packet__created:bool = buffer.try_new(packet__width)
  branch packet__created execute(packet__pr,packet__po,packet__pw,packet__pl,packet__pc,packet__pops,packet__ps,packet__pm,packet__pd,packet__packet_owner) packet_oom(packet__ps,packet__pm,packet__pd,packet__packet_owner)
block execute(execute__er:readbuf,execute__eo:mutbuf,execute__ew:mutbuf,execute__el:u64,execute__ec:u64,execute__eops:u64,execute__es:buffer,execute__em:buffer,execute__ed:buffer,execute__ep:buffer)
  execute__state:mutbuf = borrow.mut(execute__es)
  execute__maps:mutbuf = borrow.mut(execute__em)
  execute__directory:mutbuf = borrow.mut(execute__ed)
  execute__packet:mutbuf = borrow.mut(execute__ep)
  execute__result:u32 = call(execute__er,execute__eo,execute__ew,execute__state,execute__maps,execute__directory,execute__packet,execute__el,execute__ec,execute__eops) {"function":"gc11_fold_execute"}
  _ = loan.end(execute__packet)
  _ = loan.end(execute__directory)
  _ = loan.end(execute__maps)
  _ = loan.end(execute__state)
  _ = owner.drop(execute__ep)
  _ = owner.drop(execute__ed)
  _ = owner.drop(execute__em)
  _ = owner.drop(execute__es)
  ret(execute__result)
block packet_oom(packet_oom__os:buffer,packet_oom__om:buffer,packet_oom__od:buffer,packet_oom__op:buffer)
  _ = owner.drop(packet_oom__op)
  _ = owner.drop(packet_oom__od)
  _ = owner.drop(packet_oom__om)
  _ = owner.drop(packet_oom__os)
  packet_oom__failure:u32 = const() {"value":104}
  ret(packet_oom__failure)
block directory_oom(directory_oom__os:buffer,directory_oom__om:buffer,directory_oom__od:buffer)
  _ = owner.drop(directory_oom__od)
  _ = owner.drop(directory_oom__om)
  _ = owner.drop(directory_oom__os)
  directory_oom__failure:u32 = const() {"value":104}
  ret(directory_oom__failure)
block maps_oom(maps_oom__os:buffer,maps_oom__om:buffer)
  _ = owner.drop(maps_oom__om)
  _ = owner.drop(maps_oom__os)
  maps_oom__failure:u32 = const() {"value":104}
  ret(maps_oom__failure)
block state_oom(state_oom__os:buffer)
  _ = owner.drop(state_oom__os)
  state_oom__failure:u32 = const() {"value":104}
  ret(state_oom__failure)
block refused(refused__code:u32)
  ret(refused__code)
end

fn gc11_fold_execute(r:readbuf,o:mutbuf,w:mutbuf,s:mutbuf,m:mutbuf,d:mutbuf,p:mutbuf,limit:u64,count:u64,ops:u64) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(r:readbuf,o:mutbuf,w:mutbuf,s:mutbuf,m:mutbuf,d:mutbuf,p:mutbuf,limit:u64,count:u64,ops:u64)
  src:u64 = const() {"value":4}
  dst:u64 = const() {"value":516}
  width:u64 = const() {"value":132}
  copied:u64 = call(r,src,s,dst,width) {"function":"cp_copy"}
  limit_at:u64 = const() {"value":48}
  written:u64 = call(s,limit_at,limit) {"function":"cp_put"}
  metadata:u64 = const() {"value":172}
  same:bool = call(r,metadata,s,dst,width) {"function":"gpo_equal"}
  branch same fold(r,o,w,s,m,count,ops) bad()
block fold(fr:readbuf,fo:mutbuf,fw:mutbuf,fs:mutbuf,fm:mutbuf,fc:u64,fops:u64)
  code:u32 = call(fr,fs,fm,fw,fc,fops) {"function":"gr8_history_fold"}
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(code,zero)
  branch okay hash(fr,fo,fw) refused(code)
block hash(hr:readbuf,ho:mutbuf,hw:mutbuf)
  result:u32 = call(hr,ho,hw) {"function":"gc11_hash_checkpoint"}
  ret(result)
block bad()
  malformed:u32 = const() {"value":100}
  ret(malformed)
block refused(rc:u32)
  ret(rc)
end

fn gc11_hash_checkpoint(r:readbuf,o:mutbuf,w:mutbuf) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(r:readbuf,o:mutbuf,w:mutbuf)
  size:usize = const() {"value":132}
  input:buffer,created:bool = buffer.try_new(size)
  branch created prepare(r,o,w,input) oom(input)
block prepare(pr:readbuf,po:mutbuf,pw:mutbuf,pi:buffer)
  m:mutbuf = borrow.mut(pi)
  cfg:u64 = const() {"value":36}
  zero:u64 = const() {"value":0}
  hundred:u64 = const() {"value":100}
  journal:u64 = const() {"value":4}
  thirtytwo:u64 = const() {"value":32}
  c:u64 = call(pr,cfg,m,zero,hundred) {"function":"cp_copy"}
  j:u64 = call(pr,journal,m,hundred,thirtytwo) {"function":"cp_copy"}
  _ = loan.end(m)
  rd:readbuf = borrow.read(pi)
  rc:u32 = call(rd,pw) {"function":"generation_recovery_hash_context"}
  _ = loan.end(rd)
  clear:mutbuf = borrow.mut(pi)
  erased:u64 = call(clear) {"function":"gc11_clear"}
  _ = loan.end(clear)
  _ = owner.drop(pi)
  expected:u32 = const() {"value":64}
  okay:bool = compare.eq(rc,expected)
  branch okay publish(pr,po,pw) error()
block publish(xr:readbuf,xo:mutbuf,xw:mutbuf)
  status:u32 = call(xr,xo,xw) {"function":"gc11_checkpoint_publish"}
  ret(status)
block oom(oi:buffer)
  _ = owner.drop(oi)
  code:u32 = const() {"value":104}
  ret(code)
block error()
  failed:u32 = const() {"value":103}
  ret(failed)
end

fn gc11_move_context(w:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(w:mutbuf)
  destination:usize = const() {"value":48}
  source:usize = const() {"value":131168}
  n:usize = const() {"value":64}
  _ = buffer.move_within(w,destination,source,n)
  zero:u64 = const() {"value":0}
  ret(zero)
end

fn gc11_write32(s:mutbuf,at:u64,value:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(s:mutbuf,at:u64,value:u64)
  _ = call(s,at,value) {"function":"gpo_put32"}
  zero:u64 = const() {"value":0}
  ret(zero)
end
