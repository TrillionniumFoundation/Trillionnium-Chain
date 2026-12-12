"""Exact fixed private Value templates; every variable field is filled by HIA."""
from __future__ import annotations
import struct
from hia.platform.model_evidence_admission_owner.authoring.static_policy import policy, pack
from hia.platform.model_evidence_admission_owner.authoring.layouts import layout as evidence_layout
import hashlib
import json


def value(fields):
    raw=bytearray(b'JVT1');rows=[];dynamic=[]
    def node(item,parent=0,key_at=0,key_size=0):
        at=len(raw);rows.append((at,parent,key_at,key_size,0));ordinal=len(rows)
        if isinstance(item,dict):
            raw.extend(b'\x08'+bytes(4)+struct.pack('<I',len(item)))
            for key,child in sorted(item.items()):
                text=key.encode('ascii')
                if any(x<32 or x in (34,92) for x in text):raise ValueError('Unsafe fixed JSON key')
                raw.extend(struct.pack('<I',len(text)));position=len(raw);raw.extend(text)
                node(child,ordinal,position,len(text))
        elif isinstance(item,list):
            raw.extend(b'\x07'+bytes(4)+struct.pack('<I',len(item)))
            for child in item:node(child,ordinal)
        elif isinstance(item,tuple):
            kind,source=item
            if kind in (1,5,6):
                raw.extend(b'\x06'+struct.pack('<I',64));dynamic.append((32+len(raw),kind,source));raw.extend(b'0'*64)
            elif kind in (2,3,4):
                raw.extend(b'\x03'+struct.pack('<I',8));dynamic.append((32+len(raw),kind,source));raw.extend(bytes(8))
            else:raise ValueError('Unsupported dynamic Value field')
        elif item is None:
            raw.extend(bytes(5))
        elif type(item) is bool:
            raw.extend(bytes([2 if item else 1])+bytes(4))
        elif isinstance(item,str):
            text=item.encode('ascii')
            if any(x<32 or x in (34,92) for x in text):raise ValueError('Unsafe fixed JSON string')
            raw.extend(b'\x06'+struct.pack('<I',len(text))+text)
        elif type(item) is int and 0<=item<1<<64:
            raw.extend(b'\x03'+struct.pack('<I',8)+struct.pack('<Q',item))
        else:raise TypeError(item)
        struct.pack_into('<I',raw,at+1,len(raw)-at-5)
    node(fields)
    table=(32+len(raw)+7)&~7
    record=bytearray(struct.pack('<4Q',1,len(raw),len(rows),table));record.extend(raw);record.extend(bytes(table-len(record)))
    for row in rows:record.extend(struct.pack('<5Q',*row))
    return bytes(record),dynamic



def canonical_schedule(body, dynamic):
    """Compile only the fixed unsigned record layout to literal/field spans.

    The native writer reads every changing field from its freshly constructed
    private Value; no record, digest, score or caller authority is precomputed.
    """
    events=[];variable={dest:(kind,source) for dest,kind,source in dynamic}
    used=set()
    def literal(raw):
        if events and events[-1][0]==0:
            events[-1]=(0,events[-1][1]+raw)
        else:events.append((0,raw))
    def number(at):return struct.unpack_from('<I',body,at)[0]
    def node(at):
        tag=body[at];size=number(at+1);end=at+5+size
        if end>len(body):raise ValueError('Fixed JSON node exceeds Value')
        payload=at+5
        if tag==8:
            count=number(payload);cursor=at+9;literal(b'{')
            for index in range(count):
                if index:literal(b',')
                length=number(cursor);cursor+=4;key=body[cursor:cursor+length];cursor+=length
                if len(key)!=length or any(c<32 or c>127 or c in (34,92) for c in key):
                    raise ValueError('Unsafe fixed JSON member')
                literal(b'"'+key+b'":');cursor=node(cursor)
            literal(b'}')
            if cursor!=end:raise ValueError('Fixed object extent mismatch')
        elif tag==7:
            count=number(payload);cursor=at+9;literal(b'[')
            for index in range(count):
                if index:literal(b',')
                cursor=node(cursor)
            literal(b']')
            if cursor!=end:raise ValueError('Fixed array extent mismatch')
        elif tag==6:
            literal(b'"')
            if payload in variable:
                if size!=64 or variable[payload][0] not in (1,5,6):
                    raise ValueError('Unsupported dynamic string layout')
                events.append((1,payload,size));used.add(payload)
            else:
                text=body[payload:end]
                if any(c<32 or c>127 or c in (34,92) for c in text):
                    raise ValueError('Unsafe fixed JSON string')
                literal(text)
            literal(b'"')
        elif tag==3:
            if size!=8:raise ValueError('Fixed number extent mismatch')
            if payload in variable:
                if variable[payload][0] not in (2,3,4):raise ValueError('Unsupported dynamic integer')
                events.append((2,payload,8));used.add(payload)
            else:literal(str(struct.unpack_from('<Q',body,payload)[0]).encode('ascii'))
        elif tag == 0:
            if size:raise ValueError('Null payload is not empty')
            literal(b'null')
        elif tag in (1,2):
            if size:raise ValueError('Boolean payload is not empty')
            literal(b'true' if tag==2 else b'false')
        else:raise ValueError('Unsupported fixed record tag')
        return end
    if body[32:36]!=b'JVT1' or node(36)!=32+struct.unpack_from('<Q',body,8)[0]:
        raise ValueError('Fixed JSON record framing mismatch')
    if used!=set(variable):raise ValueError('Dynamic JSON field coverage mismatch')
    return events


DEVELOPMENT_ROSTER = (
    "79d3023128759656479a24a9743351ec40ee968259f1ca85f3baf7d2d6b012e9",
    "79ff17be1447f408a50b56fa5816a80d8db8377ae7188f89efc0225303f1ef21",
    "9149a2c9e8a11696f5aefd686c851c27d3311e685640a66f2c1ff1cc13f1a7dc",
    "bcf78c3e466a88caea8cf400afcf0dbe72054b679a4c78d49f293c08912afbf8",
)

def field_payload(body, keys):
    at=36
    for key in keys:
        if body[at]!=8:raise ValueError("Original contribution object shape differs")
        count=int.from_bytes(body[at+5:at+9],"little");cursor=at+9;found=None
        for _ in range(count):
            size=int.from_bytes(body[cursor:cursor+4],"little");cursor+=4
            text=body[cursor:cursor+size].decode("ascii");cursor+=size
            if text==key:found=cursor
            cursor+=5+int.from_bytes(body[cursor+1:cursor+5],"little")
        if found is None:raise ValueError("Original contribution metadata is missing")
        at=found
    return at+5

def layout(repository):
    p=policy(repository);prior=evidence_layout(repository)
    params_raw=(repository/"config/pon/devnet-v1.json").read_bytes()
    params=json.loads(params_raw)
    if params["candidate_round_blocks"]!=128 or params["max_evidence_score"]!=1000000:
        raise ValueError("Selected original evaluation parameters differ")
    source=json.loads((repository/"config/pon/model-evidence-v3.json").read_bytes())
    if tuple(sorted(row["author"] for row in source["sources"]))!=DEVELOPMENT_ROSTER:
        raise ValueError("Selected evidence authors differ from exact development roster")
    raw=bytearray(96)
    roster_at=len(raw);raw.extend(b"".join(bytes.fromhex(key) for key in DEVELOPMENT_ROSTER))
    hashes_at=len(raw);raw.extend(bytes.fromhex(p["hashes"]["plan"]+p["hashes"]["tasks"]))
    domains={}
    for key,tag in (("generation",b"native-public-evaluation-generation-v2"),
                    ("round",b"native-public-evaluation-round-v2")):
        prefix=b"TRNM-PON1\0"+struct.pack("<H",len(tag))+tag
        domains[key]={"offset":len(raw),"bytes":len(prefix)};raw.extend(prefix)
    row=prior["templates"]["contribution"]
    old=prior["raw"][row["offset"]:row["offset"]+row["bytes"]]
    metadata_input={}
    for key in ("digest","root_work","source","score"):
        payload=field_payload(old,("model_evidence_v5",key))
        expected_tag=3 if key=="score" else 6
        if old[payload-5]!=expected_tag:raise ValueError("Original metadata field kind differs")
        metadata_input[key]=512+payload-32
    rows=[]
    for disqualified in range(2):
        plan={
          "adoption_start":(4,121024),"artifact":(1,330),"author":(1,160),
          "candidate":(1,394),"candidate_end":(4,121000),"commit_end":(4,121008),
          "components_root":(1,426),"dataset":(6,hashes_at+32),
          "disqualified_at_freeze":[(5,120736)] if disqualified else [],
          "family":(1,128),"generation":(4,121032),"generation_context":(5,120800),
          "identity_scope":"controlled-development-keys; common administration possible",
          "independent_governance_accepted":False,"max_score":1000000,
          "model_and_task_contract":(6,hashes_at),"network":(1,64),
          "objective_model_quality":False,"parameters":(1,96),"parent":(1,266),
          "profile":"native-public-evaluation-quorum-dev-v2","quorum":2,
          "reveal_end":(4,121016),"review_policy":"native-replay-quorum-and-record-only-appeals-v2",
          "roster":[(5,120640+32*i) for i in range(3)],
          "schema":"pon-native-frozen-evaluation-v2","start":(4,120992)}
        evaluation={"storage_revision":3,"plan":plan,"round":(5,120832),
                    "record_counts":{"commits":0,"reveals":0,"conflicts":0,"appeals":0},"closed":None}
        metadata={"digest":(5,120864),"root_work":(5,120896),"source":(5,120928),"score":(4,120960)}
        contribution={
          "owner":(1,160),"artifact":(1,330),"artifact_bytes":7758,"components_root":(1,426),
          "family":(1,128),"parent":(1,266),"votes":{},"score":0,"status":"submitted",
          "submitted_height":(2,32),"submission_round":(2,458),
          "evolution_profile":"linear-model-evolution-dev-v5","factor_parent_artifact":(1,298),
          "function_update_id":(1,362),"active_experts":(3,230),
          "model_evidence_v5":metadata,"public_evaluation":evaluation}
        for name,fields in (("plan",plan),("contribution",contribution)):
            body,dynamic=value(fields)
            if len(body)>8192:raise ValueError("Complete private Value exceeds 8192-byte result")
            position=len(raw);raw.extend(body);instructions=len(raw)
            for dest,kind,source in dynamic:raw.extend(struct.pack("<III",dest,kind,source))
            schedule=[];maximum=0
            if name=="plan":
                for event in canonical_schedule(body,dynamic):
                    if event[0]==0:
                        at=len(raw);raw.extend(event[1]);schedule.append((0,at,len(event[1])));maximum+=len(event[1])
                    else:schedule.append(event);maximum+=20 if event[0]==2 else event[2]
            schedule_at=len(raw)
            for event in schedule:raw.extend(struct.pack("<III",*event))
            if maximum>8192:raise ValueError("Canonical frozen plan exceeds private JSON span")
            row={"name":name,"disqualified":disqualified,"offset":position,"bytes":len(body),
                 "instructions":instructions,"dynamic_count":len(dynamic),
                 "schedule":schedule_at,"schedule_count":len(schedule),"maximum_json":maximum,
                 "wire_bytes":int.from_bytes(body[8:16],"little")}
            struct.pack_into("<6I",raw,len(rows)*24,position,len(body),instructions,
                             len(dynamic),schedule_at,len(schedule));rows.append(row)
    encoded=pack(bytes(raw))
    if len(encoded)>20000 or 24576+len(raw)>81920:
        raise ValueError("Immutable freeze table overlaps model scratch")
    return {"raw":bytes(raw),"compressed":encoded,"rows":rows,"roster_at":roster_at,
            "hashes_at":hashes_at,"domains":domains,"metadata_input":metadata_input,
            "input_wire_bytes":prior["templates"]["contribution"]["wire_bytes"],
            "development_roster":list(DEVELOPMENT_ROSTER),
            "development_config_only":True,"native_pq_enabled":False,
            "task_windows_enabled":False,"caller_roster_or_policy":False,
            "source_inputs":{**p["source_inputs"],"config/pon/devnet-v1.json":{
                "bytes":len(params_raw),"sha256":hashlib.sha256(params_raw).hexdigest()}}}
