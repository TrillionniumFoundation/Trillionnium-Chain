"""Independently read complete existing derivation observations; never run native code."""
from __future__ import annotations
import argparse,hashlib,json,struct,time
from pathlib import Path

COUNT=1_000_000
def need(value,message):
    if not value:raise ValueError(message)
def fid(path):
    path=Path(path);need(path.is_file() and not path.is_symlink(),("Not a regular observation",str(path)))
    h=hashlib.sha256();n=0
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b);n+=len(b)
    return {"bytes":n,"sha256":h.hexdigest()}
def take(f,n):
    b=f.read(n);need(len(b)==n,("Truncated observed bytes",str(f.name),n,len(b)));return b
def words(*values):return struct.pack("<"+"Q"*len(values),*values)
def domain(name,*parts):
    h=hashlib.sha256();h.update(len(name).to_bytes(8,"big"));h.update(name)
    for p in parts:h.update(len(p).to_bytes(8,"big"));h.update(p)
    return h.digest()
class Tree:
    def __init__(self,node,empty):self.node=node;self.empty=empty;self.levels=[];self.count=0
    def append(self,value):
        level=0;self.count+=1
        while level<len(self.levels) and self.levels[level] is not None:
            value=domain(self.node,self.levels[level],value);self.levels[level]=None;level+=1
        if level==len(self.levels):self.levels.append(value)
        else:self.levels[level]=value
    def root(self):
        if not self.count:return domain(self.empty)
        value=None;height=0
        for level,left in enumerate(self.levels):
            if left is None:continue
            if value is None:value=left;height=level;continue
            while height<level:value=domain(self.node,value,value);height+=1
            need(height==level,"Independent Merkle frontier height")
            value=domain(self.node,left,value);height+=1
        return value
def export_tree():return Tree(b"trnm.migration.merkle-node.v0",b"trnm.migration.empty-root.v0")
def delta_tree():return Tree(b"trnm.migration.incremental-delta-node.v0",b"trnm.migration.empty-delta-root.v0")
def context(height,state):
    parts=[bytes([1])*32,bytes([2])*32,bytes([3])*32,bytes([4])*32,height.to_bytes(8,"big"),bytes(8),state,bytes([5])*32,bytes([6])*32]
    return b"".join(parts),domain(b"trnm.migration.source-checkpoint-context.v0",*parts)
def header(base_count,target_count,base_commit,target_commit,delta_root,operations):
    schema=bytes([12])*32;plan=bytes([11])*32
    base_root=domain(b"trnm.test.complete-derive-data.v1",schema,base_commit[64:96])
    target_root=domain(b"trnm.test.complete-derive-data.v1",schema,target_commit[64:96])
    source,source_hash=context(1,base_root);target,target_hash=context(2,target_root)
    bc=base_count.to_bytes(8,"big");tc=target_count.to_bytes(8,"big");dc=operations.to_bytes(8,"big")
    digest=domain(b"trnm.migration.incremental-delta.v0",plan,schema,source_hash,target_hash,base_commit[64:96],base_root,target_commit[64:96],target_root,bc,tc,delta_root,dc)
    return source+target+plan+schema+base_commit[64:96]+base_root+target_commit[64:96]+target_root+bc+tc+delta_root+digest+dc
def observed_prefix(f,status,base_count,target_count):
    need(take(f,8)==b"DRVORCL1","Original magic")
    need(struct.unpack("<4Q",take(f,32))==(status,2,base_count,target_count),"Original status/root calls/full counts")
def scan(root,count=COUNT):
    root=Path(root);started=time.monotonic_ns()
    native=root/"full-million-derive-native";oracle=root/"oracle"
    full=oracle/"actual-million-target-derive.stdout";same=oracle/"actual-million-unchanged-derive.stdout";over=oracle/"actual-million-plus-one-derived-operations.stdout"
    paths={"full_original":full,"same_original":same,"over_original":over,"native_stdin":native/"stdin.raw","native_stdout":native/"stdout.raw","native_stderr":native/"stderr.raw","native_receipt":native/"receipt.json"}
    for name in ("actual-million-target-derive","actual-million-unchanged-derive","actual-million-plus-one-derived-operations"):paths[name+"_stdin"]=oracle/(name+".stdin")
    before={k:fid(v) for k,v in paths.items()}
    for name,variant in (("actual-million-target-derive",0),("actual-million-plus-one-derived-operations",1),("actual-million-unchanged-derive",2)):
        need((oracle/(name+".stdin")).read_bytes()==b"\1"+words(count,variant),"Original complete fixture request differs")
    with over.open("rb") as f:
        observed_prefix(f,121,1,count);need(not f.read(1),"Overbound original trailing bytes")
    with full.open("rb") as originals:
        observed_prefix(originals,0,0,count);original_info=take(originals,272);original_header=take(originals,760)
        need(struct.unpack("<Q",take(originals,8))[0]==count,"Original full operation table count")
        row_tree=export_tree();operation_tree=delta_tree();ordered=hashlib.sha256(b"trnm.migration.ordered-rows.v0");target=hashlib.sha256(b"trnm.migration.target-rows.v0")
        sequences=0;selected=[];samples={};indices=(0,count//2,count-1) if count>1024 else tuple(range(count))
        with paths["native_stdin"].open("rb") as requests,paths["native_stdout"].open("rb") as responses:
            def expect(op,*,a=0,b=0,arg=0,data=b"",status=0,result=0,payload=b"",objects=0,blocks=0,keep=True):
                nonlocal sequences
                n=struct.unpack("<Q",take(requests,8))[0];need(64<=n<4096,("Request span",sequences,n));request=take(requests,n)
                expected=b"SVP00001"+words(op,a,b,arg,0,len(data),0)+data
                need(request==expected,("Complete request bytes differ",sequences+1,op))
                n=struct.unpack("<Q",take(responses,8))[0];need(64<=n<4096,("Response span",sequences,n));response=take(responses,n);sequences+=1
                expected=b"SVPR0001"+words(op,sequences,status,result,len(payload),objects,blocks)+payload
                need(response==expected,("Complete response bytes differ",sequences,op,struct.unpack_from("<7Q",response,8)))
                if keep:selected.append({"sequence":sequences,"opcode":op,"request_hex":request.hex(),"response_hex":response.hex()})
            expect(2,data=words(0),result=1,objects=1,blocks=2)
            expect(4,a=1,result=2,objects=1,blocks=2)
            expect(2,data=words(1),result=3,objects=2,blocks=4)
            expect(3,a=3,data=words(6,8,1)+b"stream"+bytes(8)+bytes([99]),result=1,objects=2,blocks=5)
            expect(4,a=3,result=4,objects=2,blocks=5)
            expect(2,data=words(count),result=5,objects=3,blocks=7)
            for i in range(1,count+1):
                key=i.to_bytes(8,"big");value=bytes([i%251]);row=b"stream"+key+value
                expect(3,a=5,data=words(6,8,1)+row,result=i,objects=3,blocks=7+i,keep=False)
                operation=domain(b"trnm.migration.incremental-delta-row.v0",b"stream",key,b"\1",value)
                need(take(originals,32)==operation,("Complete original canonical operation digest differs",i-1))
                leaf=domain(b"trnm.migration.export-row.v0",b"stream",key,value)
                row_tree.append(leaf);operation_tree.append(operation);ordered.update(leaf);target.update(leaf)
                if i-1 in indices:samples[i-1]=words(6,8,1,1)+row+operation
            need(struct.unpack("<Q",take(originals,8))[0]==len(indices),"Original sample count")
            for index in indices:
                need(struct.unpack("<Q",take(originals,8))[0]==index,"Original sample index")
                need(take(originals,len(samples[index]))==samples[index],"Complete original sample bytes")
            need(not originals.read(1),"Trailing full original bytes")
            commitments=row_tree.root()+ordered.digest()+target.digest()
            empty_commit=export_tree().root()+hashlib.sha256(b"trnm.migration.ordered-rows.v0").digest()+hashlib.sha256(b"trnm.migration.target-rows.v0").digest()
            derived_root=operation_tree.root()
            expected_info=words(count,count,15*count,0,count,1)+derived_root+empty_commit+commitments
            expected_header=header(0,count,empty_commit,commitments,derived_root,count)
            need(original_info==expected_info and original_header==expected_header,"Original metadata/header/roots differ from every independently read row")
            zero_info=words(0,0,0,count,count,1)+delta_tree().root()+commitments+commitments
            with same.open("rb") as zero:
                observed_prefix(zero,0,count,count)
                need(take(zero,272)==zero_info,"Original unchanged full input commitments")
                need(take(zero,760)==header(count,count,commitments,commitments,delta_tree().root(),0),"Original unchanged header")
                need(take(zero,16)==bytes(16) and not zero.read(1),"Original unchanged operations/samples")
            expect(4,a=5,result=6,objects=3,blocks=count+7)
            expect(16,a=2,b=6,result=7,objects=4,blocks=2*count+9)
            def compare(handle,objects,blocks):
                expect(17,a=handle,result=7,payload=expected_info,objects=objects,blocks=blocks)
                for index in indices:expect(18,a=handle,arg=index,result=index,payload=samples[index],objects=objects,blocks=blocks)
                expect(18,a=handle,arg=count,status=86,objects=objects,blocks=blocks)
            compare(7,4,2*count+9)
            expect(0,objects=4,blocks=2*count+9)
            expect(16,a=4,b=6,status=121,objects=4,blocks=2*count+9)
            expect(0,objects=4,blocks=2*count+9)
            expect(16,a=6,b=6,result=8,objects=5,blocks=2*count+11)
            expect(17,a=8,result=7,payload=zero_info,objects=5,blocks=2*count+11)
            expect(18,a=8,status=86,objects=5,blocks=2*count+11)
            expect(5,a=7,result=9,objects=6,blocks=2*count+12)
            for handle,objects,blocks in ((2,5,2*count+10),(4,4,2*count+7),(6,3,count+5),(7,2,count+4),(8,1,count+2)):
                expect(8,a=handle,objects=objects,blocks=blocks)
            compare(9,1,count+2)
            expect(8,a=9);expect(0);expect(26)
            need(not requests.read(1) and not responses.read(1),"Trailing native request/response")
    expected_commands=count+27+2*len(indices)
    need(sequences==expected_commands,"Complete command roster differs")
    receipt=json.loads(paths["native_receipt"].read_bytes())
    need(receipt["commands"]==sequences and receipt["exit_code"]==0 and receipt["clean_close"] is True and receipt["cleanup"] is None and receipt["failure"] is None,"Native natural close receipt differs")
    need(receipt["instrumentation"]=={"mremap_errno_injected":False,"trace":False} and receipt["runtime_host_proxy"] is False,"Native path substituted")
    need(receipt["wall_limit_seconds"]==240 and receipt["elapsed_ns"]<=240*1_000_000_000,"Native original child budget differs")
    for name in ("stdin.raw","stdout.raw","stderr.raw"):need(receipt["files"][name]==fid(native/name),"Native receipt raw artifact identity differs")
    need(not paths["native_stderr"].read_bytes() and not receipt["unconsumed_stdout_hex"],"Unexpected native diagnostic/trailing response")
    need(receipt["stdin_actual_write_bytes"]==receipt["stdin_attempted_bytes"]==before["native_stdin"]["bytes"] and receipt["stdout_bytes"]==before["native_stdout"]["bytes"],"Native pipe byte counts differ")
    after={k:fid(v) for k,v in paths.items()};need(before==after,"An original artifact changed during independent reading")
    return {"schema":"trnm.state-import-derive-independent-artifact-reader.v1","status":"PASS","profile":"complete-million" if count==COUNT else "development-reader-check",
            "original_observations":before,"artifact_before_after_equal":True,"actual_commands_scanned":sequences,
            "actual_complete_target_row_inputs_compared":count,"actual_append_responses_checked":count,"actual_original_operation_digests_recomputed":count,
            "all_native_response_fields_checked":True,"expected_overbound_status":121,"overbound_objects_and_blocks_unchanged":True,
            "input_groups_released_before_clone_read":True,"final_objects":0,"final_blocks":0,
            "full_original_root_builder_calls":2,"fixture_root_mapping_only":True,"full_derived_info":expected_info.hex(),
            "actual_delta_root":derived_root.hex(),"actual_target_commitments":commitments.hex(),"full_byte_sample_indices":list(indices),
            "selected_complete_frames":selected,"native_seconds":receipt["elapsed_ns"]/1e9,"native_child_budget_seconds":240,
            "reader_elapsed_ns":time.monotonic_ns()-started,"source_finality_verified":False,"verified_context_issued":False,
            "application_root_recomputed":False,"original_authenticated_derive_success_claimed":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    need(not a.output.exists(),"Fresh independent reader receipt required");result=scan(a.root)
    a.output.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print(json.dumps({k:result[k] for k in ("status","actual_commands_scanned","actual_original_operation_digests_recomputed","native_seconds","reader_elapsed_ns")},sort_keys=True))
if __name__=="__main__":
    if not __debug__:raise RuntimeError("Optimized Python is not admitted")
    main()
