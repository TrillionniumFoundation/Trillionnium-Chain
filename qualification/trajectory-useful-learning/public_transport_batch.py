"""Versioned in-memory aggregation over already approved public source statistics."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import struct
import zlib

import numpy as np

import public_transport_native as native
import public_transport_receiver as rx
from public_transport_source import canonical, require

PLAN = "79db414e2e97b9610987320091949be68b5155d2fc8c4ca1c941105617055ce5"
MODES = dict(file=(1,False), four_concat=(4,False), four_sum=(4,True),
             owner_concat=(64,False), owner_sum=(64,True))
STEPS = ("start","file_out","third_out","seventh_out","rebuild")
DECL = struct.Struct("<4s32s32sBH")
GROUP = struct.Struct("<BBQH32s")
GRANT = struct.Struct("<BBQ")
COMMAND = struct.Struct("<4s32s32sBBQ")
ACK = struct.Struct("<4s32sBBQ")
START = struct.Struct("<4s32sBBH")
FRAME = struct.Struct("<4s32sBBHI")
MODEL = struct.Struct("<4s32sBB32s")
PREFIX = sha256(canonical(["trnm.per-source.cell-transport.v1",PLAN,rx.LOCK,
                          native.identity("visibility")])).digest()


def profile(task,mode):
    require(type(task) is str and task and mode in MODES,"profile")
    return sha256(PREFIX+canonical([task,mode])).digest()


def active(i,step):
    return not ((step>=1 and i==0) or (step>=2 and i%8==3) or (step>=3 and i%8==7))


def expected(count,step,mode):
    require(type(count) is int and 16<=count<=512 and type(step) is int and 0<=step<5,"limits")
    require(mode in MODES,"unknown mode")
    size = MODES[mode][0]
    masks = defaultdict(int)
    for i in range(count):
        if active(i,step):
            masks[(i%8,(i//8)//size)] |= 1<<(i//8)
    return dict(masks)


def recipients(count,step):
    # The endpoint that is being withdrawn must also close and acknowledge.
    before = step if step in (0,4) else step-1
    return sorted({i%8 for i in range(count) if active(i,before)})


def allowed_mask(count,owner,step):
    return sum(1<<(i//8) for i in range(owner,count,8) if active(i,step))


def startup(scope,owner,mode,count):
    return START.pack(b"BAS1",scope,owner,list(MODES).index(mode),count)


def sum_bytes(matrix):
    native.validate(matrix,4096)
    return np.concatenate([matrix[:65][np.triu_indices(65)],matrix[65:].ravel()]).astype("<u2").tobytes()


def read_group(raw,count,summed):
    if summed:
        require(len(raw)==native.SIZE*2,"sum bytes")
        words = np.frombuffer(raw,dtype="<u2")
        matrix = np.empty((68,65),dtype=np.int64)
        a,b = np.triu_indices(65)
        matrix[a,b] = matrix[b,a] = words[:-195]
        matrix[65:] = words[-195:].reshape(3,65)
    else:
        require(len(raw)==count*native.SIZE,"concat bytes")
        matrix = sum(native.restore(raw[j:j+native.SIZE]) for j in range(0,len(raw),native.SIZE))
    native.validate(matrix,count*64)
    require(int(matrix[64,64])>=count,"too few observations")
    return matrix


@dataclass(frozen=True)
class Entry:
    mask: int
    observations: int
    commitment: bytes


@dataclass(frozen=True)
class Authority:
    """Trusted local fixture. Its fields are not accepted from the sending endpoint."""
    scope: bytes
    step: int
    previous: bytes
    entries: tuple

    def wire(self):
        owners = [0]*8
        data = bytearray(DECL.pack(b"BAC1",self.scope,self.previous,self.step,len(self.entries)))
        for (owner,slot),item in self.entries:
            data.extend(GROUP.pack(owner,slot,item.mask,item.observations,item.commitment))
            owners[owner] |= item.mask
        for owner,mask in enumerate(owners):
            data.extend(GRANT.pack(owner,self.step,mask))
        return bytes(data)


    def commands(self,count):
        root = sha256(self.wire()).digest()
        return {i:COMMAND.pack(b"BAC2",self.scope,root,i,self.step,allowed_mask(count,i,self.step))
                for i in recipients(count,self.step)}


def registration(task,mode,step,previous,raw):
    require(type(previous) is bytes and len(previous)==32,"previous binding")
    selected = expected(len(raw),step,mode)
    ordered = []
    for (owner,slot),mask in sorted(selected.items()):
        # Deliberately separate the expected matrix from the compressed representation.
        indices = [8*j+owner for j in range(64) if (mask>>j)&1]
        mat = sum(native.restore(raw[i]) for i in indices)
        key = sha256(mat.astype("<u2").tobytes()).digest()
        ordered.append(((owner,slot),Entry(mask,int(mat[64,64]),key)))
    return Authority(profile(task,mode),step,previous,tuple(ordered))


def compress(records,summed):
    require(0<len(records)<=64, "group extent")
    if summed:
        raw = sum_bytes(sum(native.restore(row) for row in records))
    else:
        raw = b"".join(records)
    return zlib.compress(raw,9)


def read_payload(data,count,summed):
    require(type(count) is int and 1<=count<=64 and type(summed) is bool,"group size")
    length = native.SIZE*(2 if summed else count)
    require(0<len(data)<=length+2048,"encoded size")
    reader = zlib.decompressobj()
    try:
        raw = reader.decompress(data,max_length=length+1)
    except zlib.error as err:
        raise ValueError("corrupt compressed statistics") from err
    require(reader.eof and not reader.unused_data and len(raw)==length,"stream extent")
    return read_group(raw,count,summed)


class Owner:
    """Local capability simulation. A host authenticates individual senders outside this codec."""
    def __init__(self,task,mode,owner,count,records,start,*,approved):
        require(approved is True and type(owner) is int and 0<=owner<8,"source approval")
        self.owner = owner
        self.scope = profile(task,mode)
        self.mode = mode
        require(type(count) is int and 16<=count<=512 and mode in MODES,"source size")
        self.count = count
        require(start==startup(self.scope,owner,mode,count),"startup")
        self.records = dict(records)
        require(all(type(i) is int and 0<=i<64 and 8*i+owner<count for i in self.records),
                "local order")
        self.current = None
        self.dead = False

    def advance(self,command):
        require(not self.dead and type(command) is bytes and len(command)==COMMAND.size,
                "inactive or invalid command")
        tag,scope,root,owner,step,mask = COMMAND.unpack(command)
        require(tag==b"BAC2" and scope==self.scope and owner==self.owner and step<5 and
                owner in recipients(self.count,step) and mask==allowed_mask(self.count,owner,step),
                "scope or grant")
        if self.current is None:
            require(step in (0,4), "initial version")
        else:
            require(step==self.current[0]+1 and step<4, "source version")
        self.records = {i:v for i,v in self.records.items() if (mask>>i)&1}
        self.dead = not self.records
        self.current = (step,root)
        require(mask==sum(1<<i for i in self.records),"missing record")
        return ACK.pack(b"BAA1",root,self.owner,step,mask)

    def frame(self,key):
        owner,slot = key
        require(not self.dead and owner==self.owner and self.current is not None,"source binding")
        mask = expected(self.count,self.current[0],self.mode).get(key,0)
        require(mask, "unapproved group")
        values = [v for j,v in sorted(self.records.items()) if (1<<j)&mask]
        require(len(values)==mask.bit_count(),"incomplete source")
        body = compress(values,MODES[self.mode][1])
        meta = FRAME.pack(b"BAF1",self.current[1],owner,slot,len(values),len(body))
        return meta+body+sha256(meta+body).digest()


    def consume(self,payload):
        require(not self.dead and self.current is not None and type(payload) is bytes and
                len(payload)==MODEL.size+rx.HEAD.size,"unavailable model")
        magic,batch,owner,step,pin = MODEL.unpack_from(payload)
        weights = payload[MODEL.size:]
        require(magic==b"BAM1" and self.current==(step,batch) and owner==self.owner and
                sha256(weights).digest()==pin,"model binding")
        return weights


class Receiver:
    """A single serial local owner. stage() closes old use before any replacement can fail."""
    def __init__(self,task,mode,count):
        self.scope = profile(task,mode)
        self.mode,self.count = mode,count
        self.previous = bytes(32)
        self.saved = {}
        self.pending = None
        self.grants = {}
        self.step = -1
        self.live = {}

    def stage(self,authority):
        require(type(authority) is Authority and authority.scope==self.scope and
                authority.previous==self.previous and self.pending is None, "stale authority")
        step = authority.step
        require((self.step==-1 and step in (0,4)) or (0<=self.step<3 and step==self.step+1),
                "ledger order")
        want = expected(self.count,step,self.mode)
        actual = dict(authority.entries)
        require(list(actual)==sorted(want) and len(actual)==len(authority.entries),"group set")
        for k,v in actual.items():
            require(v.mask==want[k] and v.mask.bit_count()<=v.observations<=64*v.mask.bit_count()
                    and len(v.commitment)==32,"membership")
            if k in self.grants and self.grants[k].mask==v.mask:
                require(self.grants[k]==v,"unchanged group drift")
        require(sum(v.observations for v in actual.values())<32768,"too many observations")
        self.live = {}
        self.pending = authority
        self.saved = {key:mat for key,mat in self.saved.items() if actual.get(key)==self.grants[key]}
        self.grants = actual
        self.step = step
        return sorted(actual.keys()-self.saved.keys())

    def commit(self,control,acks,frames):
        require(self.pending is not None and control==self.pending.wire(),"control")
        batch = sha256(control).digest()
        required = {i:ACK.pack(b"BAA1",batch,i,self.step,allowed_mask(self.count,i,self.step))
                    for i in recipients(self.count,self.step)}
        require(acks==required,"unconfirmed grant")
        keys = sorted(self.grants.keys()-self.saved.keys())
        require(len(keys)==len(frames),"missing frame")
        updated = dict(self.saved)
        for key,frame in zip(keys,frames,strict=True):
            item = self.grants[key]
            require(len(frame)>=FRAME.size+32, "short frame")
            magic,scope,owner,slot,count,length = FRAME.unpack_from(frame)
            require(magic==b"BAF1" and scope==batch and (owner,slot)==key
                    and count==item.mask.bit_count() and length==len(frame)-FRAME.size-32,"frame")
            require(sha256(frame[:-32]).digest()==frame[-32:],"checksum")
            matrix = read_payload(frame[FRAME.size:-32],count,MODES[self.mode][1])
            require(int(matrix[64,64])==item.observations and
                    sha256(matrix.astype("<u2").tobytes()).digest()==item.commitment,"wrong matrix")
            updated[key] = matrix
        merged = sum(updated.values())
        head = native.solve(merged)
        response = rx.response(batch,len(updated),merged,head)
        weights = response[-rx.HEAD.size:]
        pin = sha256(weights).digest()
        replies = {i:MODEL.pack(b"BAM1",batch,i,self.step,pin)+weights for i in sorted({key[0] for key in updated})}
        self.live = replies
        self.saved = updated
        self.previous = sha256(response).digest()
        self.pending = None
        return response,dict(replies)

    def read(self,owner,payload):
        require(self.pending is None and owner in self.live and self.live[owner]==payload,"expired use")
        return payload[-rx.HEAD.size:]
