"""Ordinary typed DTOs for all three active original worker serializers."""
import itertools,json,random,struct
U64=(1<<64)-1
DEFAULTS={1:("run","event","accepted","reason"),2:("run","queued","note"),
          3:("worker","commit","result","salt","commit command","reveal command")}
NAMES={1:("run_id","event_type","status","reason_code"),2:("run_id","state","note"),
       3:("worker","commit_hash","result_hash","salt_hex","commit_cmd","reveal_cmd")}
def packet(kind,ts=0,task=1,strings=None,*,commit_rc=0,reveal_rc=0,nonce=None,order=None):
    assert kind in (1,2,3) and 0<=ts<1<<128 and 0<=task<1<<64
    values=DEFAULTS[kind] if strings is None else strings
    assert len(values)==len(DEFAULTS[kind])
    assert -(1<<31)<=commit_rc<(1<<31) and -(1<<31)<=reveal_rc<(1<<31)
    assert kind==1 or commit_rc==reveal_rc==0
    assert nonce is None or kind==3 and 0<=nonce<1<<64
    order=tuple(range(len(values))) if order is None else order
    assert sorted(order)==list(range(len(values)))
    values=[v.encode("utf-8") if isinstance(v,str) else v for v in values]
    words=[0]*32;words[0]=int.from_bytes(b"WJLOGR01","little");words[2]=kind
    words[3]=commit_rc&0xffffffff;words[4]=reveal_rc&0xffffffff
    words[5]=int(nonce is not None);words[6]=nonce or 0
    words[12]=ts&U64;words[13]=ts>>64;words[14]=task;words[15]=(1<<len(values))-1
    arena=bytearray()
    for i in order:
        words[16+2*i]=len(arena);words[17+2*i]=len(values[i]);arena.extend(values[i])
    words[28]=len(arena);words[1]=256+len(arena)
    return struct.pack("<32Q",*words)+arena
def json_line(kind,ts=0,task=1,strings=None,*,commit_rc=0,reveal_rc=0,nonce=None):
    values=DEFAULTS[kind] if strings is None else strings
    if kind==1:
        dto={"ts_unix_ms":ts,"run_id":values[0],"event_type":values[1],"task_id":task,
             "status":values[2],"reason_code":values[3],"commit_rc":commit_rc,"reveal_rc":reveal_rc}
    elif kind==2:
        dto={"ts_unix_ms":ts,"run_id":values[0],"task_id":task,"state":values[1],"note":values[2]}
    else:
        dto={"ts_unix_ms":ts,"task_id":task,"worker":values[0],"nonce":nonce,
             **dict(zip(NAMES[3][1:],values[1:],strict=True))}
    return json.dumps(dto,ensure_ascii=False,separators=(",",":")).encode("utf-8")
def mutate(raw,word,value):
    result=bytearray(raw);struct.pack_into("<Q",result,word*8,value);return bytes(result)
def cases(full_domain=True):
    seen=set()
    def row(name,raw,kind,group,*,capacity=None,scratch=128):
        name=str(kind)+"-"+name;assert name not in seen;seen.add(name)
        return {"name":name,"record_kind":kind,"group":group,"raw":raw,
                "output_capacity":len(raw)*6+1024 if capacity is None else capacity,
                "scratch_capacity":scratch}
    times={0,1,(1<<53)-1,1<<53,U64,1<<64,(1<<127)-1,1<<127,(1<<128)-1}
    for p in range(1,39):times.update((10**p-1,10**p))
    tasks=(0,1,(1<<31)-1,1<<31,(1<<32)-1,1<<32,(1<<53)-1,1<<53,(1<<63)-1,1<<63,U64)
    for kind in (1,2,3):
        for i,ts in enumerate(sorted(times)):
            for j,task in enumerate(tasks):
                yield row("integers-"+str(i)+"-"+str(j),packet(kind,ts,task),kind,"integers")
    signed=(-(1<<31),-(1<<31)+1,-100,-1,0,1,127,128,(1<<31)-2,(1<<31)-1)
    for i,commit in enumerate(signed):
        for j,reveal in enumerate(signed):
            yield row("signed-"+str(i)+"-"+str(j),
                      packet(1,(1<<128)-1,U64,commit_rc=commit,reveal_rc=reveal),1,"signed")
    for i,ts in enumerate((0,(1<<128)-1)):
        for j,nonce in enumerate((None,*tasks)):
            yield row("nonce-"+str(i)+"-"+str(j),packet(3,ts,U64,nonce=nonce),3,"nonce")
    strings=["","plain",'"',"\\","/","\b\t\n\f\r",'"\\/\u2028\u2029',"\x7f\u0080","\u00a0",
             "\u07ff","\u0800","\ud7ff","\ue000","\uffff","\U00010000","\U0010ffff",
             "汉字🙂","a\x00b","\r\n","accepted","rejected","accepted\x00"," ACCEPTED "]
    strings.extend(chr(i) for i in range(32));strings.append("".join(chr(i) for i in range(128)))
    for kind in (1,2,3):
        for i,value in enumerate(strings):
            for field in range(len(DEFAULTS[kind])):
                values=list(DEFAULTS[kind]);values[field]=value
                yield row("strings-"+str(i)+"-"+str(field),
                          packet(kind,(1<<128)-1,U64,values,order=tuple(reversed(range(len(values))))),
                          kind,"strings")
        for i,order in enumerate(itertools.permutations(range(len(DEFAULTS[kind])))):
            yield row("arena-order-"+str(i),packet(kind,5,13,order=order),kind,"arena-order")
        for i in range(len(DEFAULTS[kind])):
            values=list(DEFAULTS[kind]);values[i]=""
            raw=packet(kind,strings=values)
            yield row("empty-span-interior-"+str(i),mutate(raw,16+2*i,1),kind,"arena-order")
    rng=random.Random(0x10C3C006)
    for kind in (1,2,3):
        for i in range(128):
            alphabet=['a','"',"\\","\x00","\n","汉","🙂"]
            values=["".join(rng.choice(alphabet) for _ in range(rng.randrange(0,80)))
                    for _ in DEFAULTS[kind]]
            order=list(range(len(values)));rng.shuffle(order)
            kw={}
            if kind==1:kw={"commit_rc":rng.randrange(-(1<<31),1<<31),"reveal_rc":rng.randrange(-(1<<31),1<<31)}
            if kind==3:kw={"nonce":None if rng.randrange(2) else rng.getrandbits(64)}
            yield row("varied-"+str(i),packet(kind,rng.getrandbits(128),rng.getrandbits(64),
                                             values,order=order,**kw),kind,"varied")
    for kind in (1,2,3):
        raw=packet(kind)
        for size in range(256):yield row("truncated-"+str(size),raw[:size],kind,"private-refusal",capacity=256)
        yield row("truncated-arena",raw[:-1],kind,"private-refusal",capacity=256)
        yield row("trailing-private-byte",raw+b"x",kind,"private-refusal",capacity=256)
        for word in (0,1,*range(7,12),28,*range(29,32)):
            yield row("header-word-"+str(word),mutate(raw,word,U64),kind,"private-refusal",capacity=256)
        for value in (0,4,U64):
            yield row("invalid-kind-"+str(value),mutate(raw,2,value),kind,"private-refusal",capacity=256)
        for value in (0,1,64,U64):
            yield row("mask-"+str(value),mutate(raw,15,value),kind,"private-refusal",capacity=256)
        for word in (16,17):
            yield row("field-out-of-arena-"+str(word),mutate(raw,word,U64),kind,"private-refusal",capacity=256)
        for slot in range(len(DEFAULTS[kind]),6):
            for word in (16+2*slot,17+2*slot):
                yield row("unused-slot-"+str(word),mutate(raw,word,1),kind,"private-refusal",capacity=256)
        yield row("overlap",mutate(raw,18,0),kind,"private-refusal",capacity=256)
        first_size=len(DEFAULTS[kind][0].encode())
        yield row("arena-hole",mutate(raw,17,first_size-1),kind,"private-refusal",capacity=256)
        for word,value in ((3,1<<32),(4,U64),(5,2),(6,1)):
            yield row("scalar-"+str(word),mutate(raw,word,value),kind,"private-refusal",capacity=256)
        needed=16+len(json_line(kind))
        for capacity in (0,1,15,needed-1,needed,needed+17):
            yield row("output-capacity-"+str(capacity),raw,kind,"capacity",capacity=capacity)
        for scratch in (0,1,127,128,145):
            yield row("scratch-capacity-"+str(scratch),raw,kind,"capacity",capacity=needed+17,scratch=scratch)
        for scratch in (0,127,128):
            yield row("invalid-precedence-"+str(scratch),b"",kind,"capacity",capacity=0,scratch=scratch)
    bad_utf8=(b"\x80",b"\xc0\xaf",b"\xc1\x80",b"\xc2",b"\xe0\x80\x80",b"\xed\xa0\x80",
              b"\xed\xbf\xbf",b"\xf0\x80\x80\x80",b"\xf4\x90\x80\x80",b"\xf5\x80\x80\x80",
              b"\xff",b"\xf0\x9f\x99",b"\xe2x\x80",b"\xf0\x9fxx")
    for kind in (1,2,3):
        for i,value in enumerate(bad_utf8):
            for field in range(len(DEFAULTS[kind])):
                values=list(DEFAULTS[kind]);values[field]=value
                yield row("utf8-"+str(i)+"-"+str(field),packet(kind,strings=values),kind,"private-refusal",capacity=256)
        for field in range(len(DEFAULTS[kind])):
            values=list(DEFAULTS[kind]);values[field]="x"*(1048576+field)
            line=json_line(kind,(1<<128)-1,U64,values)
            yield row("wide-"+str(field),packet(kind,(1<<128)-1,U64,values),kind,"wide",capacity=len(line)+33)
    if full_domain:
        for kind,target in ((1,(64<<20)-1),(2,64<<20),(3,(64<<20)+1)):
            values=list(DEFAULTS[kind]);values[-1]=""
            kw={"commit_rc":-(1<<31),"reveal_rc":(1<<31)-1} if kind==1 else {"nonce":U64} if kind==3 else {}
            empty=len(json_line(kind,(1<<128)-1,U64,values,**kw))
            values[-1]="z"*(target-empty)
            yield row("full-output-"+str(target),packet(kind,(1<<128)-1,U64,values,**kw),
                      kind,"full-domain",capacity=target+33)
