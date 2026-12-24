fn g21_owned_hash(r:readbuf,s:mutbuf,w:mutbuf,seq:u64) -> (u32) effects(alloc,read,write,trap) entry(entry)
block entry(r:readbuf,s:mutbuf,w:mutbuf,seq:u64)
  size:usize = const() {"value":132}
  context:buffer,created:bool = buffer.try_new(size)
  branch created execute(r,s,w,seq,context) exhausted(context)
block execute(er:readbuf,es:mutbuf,ew:mutbuf,eq:u64,ec:buffer)
  destination:mutbuf = borrow.mut(ec)
  copied:u64 = call(er,destination) {"function":"g21_pack_context"}
  _ = loan.end(destination)
  captured:readbuf = borrow.read(ec)
  code:u32 = call(er,captured,es,ew,eq) {"function":"g21_digest"}
  _ = loan.end(captured)
  clearing:mutbuf = borrow.mut(ec)
  erased:u64 = call(clearing) {"function":"g21_erase"}
  _ = loan.end(clearing)
  _ = owner.drop(ec)
  ret(code)
block exhausted(xc:buffer)
  _ = owner.drop(xc)
  code_x:u32 = const() {"value":104}
  ret(code_x)
end
