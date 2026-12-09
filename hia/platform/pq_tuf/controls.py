"""Normal process protocol, real descriptors and owned-mapping observations."""
from pathlib import Path
import json
import os
import resource
import select
import struct
import subprocess
import time

from hia.platform.build import sealed_executable
from hia.platform.pq_tuf.contract import identity as ident

def frame(raw):
    return struct.pack("<Q", len(raw)) + raw

def qualify_controls(image, cases, prior, output):
    out = Path(output).absolute()
    out.mkdir(mode=0o700)
    report = {"status": "FAIL", "rows": [], "ptrace_or_syscall_injection_used": False}
    def save():
        (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    def response(name,ordinal):
     row=prior[name];message=bytes.fromhex(row['message_hex']);return struct.pack('<8sQII',b'TUFMSG01',ordinal,row['status'],len(message))+message
    def run(label,payload,expected_exit,wanted,*,extra=(),close_fd=None,address_limit=None):
     d=out/label;d.mkdir(mode=0o700);(d/'stdin.raw').write_bytes(payload);fd=sealed_executable(image,label)
     def prepare():
      resource.setrlimit(resource.RLIMIT_CORE,(0,0))
      if address_limit is not None:resource.setrlimit(resource.RLIMIT_AS,(address_limit,address_limit))
      if close_fd is not None:os.close(close_fd)
     start=time.monotonic_ns()
     try:p=subprocess.Popen(['/proc/self/fd/'+str(fd),*extra],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,pass_fds=(fd,),env={'PATH':''},cwd=d,preexec_fn=prepare)
     finally:os.close(fd)
     try:stdout,stderr=p.communicate(payload,timeout=15)
     except subprocess.TimeoutExpired:
      p.kill();stdout,stderr=p.communicate(timeout=3)
      (d/'stdout.raw').write_bytes(stdout);(d/'stderr.raw').write_bytes(stderr)
      raise AssertionError('ordinary control exceeded its 15-second test bound: '+label)
     (d/'stdout.raw').write_bytes(stdout);(d/'stderr.raw').write_bytes(stderr)
     row={'label':label,'exit_code':p.returncode,'expected_exit':expected_exit,'input':ident(payload),'stdout':ident(stdout),'stderr':ident(stderr),
      'elapsed_ns':time.monotonic_ns()-start,'close_own_descriptor':close_fd,'address_limit':address_limit,
      'matches':p.returncode==expected_exit and stdout==wanted and stderr==b''}
     (d/'receipt.json').write_text(json.dumps(row,sort_keys=True,indent=2)+'\n');report['rows'].append(row);save();assert row['matches'],row
    run('clean-empty-eof',b'',0,b'')
    for size in range(1,8):run('partial-header-'+str(size),b'\0'*size,64,b'')
    for size in (0,1,16,0x7ffffffffffff001,2**64-1):run('refused-length-'+str(size),struct.pack('<Q',size),64,b'')
    valid=cases['empty'];valid_frame=frame(valid)
    for amount in (0,1,len(valid)-1):run('partial-body-'+str(amount),struct.pack('<Q',len(valid))+valid[:amount],64,b'')
    run('extra-argument',b'',64,b'',extra=('not-a-mode',))
    run('prefix-then-partial-header',valid_frame+b'\x01',64,response('empty',1))
    run('prefix-then-partial-body',valid_frame+struct.pack('<Q',len(valid))+valid[:-1],64,response('empty',1))
    run('semantic-refusal-then-good',frame(cases['float-0'])+valid_frame,0,response('float-0',1)+response('empty',2))
    run('semantic-refusal-then-partial-header',frame(cases['float-0'])+b'\0',64,response('float-0',1))
    bad_magic=bytearray(valid);bad_magic[19]^=1
    invalids={
     'bad-value-magic':bytes(bad_magic),
     'bad-scheme-extent':struct.pack('<Q',2**64-1)+bytes(24),
     'invalid-scheme-utf8':struct.pack('<Q',1)+b'\xff'+valid[19:],
     'extra-value-suffix':valid+b'x',
     'truncated-value':valid[:-1],
     'invalid-value-tag':valid[:23]+b'\xff'+valid[24:],
     'impossible-child-count':valid[:28]+b'\xff'*4,
    }
    for name,raw in invalids.items():
     wanted=struct.pack('<8sQII',b'TUFMSG01',1,100,0)+response('empty',2)
     run(name+'-then-good',frame(raw)+valid_frame,0,wanted)
    run('actual-stdin-ebadf',b'',74,b'',close_fd=0)
    run('actual-stdout-ebadf',valid_frame,74,b'',close_fd=1)
    run('actual-raw-allocation-refusal',struct.pack('<Q',64<<20),72,b'',address_limit=2<<20)
    run('actual-work-allocation-refusal',frame(cases['bytes-plain-0']),72,b'',address_limit=2<<20)
    # Observe only this newly created ordinary child while its input pipe stays open.
    d=out/'live-owned-mappings';d.mkdir(mode=0o700);fd=sealed_executable(image,'tuf-live-lifetime')
    try:p=subprocess.Popen(['/proc/self/fd/'+str(fd)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,pass_fds=(fd,),env={'PATH':''},cwd=d)
    finally:os.close(fd)
    observed=[];messages=[];requests=[]
    def read_exact(count):
     data=b'';deadline=time.monotonic()+15
     while len(data)<count:
      left=deadline-time.monotonic();assert left>0
      ready,_,_=select.select([p.stdout],[],[],left);assert ready
      part=os.read(p.stdout.fileno(),count-len(data));assert part;data+=part
     return data
    def snapshot(label):
     maps=Path('/proc',str(p.pid),'maps').read_text()
     assert not any(x in maps for x in ('libc.so','libpython','libstd','ld-linux'))
     fds={q.name:os.readlink(q) for q in Path('/proc',str(p.pid),'fd').iterdir()}
     path=d/(label+'.maps');path.write_text(maps)
     return {'label':label,'pid':p.pid,'maps':ident(maps.encode()),'fds':fds,
      'non_stack_maps':[line for line in maps.splitlines() if '[stack]' not in line]}
    live_names=['empty','bytes-plain-0','values-wide-0','float-0','empty','bytes-plain-1','nested-count-over-limit','empty']
    try:
     for ordinal,name in enumerate(live_names,1):
      payload=frame(cases[name]);requests.append(payload)
      if ordinal==1:
       for byte in payload[:8]:p.stdin.write(bytes((byte,)));p.stdin.flush();time.sleep(0.002)
       p.stdin.write(payload[8:]);p.stdin.flush()
      else:p.stdin.write(payload);p.stdin.flush()
      header=read_exact(24);magic,actual_ordinal,status,length=struct.unpack('<8sQII',header)
      assert magic==b'TUFMSG01' and actual_ordinal==ordinal and length in (0,68)
      answer=header+read_exact(length);messages.append(answer);assert answer==response(name,ordinal)
      observed.append(snapshot(str(ordinal)+'-'+name))
     first=observed[0]
     assert all(row['non_stack_maps']==first['non_stack_maps'] and row['fds']==first['fds'] for row in observed)
     p.stdin.close();tail=p.stdout.read();stderr=p.stderr.read();exit_code=p.wait(timeout=3)
     assert exit_code==0 and tail==stderr==b''
    finally:
     try:
      if p.poll() is None:p.kill();p.wait(timeout=3)
     finally:
      for stream in (p.stdin, p.stdout, p.stderr):
       if stream is not None:stream.close()
    (d/'stdin.raw').write_bytes(b''.join(requests));(d/'stdout.raw').write_bytes(b''.join(messages))
    (d/'observations.json').write_text(json.dumps(observed,sort_keys=True,indent=2)+'\n')
    report['live_lifetime']={'requests':live_names,'observations':observed,'exit_code':exit_code,'raw_and_work_mappings_absent_after_each_response':True,
    'descriptor_set_unchanged':True,'no_host_language_or_libc_mapping':True,'first_header_written_one_byte_at_a_time':True,'ptrace_or_syscall_injection_used':False}

    report.update(status="PASS", native_image=ident(image),
                  protocol_and_os_controls=len(report["rows"]),
                  ordinary_lifetime_observations=len(observed),
                  eintr_fault_injection_qualified=False)
    save()
    return report
