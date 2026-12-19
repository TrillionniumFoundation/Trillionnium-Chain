"""Typed Ack DTOs and ordinary private-ABI boundaries for the original serializer."""
import itertools,json,random,struct
U64=(1<<64)-1
NAMES=("status","commit_tx_hash","reveal_tx_hash","reason_code","run_id")
def packet(ts=0,task=1,strings=("accepted",None,None,None,None),order=(0,1,2,3,4)):
    assert 0<=ts<1<<128 and 0<=task<1<<64 and strings[0] is not None
    assert sorted(order)==list(range(5))
    values=[v.encode("utf-8") if isinstance(v,str) else v for v in strings]
    words=[0]*32;words[0]=int.from_bytes(b"WJACKR01","little");words[10]=U64
    words[12]=ts&U64;words[13]=ts>>64;words[14]=task;arena=bytearray()
    for i in order:
        if values[i] is not None:
            words[15]|=1<<i;words[16+2*i]=len(arena);words[17+2*i]=len(values[i])
            arena.extend(values[i])
    words[26]=len(arena);words[1]=256+len(arena)
    return struct.pack("<32Q",*words)+arena
def json_line(ts=0,task=1,strings=("accepted",None,None,None,None),*,reverse=False):
    dto={"ts_unix_ms":ts,"task_id":task,**dict(zip(NAMES,strings,strict=True))}
    if reverse:dto=dict(reversed(list(dto.items())))
    return json.dumps(dto,ensure_ascii=False,separators=(",",":")).encode("utf-8")
def mutate(raw,word,value):
    result=bytearray(raw);struct.pack_into("<Q",result,word*8,value);return bytes(result)
def cases(full_domain=True):
    seen=set()
    def row(name,raw,group="ordinary",*,capacity=None,scratch=128,decoder_json=None):
        assert name not in seen;seen.add(name)
        value={"name":name,"group":group,"raw":raw,"output_capacity":len(raw)*6+1024 if capacity is None else capacity,"scratch_capacity":scratch}
        if decoder_json is not None:value["decoder_json"]=decoder_json
        return value
    times={0,1,(1<<53)-1,1<<53,(1<<64)-1,1<<64,(1<<127)-1,1<<127,(1<<128)-1}
    for p in range(1,39):times.update((10**p-1,10**p))
    tasks=(0,1,(1<<31)-1,1<<31,(1<<32)-1,1<<32,(1<<53)-1,1<<53,(1<<63)-1,1<<63,U64)
    for i,ts in enumerate(sorted(times)):
        for j,task in enumerate(tasks):
            strings=("accepted","commit","reveal",None,"run")
            yield row("integers-"+str(i)+"-"+str(j),packet(ts,task,strings),"integers")
    strings=["","plain",'"',"\\","/","\b\t\n\f\r",'"\\/\u2028\u2029',"\x7f\u0080","\u00a0",
             "\u07ff","\u0800","\ud7ff","\ue000","\uffff","\U00010000","\U0010ffff",
             "汉字🙂","a\x00b","\r\n","accepted","rejected","accepted\x00"," ACCEPTED "]
    strings.extend(chr(i) for i in range(32))
    strings.append("".join(chr(i) for i in range(128)))
    for i,value in enumerate(strings):
        for field in range(5):
            values=["base","commit","reveal","reason","run"];values[field]=value
            raw=packet((1<<128)-1,U64,values,tuple(reversed(range(5))))
            yield row("strings-"+str(i)+"-"+str(field),raw,"strings",
                      decoder_json=json_line((1<<128)-1,U64,values,reverse=True) if field==0 else None)
    for i,options in enumerate(itertools.product((None,"","present"),repeat=4)):
        values=("status",*options)
        yield row("optional-"+str(i),packet(17,29,values),"options",
                  decoder_json=json_line(17,29,values,reverse=True))
    values=("status","commit","reveal","reason","run")
    for i,order in enumerate(itertools.permutations(range(5))):
        yield row("arena-order-"+str(i),packet(5,13,values,order),"arena-order")
    # Present empty strings may have any in-bounds zero-length position.
    empty=packet(0,1,("abc","",None,None,None))
    yield row("empty-span-interior",mutate(empty,18,1),"arena-order")
    rng=random.Random(0xACCE006)
    for i in range(256):
        values=[]
        alphabet=['a','"',"\\","\x00","\n","汉","🙂"]
        for _ in range(5):
            values.append("".join(rng.choice(alphabet) for _ in range(rng.randrange(0,80))))
        order=list(range(5));rng.shuffle(order)
        yield row("varied-"+str(i),packet(rng.getrandbits(128),rng.getrandbits(64),values,order),"varied")
    base=packet()
    for size in range(256):
        yield row("truncated-"+str(size),base[:size],"private-refusal",capacity=256)
    yield row("truncated-arena",base[:-1],"private-refusal",capacity=256)
    yield row("trailing-private-byte",base+b"x","private-refusal",capacity=256)
    for word in (0,1,*range(2,10),10,11,*range(27,32)):
        yield row("header-word-"+str(word),mutate(base,word,17),"private-refusal",capacity=256)
    for mask in (0,2,30,32,33):
        yield row("presence-mask-"+str(mask),mutate(base,15,mask),"private-refusal",capacity=256)
    yield row("arena-length",mutate(base,26,8),"private-refusal",capacity=256)
    yield row("status-offset",mutate(base,16,1),"private-refusal",capacity=256)
    yield row("status-length",mutate(base,17,9),"private-refusal",capacity=256)
    yield row("none-offset",mutate(base,18,1),"private-refusal",capacity=256)
    yield row("none-length",mutate(base,19,1),"private-refusal",capacity=256)
    joined=packet(0,1,("abc","def",None,None,None))
    yield row("overlapping-spans",mutate(joined,18,0),"private-refusal",capacity=256)
    yield row("arena-hole",mutate(joined,17,2),"private-refusal",capacity=256)
    bad_utf8=(b"\x80",b"\xc0\xaf",b"\xc1\x80",b"\xc2",b"\xe0\x80\x80",b"\xed\xa0\x80",
              b"\xed\xbf\xbf",b"\xf0\x80\x80\x80",b"\xf4\x90\x80\x80",b"\xf5\x80\x80\x80",
              b"\xff",b"\xf0\x9f\x99",b"\xe2x\x80",b"\xf0\x9fxx")
    for i,value in enumerate(bad_utf8):
        for field in range(5):
            values=[b"base",b"commit",b"reveal",b"reason",b"run"];values[field]=value
            yield row("utf8-refusal-"+str(i)+"-"+str(field),packet(0,1,values),"private-refusal",capacity=256)
    line=json_line();required=len(line)+16
    for capacity in (0,1,15,required-1,required,required+17):
        yield row("output-capacity-"+str(capacity),base,"capacity",capacity=capacity)
    for scratch in (0,1,127,128,145):
        yield row("scratch-capacity-"+str(scratch),base,"capacity",capacity=required+17,scratch=scratch)
    for scratch in (0,127,128):
        yield row("invalid-precedence-"+str(scratch),b"","capacity",capacity=0,scratch=scratch)
    for i,field in enumerate((0,1,4)):
        values=["status","commit","reveal","reason","run"];values[field]="x"*(1048576+i)
        line=json_line((1<<128)-1,U64,values)
        yield row("wide-"+str(field),packet((1<<128)-1,U64,values,(4,3,2,1,0)),"wide",capacity=len(line)+33)
    if full_domain:
        empty=len(json_line(strings=("",None,None,None,None)))
        for target in (64*1024*1024-1,64*1024*1024,64*1024*1024+1):
            value="z"*(target-empty);raw=packet(strings=(value,None,None,None,None))
            yield row("full-output-"+str(target),raw,"full-domain",capacity=target+33)
