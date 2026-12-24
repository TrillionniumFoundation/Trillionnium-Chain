"""Independent experimental LE64 numeric reference. Not HIA Core or a native backend."""
from dataclasses import dataclass
import json
import re

SCHEMA="trnm.experimental.numeric-le64.program.v1"
MAX_U64=(1<<64)-1
PARAMETERS=("read_offset","write_offset","scalar","delta")
VALUE_PARAMS=frozenset(("scalar","delta"))
OFFSET_PARAMS=frozenset(("read_offset","write_offset"))
VIEWS={"source":"read","destination":"write"}
MAX_OPERATIONS=32
IDENT=re.compile(r"[a-z][a-z0-9_]{0,31}\Z")

class ProgramRejected(ValueError):
    pass

def need(condition, label):
    if not condition:
        raise ProgramRejected(label)

def is_u64(v):
    return type(v) is int and 0<=v<=MAX_U64

def exact_keys(value, keys):
    return type(value) is dict and set(value)==set(keys)

def unique_json(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,"DUPLICATE_FIELD")
        out[k]=v
    return out

def decode(text):
    need(type(text) is str and len(text)<=8192,"DOCUMENT_EXTENT")
    try:
        result=json.loads(text,object_pairs_hook=unique_json)
    except json.JSONDecodeError as e:
        raise ProgramRejected("DOCUMENT_JSON") from e
    return result

def checked_offset(value):
    return is_u64(value) or type(value) is str and value in OFFSET_PARAMS

def checked_id(value, defined):
    return type(value) is str and value in defined

def verify(document):
    """All admitted programs have a fixed, finite immutable-view boundary."""
    need(exact_keys(document,("schema","views","parameters","effects","operations","return")),"DOCUMENT_FIELDS")
    need(document["schema"]==SCHEMA,"SCHEMA")
    need(document["views"]==VIEWS and type(document["views"]) is dict,"VIEWS")
    need(document["parameters"]==list(PARAMETERS) and type(document["parameters"]) is list,"PARAMETERS")
    effects=document["effects"]
    need(type(effects) is list and all(type(x) is str for x in effects),"EFFECTS")
    need(effects==sorted(set(effects)) and set(effects)<=set(("read","write")),"EFFECTS")
    ops=document["operations"]
    need(type(ops) is list and 1<=len(ops)<=MAX_OPERATIONS,"OPERATION_EXTENT")
    defined=set(VALUE_PARAMS)
    actual_effects=set()
    normalized=[]
    for row in ops:
        need(type(row) is dict and type(row.get("op")) is str,"OPERATION")
        op=row["op"]
        if op=="load_le64":
            need(exact_keys(row,("op","view","offset","out")),"LOAD_FIELDS")
            need(row["view"]=="source","LOAD_VIEW")
            need(checked_offset(row["offset"]),"OFFSET")
            actual_effects.add("read")
        elif op=="store_le64":
            need(exact_keys(row,("op","view","offset","value")),"STORE_FIELDS")
            need(row["view"]=="destination","STORE_VIEW")
            need(checked_offset(row["offset"]),"OFFSET")
            need(checked_id(row["value"],defined),"SSA_VALUE")
            actual_effects.add("write")
        elif op=="add_wrap_u64":
            need(exact_keys(row,("op","left","right","out")),"ADD_FIELDS")
            need(checked_id(row["left"],defined) and checked_id(row["right"],defined),"SSA_VALUE")
        else:
            raise ProgramRejected("OPCODE")
        if op!="store_le64":
            name=row["out"]
            need(type(name) is str and IDENT.fullmatch(name) is not None and name not in defined and name not in OFFSET_PARAMS,"SSA_OUTPUT")
            defined.add(name)
        normalized.append(tuple(sorted(row.items())))
    need(actual_effects==set(effects),"EFFECTS")
    need(checked_id(document["return"],defined),"RETURN")
    return tuple(normalized),document["return"]

@dataclass(frozen=True)
class View:
    identity:str
    mode:str
    data:bytes

@dataclass(frozen=True)
class Outcome:
    status:str
    value:int|None
    source:bytes
    destination:bytes

def valid_view(v, mode):
    return type(v) is View and type(v.identity) is str and bool(v.identity) and type(v.data) is bytes and v.mode==mode

def within(offset,length):
    # No offset+8 arithmetic prior to validation.
    return offset<=length and length-offset>=8

def execute(document,source,destination,parameters):
    """Reverify original document. Complete geometry preflight before evaluation."""
    instructions,returned=verify(document)
    need(valid_view(source,"read") and valid_view(destination,"write"),"CALL_VIEWS")
    def refusal(status):
        return Outcome(status,None,source.data,destination.data)
    if source.identity==destination.identity:
        return refusal("ALIAS")
    if not exact_keys(parameters,PARAMETERS) or not all(is_u64(parameters[k]) for k in PARAMETERS):
        return refusal("CALL_PARAMETERS")
    def offset(row):
        item=row["offset"]
        return parameters[item] if type(item) is str else item
    # Offsets limited to literals and supplied geometry. Refuse in source
    # instruction order; the complete call's destination is unchanged.
    for instruction in instructions:
        row=dict(instruction)
        if row["op"]=="load_le64" and not within(offset(row),len(source.data)):
            return refusal("READ_BOUNDS")
        if row["op"]=="store_le64" and not within(offset(row),len(destination.data)):
            return refusal("WRITE_BOUNDS")
    # Distinct immutable input blobs; local unpublished copy of destination.
    output=bytearray(destination.data)
    vals={k:parameters[k] for k in VALUE_PARAMS}
    for instruction in instructions:
        row=dict(instruction)
        if row["op"]=="load_le64":
            pos=offset(row)
            # Deliberately independent arithmetic byte definition.
            vals[row["out"]]=sum(source.data[pos+i]<<(8*i) for i in range(8))
        elif row["op"]=="store_le64":
            pos=offset(row)
            value=vals[row["value"]]
            for i in range(8):
                output[pos+i]=(value>>(8*i))&255
        elif row["op"]=="add_wrap_u64":
            vals[row["out"]]=(vals[row["left"]]+vals[row["right"]])&MAX_U64
    return Outcome("OK",vals[returned],source.data,bytes(output))
