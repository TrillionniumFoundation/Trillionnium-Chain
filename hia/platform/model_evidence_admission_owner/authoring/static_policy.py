"""Compile the immutable original development evidence policy into private data.

No caller supplies source mapping, control coefficients, task rows or policy
hashes. The emitted HIA decompresses this exact source-bound table and performs
runtime control-model hashing and full integer inference itself.
"""
from __future__ import annotations
import collections
import hashlib
import json
from pathlib import Path
import struct

POLICIES = (
    'config/pon/model-evidence-v3.json',
    'config/pon/model-evolution-v5.json',
    'config/pon/public-evaluation-model-evolution-v5.json',
    'config/pon/model-family-evolution-v3.json',
)


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def domain_hash(tag: bytes, *parts: bytes) -> bytes:
    body = b'TRNM-PON1\0' + struct.pack('<H', len(tag)) + tag
    return hashlib.sha256(body+b''.join(struct.pack('<I',len(p))+p for p in parts)).digest()


def pack(raw: bytes) -> bytes:
    """Deterministic bounded LZ77, literals 1..128, copies 3..130."""
    positions = collections.defaultdict(collections.deque)
    encoded = bytearray(); literal = bytearray(); at = 0
    def flush():
        if literal:
            encoded.append(len(literal)-1); encoded.extend(literal); literal.clear()
    def remember(position):
        key=raw[position:position+3]; bucket=positions[key]
        bucket.append(position)
        while bucket and (position-bucket[0]>65535 or len(bucket)>64):bucket.popleft()
    while at < len(raw):
        best=0; distance=0
        for previous in reversed(positions.get(raw[at:at+3], ())):
            if not 0<at-previous<=65535:continue
            length=0
            while length<130 and at+length<len(raw) and raw[previous+length]==raw[at+length]:
                length+=1
            if length>best:best=length;distance=at-previous
            if best==130:break
        if best>=3:
            flush();encoded.append(128+best-3);encoded.extend(struct.pack('<H',distance))
            for position in range(at,at+best):remember(position)
            at+=best
        else:
            literal.append(raw[at]);remember(at);at+=1
            if len(literal)==128:flush()
    flush()
    if unpack(bytes(encoded),len(raw)) != raw:raise ValueError('Compressed policy round trip differs')
    return bytes(encoded)


def unpack(encoded: bytes, expected: int) -> bytes:
    out=bytearray();at=0
    while at<len(encoded):
        token=encoded[at];at+=1
        if token<128:
            length=token+1
            if at+length>len(encoded):raise ValueError('Truncated policy literal')
            out.extend(encoded[at:at+length]);at+=length
        else:
            if at+2>len(encoded):raise ValueError('Truncated policy copy')
            distance=int.from_bytes(encoded[at:at+2],'little');at+=2
            if not 0<distance<=len(out):raise ValueError('Invalid policy copy distance')
            for _ in range(token-128+3):out.append(out[-distance])
        if len(out)>expected:raise ValueError('Oversize policy table')
    if len(out)!=expected:raise ValueError('Short policy table')
    return bytes(out)


def policy(repository: Path) -> dict:
    raw={name:(repository/name).read_bytes() for name in POLICIES}
    values={name:json.loads(body) for name,body in raw.items()}
    p,e,q,f=(values[name] for name in POLICIES)
    expected={'schema':'native-integer-model-evidence-v3','profile':'linear-factor-evidence-dev-v3',
      'consensus_revision':13,'metric':'equal-source-group-accuracy-with-one-row-per-group-v3',
      'score_scale':1000000,'minimum_gain_score':1,'max_intakes_per_source_round':4,
      'max_reserved_units_per_source_round':100000,'max_candidates_per_round':16,
      'review_policy':'pre-adoption-participant-objection-aborts-candidate-v3',
      'production_activation':False,'prospective_accepted':False,'independent_accepted':False,
      'public_reward_eligible':False}
    for key,value in expected.items():
        if type(p[key]) is not type(value) or p[key]!=value:raise ValueError('Original policy constant differs: '+key)
    tasks=p['tasks'];controls=p['controls'];sources=p['sources']
    if not 1<=len(tasks)<=32 or len(controls)!=4 or not 1<=len(sources)<=16:
        raise ValueError('Original policy counts differ')
    def hash32(text):
        if not isinstance(text,str) or len(text)!=64 or any(ch not in '0123456789abcdef' for ch in text):
            raise ValueError('Invalid original policy hash')
        return bytes.fromhex(text)
    ids=set();groups=set();contents=set()
    for task in tasks:
        if set(task)!={'id','source_group','source_path','source_content_sha256','label','features'}:
            raise ValueError('Unknown original Task field')
        identity=hash32(task['id']);group=hash32(task['source_group']);content=hash32(task['source_content_sha256'])
        if identity in ids or group in groups or content in contents:raise ValueError('Original task alias')
        ids.add(identity);groups.add(group);contents.add(content)
        path=task['source_path']
        if not path or len(path)>256 or not path.isascii() or hashlib.sha256(path.encode()).digest()!=group:
            raise ValueError('Original task source path differs')
        if type(task['label']) is not int or not 0<=task['label']<3 or len(task['features'])!=257:
            raise ValueError('Original task shape differs')
        if any(type(x) is not int or not -8<=x<=8 for x in task['features']) or task['features'][256]!=8:
            raise ValueError('Original task feature domain differs')
    table=bytearray()
    for control,role in zip(controls,('current','best_single','mean_merge','pooled'),strict=True):
        if set(control)!={'role','legacy_artifact','coefficients_le_i16_hex'} or control['role']!=role:
            raise ValueError('Original control role differs')
        hash32(control['legacy_artifact']);text=control['coefficients_le_i16_hex']
        if len(text)!=15420 or any(ch not in '0123456789abcdef' for ch in text):
            raise ValueError('Original control encoding differs')
        coefficients=bytes.fromhex(text)
        if -32768 in struct.unpack('<3855h',coefficients):raise ValueError('Original control range differs')
        table.extend(coefficients)
    offsets={'controls':0,'features':len(table)}
    for task in tasks:table.extend(bytes(x&255 for x in task['features']))
    offsets['labels']=len(table);table.extend(task['label'] for task in tasks)
    offsets['sources']=len(table);authors=set()
    for source in sources:
        if set(source)!={'author','source'}:raise ValueError('Unknown original source field')
        author=hash32(source['author'])
        if author in authors:raise ValueError('Original author alias')
        authors.add(author);table.extend(author);table.extend(hash32(source['source']))
    ph=domain_hash(b'native-model-evidence-policy-v3',canonical(p))
    th=domain_hash(b'native-model-evidence-tasks-v3',canonical(tasks))
    eh=domain_hash(b'native-model-evolution-policy-v5',canonical(e))
    qh=domain_hash(b'evaluation-policy',canonical(q))
    fh=domain_hash(b'family',canonical(f))
    plan=domain_hash(b'plan',b'native-integer-model-evolution-plan-v5',fh,qh,ph,th,eh)
    offsets['hashes']=len(table);table.extend(ph+th+eh+plan)
    compressed=pack(bytes(table))
    return {'raw':bytes(table),'compressed':compressed,'offsets':offsets,
      'tasks':len(tasks),'sources':len(sources),
      'hashes':{key:value.hex() for key,value in zip(('policy','tasks','evolution','plan'),(ph,th,eh,plan))},
      'source_inputs':{name:{'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()} for name,body in raw.items()}}


def literals(raw: bytes) -> str:
    """Private compiled constants, 1 KiB/function; no runtime host data path."""
    lines=[]
    for index in range((len(raw)+1023)//1024):
        chunk=raw[index*1024:(index+1)*1024]
        lines.append(f'def mek_literal_{index}(w: mutbuf) -> u64:')
        for offset in range(0,len(chunk),8):
            part=chunk[offset:offset+8]
            lines.append(f'    tr_put(w, {4096+index*1024+offset}, {int.from_bytes(part,"little")})')
        lines.append('    return 0\n')
    lines.append('def mek_constants(w: mutbuf) -> u64:')
    for index in range((len(raw)+1023)//1024):lines.append(f'    mek_literal_{index}(w)')
    lines.append('    return 0\n')
    return '\n'.join(lines)
