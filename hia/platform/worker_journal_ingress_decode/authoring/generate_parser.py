"""Author the complete original MessageIngressRecord / LlmProvenanceRecord visitor in HIA."""
from pathlib import Path
import argparse
from hia.platform.worker_journal_next_task.authoring.generate_state_parser import Fn
from hia.platform.worker_journal_ack_decode.authoring.generate_parser import FIELDS as ACK_FIELDS
ROOT=Path(__file__).resolve().parents[4]
TARGET=ROOT/"hia/src/worker_agent/journal_ingress_record_decode.hepta"
U64=(1<<64)-1
HEADER=256
PRIVATE=2048
SLOTS=1024
NAMES=("request_id","task_id","channel","user_id","session_id","text","idempotency_key",
       "status","created_at_unix_ms","assigned_worker","assigned_at_unix_ms","model_output",
       "provider_request_id","provenance_schema_version","llm_provenance","result_hash",
       "verifier_status","resolution_code","commit_tx_hash","reveal_tx_hash","adapter_error",
       "reputation_delta")
PROVENANCE=("provider","model","adapter","agent_protocol","compliance_profile")
FIELDS={**ACK_FIELDS,**{name:768+8*i for i,name in enumerate((
    "ig_main_seen","ig_main_field","ig_main_index","ig_prov_seen","ig_prov_field",
    "ig_prov_index","ig_slot","ig_optional","ig_arena","ig_error_field","ig_error_length",
    "ig_error_record","ig_wire_cursor",
))}}
SOURCE=[]

class I(Fn):
    def get(self,field):
        return self.call("sp_get",self.v("ctx"),self.c(FIELDS[field]))
    def put(self,field,value):
        return self.call("sp_put",self.v("ctx"),self.c(FIELDS[field]),self.arg(value))
    def sget(self,field):
        return self.call("sp_get",self.v("scratch"),self.c(FIELDS[field]))
    def sput(self,field,value):
        return self.call("sp_put",self.v("scratch"),self.c(FIELDS[field]),self.arg(value))
    def slot(self,index,member=0,source="ctx"):
        at=self.add(self.mul(self.arg(index),24),SLOTS+member*8)
        return self.call("sp_get",self.v(source),at)
    def setslot(self,index,member,value):
        at=self.add(self.mul(self.arg(index),24),SLOTS+member*8)
        return self.call("sp_put",self.v("ctx"),at,self.arg(value))
    def finish(self):
        self.lines.append("end\n");SOURCE.append("\n".join(self.lines))

def entry_and_result():
    f=I("f0","u32")
    n=f.length()
    enough=f.both(f.cmp("le",n,U64-PRIVATE),f.cmp("ge",f.length("ctx"),f.add(n,PRIVATE)))
    enough=f.both(enough,f.cmp("ge",f.length("scratch"),f.add(n,PRIVATE)))
    f.branch(enough,"init","short")
    f.block("short");f.ret(100)
    f.block("init");f.jump("zero",f.c(0))
    f.block("zero","at")
    f.branch(f.eq(f.v("at"),PRIVATE),"parse","zero_byte",no_args=(f.v("at"),))
    f.block("zero_byte","at")
    f.store("ctx",f.v("at"),f.c(0));f.jump("zero",f.add(f.v("at"),1))
    f.block("parse");f.put("ig_error_field",U64)
    code=f.callp("ig_main")
    f.branch(f.eq(code,0),"root_end","result",no_args=(code,))
    f.block("root_end")
    f.branch(f.eq(f.callp("sp_ws"),U64),"result","trailing",yes_args=(f.c(0),))
    f.block("trailing");f.jump("result",f.error(18,True))
    f.block("result","code");f.callp("ig_result");f.ret(f.v("code"));f.finish()

    f=I("ig_result")
    f.branch(f.eq(f.get("code"),0),"success","failure")
    f.block("success")
    length=f.callp("ig_wire")
    for at in range(0,HEADER,8):f.output(at,0)
    f.output(0,int.from_bytes(b"WJINGD01","little"));f.output(8,f.add(HEADER,length))
    f.output(80,U64);f.output(96,HEADER);f.output(104,length);f.output(112,1)
    f.ret()
    f.block("failure")
    for at in range(0,HEADER,8):f.output(at,0)
    f.output(0,int.from_bytes(b"WJINGD01","little"));f.output(8,HEADER)
    f.output(80,f.get("ig_error_field"));f.output(88,f.get("ig_error_length"))
    f.output(120,f.get("ig_error_record"))
    f.jump("position",f.c(0),f.c(1),f.c(0))
    f.block("position","at","line","column")
    f.branch(f.cmp("ge",f.v("at"),f.get("position")),"position_done","position_byte",
             yes_args=(f.v("line"),f.v("column")),no_args=(f.v("at"),f.v("line"),f.v("column")))
    f.block("position_byte","at","line","column")
    lf=f.eq(f.load("raw",f.v("at")),10)
    f.jump("position",f.add(f.v("at"),1),f.select(lf,f.add(f.v("line"),1),f.v("line")),
           f.select(lf,0,f.add(f.v("column"),1)))
    f.block("position_done","line","column")
    f.output(16,f.v("line"));f.output(24, f.diagnostic_column(f.v("column")))
    code=f.get("code");category=f.select(f.cmp("le",code,4),3,1)
    category=f.select(f.cmp("ge",code,40),2,category)
    f.output(32,category);f.output(40,code)
    f.branch(f.cmp("ge",code,43),"unexpected","done")
    f.block("unexpected")
    for at,key in ((48,"kind"),(56,"bits"),(64,"begin"),(72,"end")):f.output(at,f.get(key))
    f.jump("done")
    f.block("done");f.ret();f.finish()

def field_visitors():
    f=I("ig_null")
    f.eat();f.put("literal",int.from_bytes(b"ull","little"));f.put("count",3)
    f.ret(f.callp("sp_ident"));f.finish()

    f=I("ig_string")
    f.switch(f.callp("sp_ws"),[(U64,"eof"),(34,"string"),(110,"maybe_null")],"invalid")
    f.block("maybe_null")
    f.branch(f.eq(f.get("ig_optional"),1),"null","invalid")
    f.block("null");f.ret(f.callp("ig_null"))
    f.block("string");f.eat();f.put("string_mode",1)
    f.branch(f.eq(f.callp("sp_string"),0),"save","error_return")
    f.block("save")
    slot=f.get("ig_slot")
    f.setslot(slot,0,1);f.setslot(slot,1,f.get("ig_arena"));f.setslot(slot,2,f.get("string_len"))
    f.jump("copy",f.c(0),f.get("string_len"),f.get("ig_arena"))
    f.block("copy","at","length","start")
    f.branch(f.eq(f.v("at"),f.v("length")),"copied","copy_byte",
             yes_args=(f.v("length"),f.v("start")),
             no_args=(f.v("at"),f.v("length"),f.v("start")))
    f.block("copy_byte","at","length","start")
    f.store("ctx",f.add(f.add(f.v("at"),f.v("start")),PRIVATE),f.load("scratch",f.v("at")))
    f.jump("copy",f.add(f.v("at"),1),f.v("length"),f.v("start"))
    f.block("copied","length","start");f.put("ig_arena",f.add(f.v("start"),f.v("length")));f.ret()
    f.block("invalid");f.put("expected",46);f.ret(f.callp("sp_invalid"))
    f.block("eof");f.ret(f.error(4,True))
    f.block("error_return");f.ret(f.get("code"));f.finish()

    f=I("ig_u128")
    f.branch(f.eq(f.callp("ak_u128"),0),"save","error_return")
    f.block("save")
    slot=f.get("ig_slot");f.setslot(slot,0,1);f.setslot(slot,1,f.get("ack_ts_lo"))
    f.setslot(slot,2,f.get("ack_ts_hi"));f.ret()
    f.block("error_return");f.ret(f.get("code"));f.finish()

    f=I("ig_u64")
    f.branch(f.eq(f.callp("sp_typed_u64"),0),"save","error_return")
    f.block("save");slot=f.get("ig_slot");f.setslot(slot,0,1);f.setslot(slot,1,f.get("value"));f.ret()
    f.block("error_return");f.ret(f.get("code"));f.finish()

    f=I("ig_i32")
    f.switch(f.callp("sp_ws"),[(U64,"eof"),(45,"number")],"maybe_number")
    f.block("maybe_number")
    f.branch(f.cmp("le",f.sub(f.callp("sp_peek"),48),9),"number","invalid")
    f.block("number")
    f.branch(f.eq(f.callp("sp_number"),0),"kind","error_return")
    f.block("kind")
    f.switch(f.get("kind"),[(3,"unsigned"),(4,"signed")],"bad_type")
    f.block("unsigned")
    f.branch(f.cmp("le",f.get("bits"),2147483647),"save","bad_value")
    f.block("signed")
    f.branch(f.cmp("ge",f.get("bits"),18446744071562067968),"save","bad_value")
    f.block("save")
    slot=f.get("ig_slot");f.setslot(slot,0,1);f.setslot(slot,1,f.get("bits"));f.ret()
    f.block("bad_type");f.ret(f.error(48))
    f.block("bad_value");f.ret(f.error(49))
    f.block("invalid");f.put("expected",48);f.ret(f.callp("sp_invalid"))
    f.block("eof");f.ret(f.error(4,True))
    f.block("error_return");f.ret(f.get("code"));f.finish()

    f=I("ig_main_field")
    index=f.get("ig_main_field");f.put("ig_slot",index)
    f.switch(index,[(1,"task"),(8,"created"),(10,"assigned_at"),(14,"provenance"),(21,"reputation")],"string")
    f.block("task");f.ret(f.callp("ig_u64"))
    f.block("created");f.ret(f.callp("ig_u128"))
    f.block("string")
    f.put("ig_optional",f.select(f.cmp("ge",f.get("ig_main_field"),9),1,0))
    f.ret(f.callp("ig_string"))
    for label,helper in (("assigned_at","ig_u128"),("reputation","ig_i32")):
        f.block(label)
        f.branch(f.eq(f.callp("sp_ws"),110),"null",label+"_value")
        f.block(label+"_value");f.ret(f.callp(helper))
    f.block("provenance")
    f.branch(f.eq(f.callp("sp_ws"),110),"null","provenance_value")
    f.block("provenance_value")
    f.branch(f.eq(f.callp("ig_prov"),0),"provenance_saved","error_return")
    f.block("provenance_saved");f.setslot(14,0,1);f.ret()
    f.block("null");f.ret(f.callp("ig_null"))
    f.block("error_return");f.ret(f.get("code"));f.finish()

    f=I("ig_prov_field")
    f.put("ig_slot",f.add(f.get("ig_prov_field"),22));f.put("ig_optional",1)
    f.ret(f.callp("ig_string"));f.finish()

def keys(prefix,names):
    # The pinned Selfhost compiler admits at most 2048 SSA names per function.
    # Keep complete name comparisons in ordinary small HIA helper functions.
    chunks=[list(enumerate(names))[at:at+7] for at in range(0,len(names),7)]
    dispatcher=I(prefix+"_key")
    for at in range(len(chunks)):
        value=dispatcher.callp(prefix+"_key_"+str(at))
        dispatcher.branch(dispatcher.cmp("ne",value,U64),"found","next_"+str(at),
                          yes_args=(value,))
        dispatcher.block("next_"+str(at))
    dispatcher.ret(U64)
    dispatcher.block("found","value");dispatcher.ret(dispatcher.v("value"));dispatcher.finish()
    for at,chunk in enumerate(chunks):
        f=I(prefix+"_key_"+str(at))
        for i,name in chunk:
            f.branch(f.eq(f.get("string_len"),len(name)),"key_"+str(i),"next_"+str(i))
            f.block("key_"+str(i))
            match=f.eq(f.load("scratch",f.c(0)),ord(name[0]))
            for index,ch in enumerate(name.encode()[1:],1):
                match=f.both(match,f.eq(f.load("scratch",f.c(index)),ch))
            f.branch(match,"match_"+str(i),"next_"+str(i))
            f.block("match_"+str(i));f.ret(i)
            f.block("next_"+str(i))
        f.ret(U64);f.finish()

def record(prefix,names,required_map,required_seq,record_number,expected):
    f=I(prefix)
    def get(name):return f.get(prefix+"_"+name)
    def put(name,value):return f.put(prefix+"_"+name,value)
    f.switch(f.callp("sp_ws"),[(U64,"value_eof"),(123,"object"),(91,"sequence")],"invalid")
    f.block("invalid");f.put("expected",expected);f.ret(f.callp("sp_invalid"))
    f.block("object");f.eat()
    f.switch(f.callp("sp_ws"),[(125,"object_end"),(U64,"object_eof"),(34,"object_key")],"bad_key")
    f.block("object_key");f.eat();f.put("string_mode",1)
    f.branch(f.eq(f.callp("sp_string"),0),"key_identify","error_return")
    f.block("key_identify")
    field=f.callp(prefix+"_key");put("field",field)
    f.branch(f.eq(field,U64),"unknown","known")
    f.block("known")
    bit=f.op("int.shl.checked",1,get("field"))
    f.branch(f.cmp("ne",f.op("bit.and",get("seen"),bit),0),"duplicate","known_colon")
    f.block("known_colon")
    f.branch(f.eq(f.callp("sp_colon"),0),"known_value","error_return")
    f.block("known_value")
    f.branch(f.eq(f.callp(prefix+"_field"),0),"known_done","error_return")
    f.block("known_done")
    bit=f.op("int.shl.checked",1,get("field"));put("seen",f.op("bit.or",get("seen"),bit))
    f.jump("object_next")
    f.block("unknown")
    f.branch(f.eq(f.callp("sp_colon"),0),"unknown_value","error_return")
    f.block("unknown_value")
    f.branch(f.eq(f.callp("sp_ignore"),0),"object_next","error_return")
    f.block("object_next")
    f.switch(f.callp("sp_ws"),[(125,"object_end"),(U64,"object_eof"),(44,"object_comma")],"bad_comma")
    f.block("object_comma");f.eat()
    f.switch(f.callp("sp_ws"),[(34,"object_key"),(125,"trailing_comma"),(U64,"value_eof")],"bad_key")
    f.block("duplicate")
    f.put("ig_error_field",f.add(get("field"),32 if record_number else 0))
    f.branch(f.eq(f.callp("sp_ws"),125),"duplicate_close","duplicate_error")
    f.block("duplicate_close");f.eat();f.jump("duplicate_error")
    f.block("duplicate_error");f.ret(f.error(41))
    f.block("object_end");f.eat()
    for i in required_map:
        f.branch(f.eq(f.op("bit.and",get("seen"),1<<i),0),"missing_"+str(i),"present_"+str(i))
        f.block("missing_"+str(i));f.put("ig_error_field",i);f.ret(f.error(40))
        f.block("present_"+str(i))
    f.jump("good")
    f.block("sequence");f.eat();put("index",0);f.jump("sequence_next")
    f.block("sequence_next")
    f.switch(f.callp("sp_ws"),[(U64,"sequence_eof"),(93,"sequence_close")],"sequence_nonempty")
    f.block("sequence_nonempty")
    f.branch(f.eq(get("index"),0),"sequence_value","sequence_separator")
    f.block("sequence_separator")
    f.branch(f.eq(f.callp("sp_peek"),44),"separator_eat","sequence_bad_comma")
    f.block("separator_eat");f.eat()
    f.switch(f.callp("sp_ws"),[(93,"trailing_comma"),(U64,"value_eof")],"sequence_value")
    f.block("sequence_value");put("field",get("index"))
    f.branch(f.eq(f.callp(prefix+"_field"),0),"sequence_value_done","error_return")
    f.block("sequence_value_done")
    index=f.add(get("index"),1);put("index",index)
    f.branch(f.eq(index,len(names)),"sequence_full","sequence_next")
    f.block("sequence_close");f.eat()
    f.branch(f.cmp("lt",get("index"),required_seq),"sequence_missing","good")
    f.block("sequence_missing")
    f.put("ig_error_length",get("index"));f.put("ig_error_record",record_number);f.ret(f.error(42))
    f.block("sequence_full")
    f.switch(f.callp("sp_ws"),[(93,"sequence_done"),(44,"sequence_extra"),(U64,"sequence_eof")],"trailing")
    f.block("sequence_done");f.eat();f.jump("good")
    f.block("sequence_extra");f.eat()
    f.ret(f.error(f.select(f.eq(f.callp("sp_ws"),93),17,18),True))
    f.block("sequence_bad_comma");f.ret(f.error(6,True))
    f.block("sequence_eof");f.ret(f.error(1,True))
    for label,code in (("value_eof",4),("object_eof",2),("bad_key",15),("bad_comma",7),("trailing_comma",17),("trailing",18)):
        f.block(label);f.ret(f.error(code,True))
    f.block("good");f.ret()
    f.block("error_return");f.ret(f.get("code"));f.finish()

def wire():
    f=I("ig_wire_string")
    slot=f.sget("ig_slot");start=f.slot(slot,1,"scratch");length=f.slot(slot,2,"scratch")
    cursor=f.sget("ig_wire_cursor")
    f.call("sp_put",f.v("ctx"),cursor,length)
    f.jump("copy",f.c(0),start,length,f.add(cursor,8))
    f.block("copy","at","start","length","cursor")
    f.branch(f.eq(f.v("at"),f.v("length")),"done","copy_byte",
             yes_args=(f.v("cursor"),f.v("length")),
             no_args=(f.v("at"),f.v("start"),f.v("length"),f.v("cursor")))
    f.block("copy_byte","at","start","length","cursor")
    value=f.load("scratch",f.add(f.add(f.v("start"),f.v("at")),PRIVATE))
    f.store("ctx",f.add(f.v("cursor"),f.v("at")),value)
    f.jump("copy",f.add(f.v("at"),1),f.v("start"),f.v("length"),f.v("cursor"))
    f.block("done","cursor","length")
    f.sput("ig_wire_cursor",f.add(f.v("cursor"),f.v("length")));f.ret();f.finish()

    f=I("ig_wire")
    # Preserve metadata and the complete decoded arena in the disjoint scratch
    # span. Object fields may arrive in any order; declaration-order encoding
    # must not overwrite a later field's earlier arena allocation.
    f.jump("metadata",f.c(0),f.add(PRIVATE,f.get("ig_arena")))
    f.block("metadata","at","length")
    f.branch(f.eq(f.v("at"),f.v("length")),"start","metadata_byte",
             no_args=(f.v("at"),f.v("length")))
    f.block("metadata_byte","at","length")
    f.store("scratch",f.v("at"),f.load("ctx",f.v("at")))
    f.jump("metadata",f.add(f.v("at"),1),f.v("length"))
    f.block("start")
    f.output(HEADER,int.from_bytes(b"WJINGE01","little"));f.output(HEADER+8,1)
    f.sput("ig_wire_cursor",HEADER+16)
    def number(i,width):
        cursor=f.sget("ig_wire_cursor");lo=f.slot(i,1,"scratch")
        if width>=8:f.call("sp_put",f.v("ctx"),cursor,lo)
        else:
            for j in range(width):f.store("ctx",f.add(cursor,j),f.op("int.shr.checked",lo,j*8))
        if width==16:f.call("sp_put",f.v("ctx"),f.add(cursor,8),f.slot(i,2,"scratch"))
        f.sput("ig_wire_cursor",f.add(cursor,width))
    def string(i):
        f.sput("ig_slot",i);f.callp("ig_wire_string")
    def option(i,kind,label):
        cursor=f.sget("ig_wire_cursor");present=f.slot(i,0,"scratch")
        f.store("ctx",cursor,present);f.sput("ig_wire_cursor",f.add(cursor,1))
        f.branch(f.eq(present,1),label+"_present",label+"_done")
        f.block(label+"_present")
        if kind=="string":string(i)
        elif kind=="provenance":
            for j in range(5):option(22+j,"string",label+"_nested_"+str(j))
        else:number(i,kind)
        f.jump(label+"_done");f.block(label+"_done")
    for i in range(22):
        if i==1:number(i,8)
        elif i==8:number(i,16)
        elif i<9:string(i)
        elif i==10:option(i,16,"optional_"+str(i))
        elif i==14:option(i,"provenance","optional_"+str(i))
        elif i==21:option(i,4,"optional_"+str(i))
        else:option(i,"string","optional_"+str(i))
    f.ret(f.sub(f.sget("ig_wire_cursor"),HEADER));f.finish()

def generate():
    SOURCE.clear();entry_and_result();field_visitors()
    keys("ig_main",NAMES);keys("ig_prov",PROVENANCE)
    record("ig_main",NAMES,range(9),9,0,43)
    record("ig_prov",PROVENANCE,(),3,1,47)
    wire()
    return "hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ingress_record_decode_v1\n"+"\n".join(SOURCE)

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true");args=parser.parse_args()
    raw=generate()
    if args.check:
        if not TARGET.is_file() or TARGET.read_text()!=raw:raise SystemExit("Ingress decoder authored HIA differs")
        print("Ingress decoder HIA authoring exact")
    else:
        TARGET.parent.mkdir(parents=True,exist_ok=True);TARGET.write_text(raw)
        print("Wrote",TARGET.relative_to(ROOT),len(raw.encode()),"bytes")
if __name__=="__main__":main()
