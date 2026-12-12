"""Deterministic complete DTO admission cases; ordinary live bytes only."""
import itertools,json,random
FIELDS=("request_id","task_id","channel","user_id","session_id","text","idempotency_key","status",
"created_at_unix_ms","assigned_worker","assigned_at_unix_ms","model_output","provider_request_id",
"provenance_schema_version","llm_provenance","result_hash","verifier_status","resolution_code",
"commit_tx_hash","reveal_tx_hash","adapter_error","reputation_delta")
PROVENANCE=("provider","model","adapter","agent_protocol","compliance_profile")
BASE={"request_id":"request","task_id":7,"channel":"channel","user_id":"user","session_id":"session",
"text":"hello","idempotency_key":"key","status":"accepted","created_at_unix_ms":0}
PRESENT={"assigned_worker":"worker","assigned_at_unix_ms":(1<<128)-1,"model_output":"model output",
"provider_request_id":"provider request","provenance_schema_version":"v1",
"llm_provenance":dict(zip(PROVENANCE,("provider","model","adapter","protocol","profile"))),
"result_hash":"result","verifier_status":"verified","resolution_code":"resolved",
"commit_tx_hash":"commit","reveal_tx_hash":"reveal","adapter_error":"","reputation_delta":-2147483648}
FULL={**BASE,**PRESENT}
def encoded(value):return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode("utf-8")
def object_raw(pairs):return b"{"+b",".join(encoded(k)+b":"+v for k,v in pairs)+b"}"
def replace(field,value,*,full=True):
    base=FULL if full else BASE
    return object_raw([(k,value if k==field else encoded(v)) for k,v in base.items()]
                      +([] if field in base else [(field,value)]))
def nested(value):return replace("llm_provenance",value)
def cases(full_domain=True):
    seen=set()
    def row(name,raw,group="ordinary"):
        assert name not in seen;seen.add(name)
        return {"name":name,"group":group,"raw":raw}
    simple=[b"",b" ",b"\n\t",b"{}",b"[]",b"null",b"true",b"false",b"0",b"-0",b"1.5",
            b'""',b'"x"',b'{"request_id":"r"}',b"{" ,b"[",b"}",b"]",
            encoded(BASE),encoded(FULL),encoded({**BASE,**{k:None for k in PRESENT}})]
    for i,raw in enumerate(simple):yield row("basic-"+str(i),raw)
    keys=[k for k in BASE if isinstance(BASE[k],str)]
    for i,order in enumerate(itertools.permutations(keys)):
        pairs=[("created_at_unix_ms",encoded((1<<128)-1))]+[(k,encoded(BASE[k])) for k in order]+[("task_id",b"18446744073709551615")]
        yield row("required-string-order-"+str(i),object_raw(pairs),"field-order")
    all_keys=list(FULL)
    rng=random.Random(0xC70609A5)
    orders=[all_keys[n:]+all_keys[:n] for n in range(22)]
    orders+=[list(reversed(x)) for x in orders]
    for _ in range(1000):
        order=all_keys.copy();rng.shuffle(order);orders.append(order)
    for i,order in enumerate(orders):
        yield row("full-order-"+str(i),object_raw([(k,encoded(FULL[k])) for k in order]),"field-order")
    option_keys=list(PRESENT)
    for mask in range(1<<13):
        value={**BASE,**{k:PRESENT[k] for i,k in enumerate(option_keys) if mask>>i&1}}
        yield row("option-presence-"+str(mask),encoded(value),"optional-mask")
    for mask in range(32):
        value={k:PRESENT["llm_provenance"][k] for i,k in enumerate(PROVENANCE) if mask>>i&1}
        yield row("nested-option-presence-"+str(mask),nested(encoded(value)),"optional-mask")
        value={k:(value[k] if k in value else None) for k in PROVENANCE}
        yield row("nested-option-null-"+str(mask),nested(encoded(value)),"optional-mask")
    for mask in range(1<<9):
        value={k:v for i,(k,v) in enumerate(BASE.items()) if mask>>i&1}
        yield row("required-mask-"+str(mask),encoded(value),"missing")
    values=[b"null",b"true",b"false",b"0",b"1",b"-1",b"-0",b"2147483647",b"2147483648",
            b"-2147483648",b"-2147483649",b"9223372036854775807",b"9223372036854775808",
            b"-9223372036854775808",b"-9223372036854775809",b"18446744073709551615",
            b"18446744073709551616",str((1<<128)-1).encode(),str(1<<128).encode(),
            b"000",b"01",b"-01",b"1.0",b"1.5",b"1e0",b"1e-99999",b"1e99999",
            b"1e",b"1e+",b"1.",b"-",b".1",b"n",b"nul",b"nulx",b"truex",
            b'""',b'"text"',b'"\\u0000\\n\\r\\t"',encoded("汉字🙂"),b'"\\ud800"',
            b'"\\udfff"',b'"\\ud800\\udc00"',b'"\\ud800x"',b'"\\u12"',
            b'"\xff"',b'"\x00"',b'"\xc0\xaf"',b'"\\x"',b'"\\/"',b'"unterminated',
            b"[]",b"[null]",b"[1,2]",b"{}",b'{"x":1}',b"[",b"{",b"undefined",
            b"1"+b"0"*100,b"-"+b"9"*100,b"2.2250738585072014e-308",
            b"1.7976931348623157e308",b"1.7976931348623159e308"]
    for i,key in enumerate(FIELDS):
        for j,value in enumerate(values):
            yield row("field-type-"+str(i)+"-"+str(j),replace(key,value),"typed-values")
    for i,key in enumerate(PROVENANCE):
        for j,value in enumerate(values):
            pairs=[(k,value if k==key else b"null") for k in PROVENANCE]
            yield row("nested-type-"+str(i)+"-"+str(j),nested(object_raw(pairs)),"typed-values")
    for i,key in enumerate(FIELDS):
        first=FULL[key]
        for j,tail in enumerate((encoded(first),b"null",b"false",b"[",b'"\\ud800"')):
            pairs=[(k,encoded(v)) for k,v in FULL.items()]+[(key,tail)]
            yield row("duplicate-main-"+str(i)+"-"+str(j),object_raw(pairs),"duplicates")
        if key in PRESENT:
            pairs=[(k,b"null" if k==key else encoded(v)) for k,v in FULL.items()]+[(key,b"[")]
            yield row("duplicate-null-"+str(i),object_raw(pairs),"duplicates")
        # A duplicate key without its colon exercises the original map cleanup.
        prefix=object_raw([(k,encoded(v)) for k,v in FULL.items()])[:-1]+b","+encoded(key)
        for j,tail in enumerate((b"}",b" }",b":",b"",b",",b"]")):
            yield row("duplicate-cleanup-"+str(i)+"-"+str(j),prefix+tail,"duplicates")
    for i,key in enumerate(PROVENANCE):
        for j,value in enumerate((b"null",b'"present"')):
            pairs=[(key,value),(key,b"[")]
            yield row("duplicate-nested-"+str(i)+"-"+str(j),nested(object_raw(pairs)),"duplicates")
            prefix=object_raw([(key,value)])[:-1]+b","+encoded(key)
            for k,tail in enumerate((b"}",b" }",b":",b"",b",",b"]")):
                yield row("duplicate-nested-cleanup-"+str(i)+"-"+str(j)+"-"+str(k),nested(prefix+tail),"duplicates")
    seq=[FULL[k] for k in FIELDS]
    for size in range(23):
        value=encoded(seq[:size])
        yield row("sequence-prefix-"+str(size),value,"sequence")
        if size:yield row("sequence-comma-"+str(size),value[:-1]+b",]","sequence")
    yield row("sequence-extra",encoded(seq+[None]),"sequence")
    for size in range(6):
        value=encoded([None]*size)
        yield row("nested-sequence-prefix-"+str(size),nested(value),"sequence")
        if size:yield row("nested-sequence-comma-"+str(size),nested(value[:-1]+b",]"),"sequence")
    yield row("nested-sequence-extra",nested(encoded([None]*6)),"sequence")
    for i,key in enumerate(FIELDS):
        escaped=b'"'+b"".join(("\\u%04x"%c).encode() for c in key.encode())+b'"'
        pairs=[(k,encoded(v)) for k,v in FULL.items() if k!=key]
        raw=object_raw(pairs)[:-1]+b","+escaped+b":"+encoded(FULL[key])+b"}"
        yield row("escaped-main-key-"+str(i),raw,"strings")
    for i,key in enumerate(PROVENANCE):
        escaped=b'"'+b"".join(("\\u%04x"%c).encode() for c in key.encode())+b'"'
        yield row("escaped-nested-key-"+str(i),nested(b"{"+escaped+b':"value"}'),"strings")
    for i,value in enumerate(values):
        raw=object_raw([(k,encoded(v)) for k,v in BASE.items()]+[("ignored",value)])
        yield row("ignored-main-"+str(i),raw,"ignored")
        yield row("ignored-nested-"+str(i),nested(b'{"ignored":'+value+b"}"),"ignored")
    for i,tail in enumerate((b"",b" ",b"\r\n\t",b"x",b",",b"]",b"}",b"null",b"\x00",b"\xff")):
        yield row("trailing-"+str(i),encoded(BASE)+tail,"syntax")
    full=encoded(FULL)
    for i in range(len(full)):
        yield row("full-truncated-"+str(i),full[:i],"syntax")
    for i,key in enumerate((b'"\xff"',b'"\xed\xa0\x80"',b'"\\ud800"',b"1",b"null")):
        yield row("bad-main-key-"+str(i),b"{"+key+b":0}","strings")
        yield row("bad-nested-key-"+str(i),nested(b"{"+key+b":0}"),"strings")
    for depth in (128,129,3000,10000):
        raw=b"["*depth+b"0"+b"]"*depth
        yield row("deep-main-array-"+str(depth),object_raw([(k,encoded(v)) for k,v in BASE.items()]+[("ignored",raw)]),"depth")
        yield row("deep-nested-array-"+str(depth),nested(b'{"ignored":'+raw+b"}"),"depth")
    for depth in (128,3000):
        raw=b'{"x":'*depth+b"null"+b"}"*depth
        yield row("deep-main-object-"+str(depth),object_raw([(k,encoded(v)) for k,v in BASE.items()]+[("ignored",raw)]),"depth")
        yield row("deep-nested-object-"+str(depth),nested(b'{"ignored":'+raw+b"}"),"depth")
    for i,key in enumerate(("request_id","text","adapter_error")):
        value={**FULL,key:("x"*(1048576+i*101))}
        pairs=list(value.items());pairs.reverse()
        yield row("wide-reordered-"+str(i),object_raw([(k,encoded(v)) for k,v in pairs]),"wide")
    for i,key in enumerate(("provider","model","compliance_profile")):
        prov={**PRESENT["llm_provenance"],key:"q"*(1048576+i*101)}
        yield row("wide-provenance-"+str(i),nested(object_raw([(k,encoded(v)) for k,v in reversed(list(prov.items()))])),"wide")
    if full_domain:
        empty=encoded({**BASE,"text":""});limit=64*1024*1024
        raw=encoded({**BASE,"text":"z"*(limit-len(empty))})
        assert len(raw)==limit
        yield row("full-domain-exact-64m",raw,"full-domain")
        tiny=encoded(BASE);raw=b" "*(limit+1-len(tiny))+tiny
        assert len(raw)==limit+1
        yield row("full-domain-one-over-64m",raw,"full-domain")
