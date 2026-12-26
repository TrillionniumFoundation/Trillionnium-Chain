"""Author the AArch64 v3 image constructors from complete reviewed native bytes.

The five journal business operations remain separate original HIA programs.
These constructors only copy an explicit payload and emit platform literals.
"""
import hashlib
import struct
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

READER_REQUEST = b"WJRIM003"
OWNER_REQUEST = b"WJISIMG3"
READER_BYTES = 61440
READER_SHA256 = "fd8188e7e3ff1c70b32eb39a4aed9efe0073dabaf53ccf882438418ee7fc1e41"
OWNER_BYTES = 68952
OWNER_SHA256 = "6f7b76222bd9d1dd9ef573ce24ededa3e89bfc9cbb981d0d3ec3774b0a424ce9"
VALIDATOR_BYTES = 33712
VALIDATOR_SHA256 = "d48c7d6df4ac714f580aa4966bfbef187244731a08ac2adaa5b02c7ddc450c19"
RX_BYTES = 57344

def require(value, message):
    if not value:
        raise ValueError(message)

def exact(raw, size, sha256):
    require(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha256,
            "Complete reviewed constructor input differs")

def sections(raw):
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(h[0] == b"\x7fELF\x02\x01\x01" + bytes(9) and h[1:3] == (1, 183)
            and h[11] == 64 and 0 < h[13] < h[12], "Original AArch64 object geometry")
    table = [struct.unpack_from("<IIQQQQIIQQ", raw, h[6] + 64*i) for i in range(h[12])]
    names = raw[table[h[13]][4]:table[h[13]][4]+table[h[13]][5]]
    result = {}
    for s in table:
        end = names.index(0, s[0])
        name = names[s[0]:end].decode("ascii")
        require(name not in result, "Unique original section names")
        if name:
            result[name] = s
    return result

def generate(tag, reference, payload, windows, module):
    require(len(tag) == 8 and len(reference) % 8 == 0 and windows,
            "Fixed constructor request and complete word geometry")
    occupied = set()
    for target, source, size in windows:
        require(target % 8 == source % 8 == size % 8 == 0 and size > 0
                and target + size <= len(reference) and source + size <= len(payload)
                and reference[target:target+size] == payload[source:source+size],
                "Complete actual payload window")
        span = set(range(target, target+size, 8))
        require(not occupied.intersection(span), "Disjoint constructor payload windows")
        occupied.update(span)
    source = f'''hia-asm.v1 hepta.hia.program.v8 {module}

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  exact:usize = const() {{"value":{8+len(payload)}}}
  valid:bool = compare.eq(n,exact)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(tag,"little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{len(reference)}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
'''
    for i in range(len(windows)):
        source += f'  copied_{i}:u64 = call(request,image) {{"function":"wjis_payload_{i}"}}\n'
    source += f'''  size:u32 = const() {{"value":{len(reference)}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    zeroer = MAIN[MAIN.index("fn wpio_prefix"):]
    require(zeroer.count('"value":4096') == 1, "Fixed original HIA zeroing helper")
    source += zeroer.replace('"value":4096', '"value":'+str(len(reference)), 1)
    words = [(at, int.from_bytes(reference[at:at+8], "little"))
             for at in range(0, len(reference), 8)
             if at not in occupied and any(reference[at:at+8])]
    groups = [words[i:i+128] for i in range(0, len(words), 128)]
    for i in range(len(groups)):
        source += f'  literals_{i}:u64 = call(out) {{"function":"wjis_literals_{i}"}}\n'
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for i, group in enumerate(groups):
        source += f'fn wjis_literals_{i}(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\nblock entry(out:mutbuf)\n'
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for i, (target, offset, size) in enumerate(windows):
        source += f'''fn wjis_payload_{i}(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  jump loop(request,image,zero)
block loop(request:readbuf,image:mutbuf,index:u64)
  size:u64 = const() {{"value":{size}}}
  complete:bool = compare.eq(index,size)
  branch complete done() copy(request,image,index)
block copy(request:readbuf,image:mutbuf,index:u64)
  prefix:u64 = const() {{"value":{8+offset}}}
  input_offset:u64 = int.add.wrap(index,prefix)
  input_index:usize = int.cast(input_offset) {{"mode":"wrap"}}
  byte:u8 = buffer.load(request,input_index)
  target:u64 = const() {{"value":{target}}}
  output_offset:u64 = int.add.wrap(index,target)
  output_index:usize = int.cast(output_offset) {{"mode":"wrap"}}
  _ = buffer.store(image,output_index,byte)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(index,one)
  jump loop(request,image,next)
block done()
  zero:u64 = const() {{"value":0}}
  ret(zero)
end

'''
    return unique_values(source).encode().removesuffix(b"\n")

def reader(reference, validator):
    exact(reference, READER_BYTES, READER_SHA256)
    exact(validator, VALIDATOR_BYTES, VALIDATOR_SHA256)
    return generate(READER_REQUEST, reference, validator, ((8192, 0, VALIDATOR_BYTES),),
                    "trnm_worker_journal_ingress_v3_reader_aarch64_constructor_v1")

def owner(reference, reader_image):
    exact(reference, OWNER_BYTES, OWNER_SHA256)
    exact(reader_image, READER_BYTES, READER_SHA256)
    table = sections(reference)
    rx, rw = table[".wjt_read_rx"], table[".wjt_read_rw"]
    require(rx[1:3] == (1, 6) and rw[1:3] == (1, 3)
            and rx[5] == RX_BYTES and rw[5] == 4096,
            "Complete owned reader RX and RW sections")
    windows = ((rx[4], 0, RX_BYTES), (rw[4], RX_BYTES, 4096))
    return generate(OWNER_REQUEST, reference, reader_image, windows,
                    "trnm_worker_journal_ingress_v3_owner_aarch64_constructor_v1")
