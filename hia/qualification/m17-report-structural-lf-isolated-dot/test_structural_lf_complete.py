"""Exact complete-buffer structural LF count differential on existing and general controls."""
from pathlib import Path
import hashlib,json,os,struct
from hia.tests.native_support import NativeModule
from hia.tests.test_bench_report import report_frame,report_case,U64
from hia.tests.test_bench_report_fixed_point import seed,state_frame,call_request
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["TRNM_M17_LF_EVIDENCE"])
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def main():
    fixture=ROOT/"hia/tests/fixtures/bench_report_fixed_point_v1.json"
    raw=fixture.read_bytes();assert ident(raw)["sha256"]=="b87fa673a5f888700d74e62a4f5ecbfba81c93ad45e0c7ab1371647f59a190c3"
    witnesses=json.loads(raw)["witnesses"]
    display="輪郭 é/候補\r\nline\n終".encode();basename="要約-🥸.txt".encode();failure="synthetic: 許可\r\nmissing\n終".encode()
    good=[];refuse=[]
    def add(frame,group):good.append((report_case(frame),group))
    for w in witnesses:
        prefix,body=seed(w)
        for state,p,n,e in ((0,b"",b"",b""),(1,b"",b"",failure),(2,display,basename,b""),(3,display,basename,failure)):
            add(state_frame(prefix,state,p,n,e),"retained")
        fixed_overhead=len(body+b"profile.report.path=\nprofile.report.artifact_basename="+basename+b"\n")
        for boundary in (10000,100000):
            target=boundary-fixed_overhead-80
            for offset in (-12,-4,4,12):
                add(state_frame(prefix,2,display+b"z"*(target+offset-len(display)),basename),"retained")
        line_base=(body+b"profile.report.path="+display+b"\nprofile.report.artifact_basename="+basename+b"\n").count(b"\n")+2
        for target in (998,999,1000,1001):
            n=target-line_base
            add(state_frame(prefix,2,display+b"\r\n"*(n//2)+b"\n"*(n-n//2),basename),"retained")
        # General all valid enum strategies and all states; display strings
        # vary arbitrary LF/CRLF/CR/NUL/multibyte tails without assuming text lines.
        for workload in range(3):
            for strategy in range(7):
                ctx=bytearray(prefix)
                struct.pack_into("<Q",ctx,8,workload);struct.pack_into("<Q",ctx,16,strategy)
                struct.pack_into("<Q",ctx,72,0);struct.pack_into("<Q",ctx,80,0)
                for state,p,n,e in ((0,b"",b"",b""),(1,b"",b"",failure),(2,b"",b"",b""),(2,b"\n\r\n\r\0"+display,b"\r\n"+basename+b"\n",b""),(3,display,b"\n"+basename+b"\r\n",b"\n\r\n"+failure)):
                    add(state_frame(bytes(ctx),state,p,n,e),"general_states")
                no_profile=bytearray(ctx);struct.pack_into("<Q",no_profile,56,0);struct.pack_into("<Q",no_profile,64,0)
                add(state_frame(bytes(no_profile),0),"profile_disabled")
        # Public synthetic extreme numeric patterns, admitted float bit
        # values and full u128 formatting; exact comparison only, not timed.
        for bits in (0,1,0x8000000000000000,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000000000,0x7fefffffffffffff):
            p=bytearray(prefix)
            struct.pack_into("<Q",p,96,U64);struct.pack_into("<Q",p,104,U64)
            for i in (5,6):struct.pack_into("<Q",p,128+8*i,bits)
            for i in range(51):
                if i not in {8,16,32,35,38,39,42,45}:struct.pack_into("<Q",p,264+8*i,bits)
            add(state_frame(bytes(p),2,b"\r\n"+display,basename+b"\n"),"numeric_domain")
        for repeats in (0,1,1000,1001,U64):
            for match in (0,1):
                q=bytearray(prefix);struct.pack_into("<Q",q,72,repeats);struct.pack_into("<Q",q,80,match)
                add(state_frame(bytes(q),0),"replay_controls")
        for one_short in ((-1,0),(0,-1)):
            refuse.append((call_request(state_frame(prefix,2,display,basename),*one_short),100))
    # Exact retained ordinary report refusal roster.
    base=report_frame();normal=report_case(base)
    def bad(value,code,o=None,s=None):
        refuse.append((("f0",[value,normal[1][1] if o is None else o,normal[1][2] if s is None else s]),code))
    for length in (0,1,7,8,127,263,671,751,815,847):bad(base[:length],1)
    bad(b"X"+base[1:],2);bad(base+b"x",1)
    for offset,value in ((8,3),(16,7),(56,2),(64,2),(80,2),(520,5),(672,2),(680,7),(816,4)):
        p=bytearray(base);struct.pack_into("<Q",p,offset,value);bad(bytes(p),3)
    for offset in (824,832,840):
        p=bytearray(base);struct.pack_into("<Q",p,offset,U64);bad(bytes(p),1)
    active=[0,0,1,1,1,1,1,1,0,0,0,0,0,1,1]
    for invalid in (b"\x80",b"\xc0\x80",b"\xed\xa0\x80",b"\xf4\x90\x80\x80",b"\xe2\x82"):
        x=report_frame(active,state=2,path=invalid);bad(x,4);bad(x,4,b"",b"")
    for cap in (0,39,40,len(normal[1][1])-14):bad(base,100,bytes([0xa5])*cap)
    for cap in (0,8191,len(normal[1][2])-18):bad(base,100,s=bytes([0xd3])*cap)
    source=ROOT/"hia/src/bench/report.hepta";candidate=ROOT/"hia/src/experimental/bench_report_structural_lf_v1.hepta"
    groups={name:sum(g==name for _,g in good) for _,name in good}
    records={}
    for backend in ("direct","selfhost"):
        with NativeModule(source,backend=backend,byte_exports=("f0",)) as a,NativeModule(candidate,backend=backend,byte_exports=("f0",)) as b:
            h=hashlib.sha256();count=0
            for case,group in good:
                x=a.call(*case,timeout=60).require_returned();y=b.call(*case,timeout=60).require_returned()
                assert x.value==y.value==0 and x.arguments==y.arguments,(backend,group,count)
                assert x.arguments[0]==case[1][0]
                o=x.arguments[1];tag,code,n,e,z=struct.unpack_from("<8s4Q",o)
                assert tag==b"BRPTOUT1"
                used=40+n+e+z;assert used<=len(o) and o[used:]==case[1][1][used:]
                required=8192+len(case[1][0])+2*(32768+len(case[1][0])-848)
                assert x.arguments[2][required:]==case[1][2][required:]
                for value in x.arguments:h.update(value)
                count+=1
            for case,want in refuse:
                x=a.call(*case).require_returned();y=b.call(*case).require_returned()
                assert x.value==y.value==want and x.arguments==y.arguments==case[1]
            records[backend]={"complete_buffer_rows":count,"atomic_refusals":len(refuse),"active_artifact_sha256":a.artifact_sha256,"candidate_artifact_sha256":b.artifact_sha256,"complete_input_output_scratch_sha256":h.hexdigest()}
            print(backend,json.dumps(records[backend],sort_keys=True),flush=True)
    assert records["direct"]["complete_input_output_scratch_sha256"]==records["selfhost"]["complete_input_output_scratch_sha256"]
    doc={"schema":"trnm.m17.structural-lf-report-complete-buffer-parity.v1","status":"PASS_EXACT_BOTH_VERSIONS_STATES_AND_ATOMIC_REFUSALS","groups":groups,"all_valid_rows":len(good),"refusals":len(refuse),"roles":records,"active_source":ident(source.read_bytes()),"candidate":ident(candidate.read_bytes()),"existing_fixture":ident(raw),"complete_input_output_scratch_exact":True,"production_activation":False}
    q=OUT/"complete-parity.json";q.write_text(json.dumps(doc,sort_keys=True,indent=2)+"\n");print(ident(q.read_bytes()))
if __name__=="__main__":main()
