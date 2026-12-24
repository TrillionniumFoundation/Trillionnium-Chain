"""Reproduce exact isolated candidate from unchanged checked original components."""
from pathlib import Path
import hashlib,struct
from hia.tools.toolchain import pinned_toolchain,compose_source
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    pinned_toolchain()
    raw,_=compose_source(ROOT/'hia/src/bench/profile.hepta')
    assert sha(raw)=='c3ef0718ad2aa6d66b033825761b388c126576ae952130a22a6fe511c6e55cdf'
    fp=bytes.fromhex((HERE/'ln3-private-footprint.hex').read_text())
    assert len(fp)==536 and sha(fp)=='aae34b42d324cf998122ee5dad652ba8806f22a496cb98d52ed11ce4a26063a5'
    old=b'  v20:u64 = const() {"value":4613937818241073152}\n  v21:u64 = call(v5,v20) {"function":"bench_ln"}\n'
    new=b'  v21:u64 = call(v5) {"function":"bprof_ln3_replay"}\n'
    assert raw.count(old)==1 and b'fn bprof_ln3_replay(' not in raw
    raw=raw.replace(old,new).replace(b'trnm_bench_derived_profile_v1\n',b'trnm_bench_derived_profile_ln3_replay_v1\n',1)
    lines=['fn bprof_ln3_replay(v0:mutbuf) -> (u64) effects(read,write,trap) entry(entry)','block entry(v0:mutbuf)']
    for i,(offset,value) in enumerate(zip(list(range(0,520,8))+[992,1008],struct.unpack('<67Q',fp))):
        a,b,c=3*i+1,3*i+2,3*i+3
        lines.extend(['  v%d:u64 = const() {"value":%d}'%(a,offset),'  v%d:u64 = const() {"value":%d}'%(b,value),'  v%d:u64 = call(v0,v%d,v%d) {"function":"bench_put"}'%(c,a,b)])
    lines.extend(['  v202:u64 = const() {"value":%d}'%int('3ff193ea7aad030b',16),'  ret(v202)','end'])
    candidate=raw+('\n'.join(lines)+'\n').encode()
    assert candidate==(HERE/'bench_profile_ln3_replay_v1.hepta.txt').read_bytes()
    assert sha(candidate)=='1f0a46532f4177f6dfcc67ec862a520905f276224ef9010871ec09e74439fb02'
    output=ROOT/'hia/src/experimental/bench_profile_ln3_replay_v1.hepta'
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('xb') as file:file.write(candidate)
if __name__=='__main__':main()
