"""Original from_str/to_vec corpus for complete SubmissionRecord decoding."""
import itertools
import json
import random
FIELDS=("ts_unix_ms","task_id","worker","nonce","commit_hash","result_hash",
        "salt_hex","commit_cmd","reveal_cmd")
BASE=(b"340282366920938463463374607431768211455",b"18446744073709551615",
      '"worker🙂\\u0000end"'.encode(),b"18446744073709551615",b'"commit"',b'"result"',
      b'"salt"',b'"commit command"',b'"reveal command"')
def record(values=BASE,order=range(9),keys=None):
    keys=keys or [json.dumps(name).encode() for name in FIELDS]
    return b"{"+b",".join(keys[i]+b":"+values[i] for i in order)+b"}"
def cases(full_domain=True):
    seen = set()
    def row(name, raw, group="ordinary", pipeline=False):
        raw = bytes(raw)
        if raw in seen:
            return None
        seen.add(raw)
        return {"name":name,"raw":raw,"group":group,"pipeline":pipeline}

    def emit(name, raw, group="ordinary", pipeline=False):
        item = row(name,raw,group,pipeline)
        return [] if item is None else [item]

    for i in range(137):
        values=[str((1<<128)-1-i).encode(),str(i*i+17).encode(),
                json.dumps("worker-"+str(i)+"汉🙂",ensure_ascii=False).encode(),
                b"null" if i&1 else str((1<<64)-1-i).encode()]
        values.extend(json.dumps(name+"-"+str(i)+'"\\\n\x00',ensure_ascii=False).encode()
                      for name in ("commit","result","salt","commit_cmd","reveal_cmd"))
        shift=i%9;order=list(range(shift,9))+list(range(shift))
        yield from emit("actual-native-pipeline-"+str(i),record(values,order),"pipeline",True)
    order_rng=random.Random(0x5B0F006)
    orders=[]
    for shift in range(9):
        order=list(range(shift,9))+list(range(shift));orders.extend((order,order[::-1]))
    for _ in range(2048):
        order=list(range(9));order_rng.shuffle(order);orders.append(order)
    for i,order in enumerate(orders):
        yield from emit("field-order-"+str(i),record(order=order))
    for mask in range(512):
        selected=[i for i in range(9) if mask>>i&1]
        for order in (selected,selected[::-1]):
            yield from emit("presence-"+str(mask)+"-"+str(order),record(order=order))
    for token in (b"null",b"0",b"18446744073709551615"):
        values=list(BASE);values[3]=token
        yield from emit("nullable-nonce-"+token.decode(),record(values))
        yield from emit("nullable-sequence-"+token.decode(),b"["+b",".join(values)+b"]")

    scalars = [b"", b" ", b"\n\t", b"null", b"true", b"false", b"nul", b"truX",
               b"fals", b"NAN", b"NaN", b"Infinity", b"-Infinity", b"+1", b"-", b".1",
               b"0", b"1", b"-0", b"00", b"01", b"-00", b"0.", b"1.",
               b"0e", b"0e+", b"1e-", b"1e+2", b"1E02", b"1e400", b"-1e400",
               b"0e999999999999999999999999999999", b"1e-999999999999999999999999",
               b"1.7976931348623157e308", b"1.7976931348623159e308",
               b"2.2250738585072014e-308", b"4.9406564584124654e-324",
               b'""', b'"accepted"', b'"\\u0000"', b'"\\n\\r\\t\\b\\f\\\\\\/"',
               b'"\\ud800\\udc00"', b'"\\udbff\\udfff"', b'"\\ud800"',
               b'"\\udc00"', b'"\\uD800x"', b'"\\u123"', b'"\\uxxxx"',
               b'"\\q"', b'"\\', b'"', b'"\x00"', b'"\n"', b'"\xff"',
               b'"\xc0\x80"', b'"\xed\xa0\x80"', b'"\xf4\x90\x80\x80"',
               b'"\xc2x"', b'"\xff\\q"', b'"\xff"',
               b"[]", b"[", b"[,]", b"{}", b"{", b'{"x":0}']
    scalars += [json.dumps("".join(chr(x) for x in values), ensure_ascii=False).encode()
                for values in ((0x7f,0x80,0x7ff,0x800,0xd7ff,0xe000,0xffff,0x10000,0x10ffff),
                               (0x2028,0x2029,0xfeff), (9,10,13,0,31,32))]
    numbers = {0, 1, 5, 9, 10, 15, 16, 2**32-1, 2**32, 2**63-1, 2**63,
               2**64-1, 2**64, 2**64+1, 2**96-1, 2**127-1, 2**127,
               2**128-2, 2**128-1, 2**128, 2**128+1, 10**39-1, 10**40}
    for n in sorted(numbers):
        scalars += [str(n).encode(), ("-"+str(n)).encode(),
                    (str(n)+".0").encode(), (str(n)+"e0").encode()]
    for i, raw in enumerate(scalars):
        yield from emit("top-"+str(i), raw)
        for field in range(9):
            values = list(BASE); values[field] = raw
            yield from emit("typed-"+str(field)+"-"+str(i), record(values))
            yield from emit("sequence-typed-"+str(field)+"-"+str(i), b"["+b",".join(values)+b"]")

    rng = random.Random(70609)
    for i in range(900):
        number = rng.getrandbits(rng.choice((8,32,64,96,127,128,129,160,256)))
        values = list(BASE); values[0] = str(number).encode()
        yield from emit("timestamp-integer-"+str(i), record(values))
    for n in (10, 39, 40, 100, 1000):
        for first in (b"0", b"1", b"9", b"-9"):
            values = list(BASE); values[0] = first+b"9"*n
            yield from emit("timestamp-long-"+str(n)+"-"+first.hex(), record(values))

    for field in range(9):
        key = json.dumps(FIELDS[field]).encode()
        good = b"{"+key+b":"+BASE[field]+b","
        for end in (b":0}", b":null}", b' : "\\q"}', b"}", b" ", b"", b" ]", b"\n}"):
            yield from emit("duplicate-early-"+str(field)+"-"+end.hex(), good+key+end)
        for first in (BASE[field], b"null", b'""'):
            values = list(BASE); values[field] = first
            prefix = record(values)[:-1]
            for value in (BASE[field], b"null", b"[]", b"", b'"\\q"'):
                yield from emit("duplicate-full-"+str(field)+"-"+first.hex()+"-"+value.hex(),
                                prefix+b","+key+b":"+value+b"}")
    for name in FIELDS:
        escaped = '"'+''.join("\\u%04x" % ord(ch) for ch in name)+'"'
        keys = [json.dumps(key).encode() for key in FIELDS]
        keys[FIELDS.index(name)] = escaped.encode()
        yield from emit("escaped-key-"+name, record(keys=keys))
    for length in range(12):
        values = [*BASE, b"null", b"null", b"null"][:length]
        yield from emit("sequence-length-"+str(length), b"["+b",".join(values)+b"]")
        yield from emit("sequence-tail-comma-"+str(length), b"["+b",".join(values)+b",]")
        yield from emit("sequence-tail-eof-"+str(length), b"["+b",".join(values)+b",")
        yield from emit("sequence-bare-eof-"+str(length), b"["+b",".join(values))
    for raw in scalars:
        yield from emit("unknown-"+raw.hex(), record()[:-1]+b',"unknown":'+raw+b"}")
        yield from emit("unknown-first-"+raw.hex(), b'{"unknown":'+raw+b","+record()[1:])
    for key in (b'"unknown"', b'"\\ud800"', b'"\xff"', b'"\\u0077orker"', b"7"):
        yield from emit("map-key-"+key.hex(), record()[:-1]+b","+key+b":null}")

    minimal=(b"0",b"1",b'""',b"null",b'""',b'""',b'""',b'""',b'""')
    samples=(record(),b"["+b",".join(BASE)+b"]",record(minimal),
             b'{"unknown":[{"a":"\\ud800","b":1e99999}],'+record(minimal)[1:])
    for sample_id, raw in enumerate(samples):
        for at in range(len(raw)+1):
            yield from emit("truncated-"+str(sample_id)+"-"+str(at), raw[:at])
        for at in range(len(raw)):
            for byte in (0,9,10,13,32,34,44,45,46,48,58,59,91,92,93,102,110,116,123,125,128,255):
                yield from emit("byte-change-"+str(sample_id)+"-"+str(at)+"-"+str(byte),
                                raw[:at]+bytes([byte])+raw[at+1:])
        for suffix in (b" ",b"\n",b"\r\t",b"\x00",b"0",b"{}"):
            yield from emit("trailing-"+str(sample_id)+"-"+suffix.hex(),raw+suffix)
    for depth in (127,128,129,3000,10000):
        yield from emit("ignored-array-depth-"+str(depth),
                        record()[:-1]+b',"unknown":'+b"["*depth+b"0"+b"]"*depth+b"}","depth")
    depth = 3000
    yield from emit("ignored-object-depth-3000",
                    record()[:-1]+b',"unknown":'+b'{"x":'*depth+b'"\\ud800"'+b"}"*depth+b"}","depth")
    for count in (1001,10001):
        yield from emit("unknown-field-count-"+str(count),
                        record()[:-1]+b',"unknown":null'*count+b"}","large")
    width = (1 << 20)+37
    for field in (2,4,8):
        values = list(BASE); values[field] = b'"'+b"x"*width+b'"'
        yield from emit("wide-string-field-"+str(field),record(values),"wide")
    yield from emit("wide-leading-whitespace",b" "*width+record(),"wide")
    yield from emit("wide-ignored-invalid-utf8",
                    record()[:-1]+b',"unknown":"'+b"\xff"*width+b'"}',"wide")
    yield from emit("wide-timestamp-overflow",
                    b'{"ts_unix_ms":'+b"9"*width+b',"task_id":1,"worker":"w","nonce":null,"commit_hash":"","result_hash":"","salt_hex":"","commit_cmd":"","reveal_cmd":""}',"wide")

    if full_domain:
        values=list(BASE);values[2]=b'""'
        exact=(64 << 20)-len(record(values))
        values[2]=b'"'+b"x"*exact+b'"'
        raw=record(values)
        assert len(raw)==64 << 20
        yield from emit("exact-64mib-complete-string",raw,"full-domain")
        raw=b" "*((64 << 20)+1-len(record()))+record()
        assert len(raw)==(64 << 20)+1
        yield from emit("one-over-64mib-no-parser-cap",raw,"full-domain")
