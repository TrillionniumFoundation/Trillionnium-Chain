"""V7 current source-exact retained readiness machine roles, historical proofs unchanged."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6.machine_admission import (SCHEDULE_PATHS,PRECHECK_READY,PRECHECK_SOURCES,COMPOSED_PATHS,COMPOSED_READY_SCHEMA,COMPOSED_READY_SOURCE_PATHS,COMPOSED_READY_KERNELS,AUTH_MANIFEST,AUTH_READY_SPEC,AUTH_READY_SOURCES,AUTH_PREFIX,check_rec,elf_x64,verify_current_sources)
import struct
SCHEDULE_REPORT='hia/qualification/research-schedule-wave12-combined-c6cc-dot/report.json'
def schedule_report(root,record,parent):
    raw=check_rec(root,record,SCHEDULE_REPORT);j=a.json_exact(raw)
    a.require(all(k in j and j[k]==v for k,v in record['fields'].items()),'current exact readiness evidence report differs')
    a.require(j['schema']=='trnm.research-schedule-wave12-combined-c6cc-qualification.v1' and j['status']=='PASS_CURRENT_V7_BOUNDED_SCHEDULE_NODE_BUILD_AND_SELECTED_SOCKET_UNIT'
              and j['parent_commit']==parent and j['parent_tree']=='4ec16b1909816c1d2a7708976f5b2e63707eaa03'
              and j['current_runtime_pending'] is False and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified')),
              'actual current schedule runtime/authority boundary differs')
    a.require(j['cargo_lock']==a.identity(a.read_regular(root,'trillionnium/Cargo.lock')[0]),'actual current schedule graph lock differs')
    q=j['current_direct_producer_reemit'];a.require({row['name'] for row in q['rows']}=={'precheck','composed','ready-auth'}
              and len(q['rows'])==3 and all(row['returncode']==0 for row in q['rows']),'actual current three ready native producer receipts differ')
    a.pin(q['receipt'])
    actual=j['current_schedule_runtime'];a.require(actual['original_default_passed']==15 and actual['original_selected_passed']==21
              and len(actual['rows'])==2 and {x['name'] for x in actual['rows']}=={'default-schedule','selected-schedule'}
              and all(x['returncode']==0 and len(x['test_terminals'])==1 and x['test_terminals'][0].startswith('ok. '+('15' if x['name']=='default-schedule' else '21')+' passed; 0 failed;') for x in actual['rows']),
              'actual current schedule 15/21 original/selected terminal counts differ')
    a.pin(actual['receipt'])
    build=j['current_node_build'];a.require({x['name'] for x in build['actual_current_all_target_rows']}=={'default-all-targets','selected-all-targets'}
              and {x['name'] for x in build['actual_current_strict_rows']}=={'default-strict','selected-strict'}
              and all(x['returncode']==0 for x in build['actual_current_all_target_rows']+build['actual_current_strict_rows']),
              'actual current Node all-target build and strict results differ')
    prior=j['historical_independent_runtime'];a.require(prior=={'path':'hia/qualification/research-schedule-wave11-combined-3c6d-dot/report.json','identity':{'bytes':47777,'sha256':'6402c8ec0f362dc313f469653cd11930d79bd4625627b0d463b8a09cb4acb312'},'not_current_v7':True}
              and a.identity(a.read_regular(root,prior['path'])[0])==prior['identity'],'retained historical actual schedule causal/runtime report not current or changed')
    return {SCHEDULE_REPORT,prior['path'],'trillionnium/Cargo.lock'}
def verify_schedule(root,record,expected_map,parent):
    a.require(set(record)=={'image','binding','manifest','report'},'exact current precheck ready artifact roster differs')
    for k,n in SCHEDULE_PATHS.items():check_rec(root,record[k],n)
    j=a.json_exact(a.read_regular(root,SCHEDULE_PATHS['manifest'])[0])
    a.require(all(j[k]==v for k,v in PRECHECK_READY.items()),'exact current precheck ready image/core text/marker differs')
    a.require(tuple(j['sources'])==PRECHECK_SOURCES and all(j[k] is False for k in ('consensus_authority','ordinary_node_admission_qualified','production_activation')),
              'current precheck source roster or native authority differs')
    image=check_rec(root,record['image'],SCHEDULE_PATHS['image']);elf_x64(image)
    a.require(a.identity(image)==j['image'] and j['binding']==record['binding']['identity'],'current precheck ELF or binding mismatch')
    names=verify_current_sources(root,j['sources'],expected_map,set(SCHEDULE_PATHS.values()))
    names.update(schedule_report(root,record['report'],parent))
    return names|set(SCHEDULE_PATHS.values())


def verify_composed_schedule(root,record,expected_map,parent):
    a.require(set(record)==set(COMPOSED_PATHS)|{'report'},'exact current composed anchor/route/window artifact identities differ')
    for k,n in COMPOSED_PATHS.items():check_rec(root,record[k],n)
    j=a.json_exact(a.read_regular(root,COMPOSED_PATHS['manifest'])[0])
    a.require(j['schema']==COMPOSED_READY_SCHEMA and j['status']=='EMITTED_AND_TRANSPORT_SMOKE_NOT_NODE_QUALIFIED'
              and tuple(j['sources'])==COMPOSED_READY_SOURCE_PATHS and set(j['kernels'])==set(COMPOSED_READY_KERNELS)
              and all(j[k] is False for k in ('consensus_authority','ordinary_node_admission_qualified','production_activation')),
              'composed current ready source roster/namespace/authority differs')
    for label,expected in COMPOSED_READY_KERNELS.items():
        kernel=j['kernels'][label]
        a.require(all(kernel[k]==v for k,v in expected.items()),'composed current ready image/core text/marker differs: '+label)
        img=check_rec(root,record[label],COMPOSED_PATHS[label]);elf_x64(img)
        a.require(a.identity(img)==kernel['image'],'composed ready actual ELF identity differs')
    a.require(j['binding']==record['binding']['identity'],'composed current binding identity differs')
    names=verify_current_sources(root,j['sources'],expected_map,set(COMPOSED_PATHS.values()))
    names.update(schedule_report(root,record['report'],parent))
    return names|set(COMPOSED_PATHS.values())


def verify_auth_ready(root,record,expected_map,parent):
    a.require(set(record)=={'manifest','images','report'},'exact current entry-ready auth artifact role roster differs')
    raw=check_rec(root,record['manifest'],AUTH_MANIFEST);j=a.json_exact(raw)
    a.require(all(j.get(k)==v for k,v in AUTH_READY_SPEC.items()),'entry-ready auth original/reconstructed machine identities differ')
    a.require(tuple(j['source_inputs'])==AUTH_READY_SOURCES and set(record['images'])==set(AUTH_READY_SPEC['images']),
              'entry-ready auth exact source/image roster differs')
    names=set()
    for name,ids in AUTH_READY_SPEC['images'].items():
        row=record['images'][name]
        oldpath=AUTH_PREFIX+name+'.elf';newpath=AUTH_PREFIX+name+'_ready_v1.elf'
        old=check_rec(root,row['original'],oldpath);new=check_rec(root,row['ready'],newpath)
        elf_x64(old);elf_x64(new)
        a.require(a.identity(old)==ids['original'] and a.identity(new)==ids['ready'],
                  'entry-ready original/new full ELF differs')
        a.require(len(new)==len(old)+AUTH_READY_SPEC['carrier']['bytes']
                  and a.identity(new[len(old):])==AUTH_READY_SPEC['carrier'],
                  'entry-ready appended exact carrier differs')
        # Independently reconstruct the complete old flat ELF: only the actual
        # e_entry and single RX PT_LOAD extents changed, no old business code.
        prefix=bytearray(new[:len(old)])
        for off in (24,96,104):prefix[off:off+8]=old[off:off+8]
        a.require(bytes(prefix)==old,'entry-ready old complete flat ELF not reconstructable')
        a.require(struct.unpack_from('<Q',new,24)[0]==0x400000+len(old)
                  and struct.unpack_from('<Q',new,96)[0]==struct.unpack_from('<Q',new,104)[0]==len(new)
                  and struct.unpack_from('<Q',old,96)[0]==struct.unpack_from('<Q',old,104)[0]==len(old)
                  and struct.unpack_from('<II',new,64)==(1,5),
                  'entry-ready exactly one original RX load/entry/extent geometry differs')
        names.update((oldpath,newpath))
    names.update(verify_current_sources(root,j['source_inputs'],expected_map,{AUTH_MANIFEST}|{x for x in names if x.endswith('_ready_v1.elf')}))
    # Original flat images are still ordinary explicitly bound historical
    # source witnesses; only newly generated ready images are excluded from
    # their own independent producer source map.
    report=record['report'];names.update(schedule_report(root,report,parent))
    names.update((AUTH_MANIFEST,report['path']))
    return names


def verify_actual_raw(root,report_record,locators):
    from pathlib import Path
    import re,mmap,hashlib,os,stat
    a.require(set(locators)=={'direct','runtime','binary_readback','ingress','ingress_binary_readback'},'exact current ready raw locator role roster differs')
    report=a.json_exact(a.read_regular(root,report_record['path'])[0])
    def external(label):
        path=Path(locators[label]);a.require(path.is_absolute() and path.resolve()==path,'current raw locator must be canonical absolute file')
        return path,a.read_regular(path.parent,path.name)[0]
    p,data=external('direct');q=report['current_direct_producer_reemit']
    rows=a.json_exact(data);a.require(a.identity(data)==q['receipt'] and len(rows)==14
        and {x['name'] for x in rows}=={'tcp_frame','socket_nonblocking','socket_nodelay','socket_peer_addr','socket_timeout','m05','m00','reserve','precheck','composed','ready-auth','da-manifest','da-spki','pq-public-verify'}
        and all(x['returncode']==0 for x in rows) and [x for x in rows if x['name'] in ('precheck','composed','ready-auth')]==q['rows'],'actual complete direct producer terminal receipt differs')
    for row in rows:
        log=a.read_regular(p.parent,row['name']+'.log')[0]
        a.require(a.identity(log)['sha256']==row['log_sha256'],'actual direct native producer original log differs '+row['name'])
    p,data=external('runtime');runtime=report['current_schedule_runtime']
    a.require(a.identity(data)==runtime['receipt'] and a.json_exact(data)==runtime['rows'],'actual current original/selected schedule runtime receipt differs')
    binary_paths={}
    for row in runtime['rows']:
        name=row['name'];stdout=a.read_regular(p.parent,name+'.stdout')[0];stderr=a.read_regular(p.parent,name+'.stderr')[0]
        a.require(a.identity(stdout)==row['stdout'] and a.identity(stderr)==row['stderr']
                  and row['test_terminals']==[x[len('test result: '):] for x in stdout.decode().splitlines() if x.startswith('test result: ')],
                  'actual original current schedule test output differs '+name)
        matches=re.findall(r'Running tests/research_work_schedule.rs \((/[^\n]+)\)',stderr.decode())
        a.require(len(matches)==1,'actual current schedule binary path absent/ambiguous');binary_paths[name.split('-')[0]]=Path(matches[0])
    p,data=external('binary_readback');image_readback=runtime['exact_test_binary_image_readback']
    a.require(a.identity(data)==image_readback['receipt'] and a.json_exact(data)==image_readback['profiles'] and set(binary_paths)=={'default','selected'},'exact current linked/full native image report differs')
    image_names={SCHEDULE_PATHS['image'],COMPOSED_PATHS['route'],COMPOSED_PATHS['window'],COMPOSED_PATHS['anchor']}
    for mode,binpath in binary_paths.items():
        a.require(binpath.is_absolute() and binpath.resolve()==binpath,'exact current test binary path must be canonical')
        before=binpath.stat();a.require(stat.S_ISREG(before.st_mode),'actual current test binary is not regular')
        record=image_readback['profiles'][mode];a.require({x['path'] for x in record['images']}==image_names and len(record['images'])==4,'actual current four complete image roster differs')
        with binpath.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:
            a.require({'bytes':len(mm),'sha256':hashlib.sha256(mm).hexdigest()}==record['binary'],'actual current schedule test binary identity differs')
            for row in record['images']:
                image=a.read_regular(root,row['path'])[0];offset=mm.find(image);count=0
                while offset!=-1:
                    count+=1;offset=mm.find(image,offset+len(image))
                a.require(a.identity(image)==row['identity'] and count==row['complete_image_occurrences']==(0 if mode=='default' else 1),'actual current complete linked schedule image count differs '+mode)
        after=binpath.stat();a.require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),'actual schedule binary identity interval changed')
    p,data=external('ingress');ingress=report['current_selected_ingress_exact_unit']
    a.require(report['current_ingress_exact_unit_pending'] is False and a.identity(data)==ingress['receipt'] and a.json_exact(data)==ingress['row'],'actual current selected ingress exact unit receipt differs')
    row=ingress['row'];a.require(row['name']=='selected-ingress-socket-exact' and row['returncode']==0 and 'ingress::tests::ordinary_reconnect_peer_adapter_retains_borrow_deadline_and_nodelay_order' in row['command'] and row['command'][-2:]==['--','--exact']
         and len(row['test_terminals'])==1 and row['test_terminals'][0].startswith('ok. 1 passed; 0 failed;'),'actual current selected ingress exact original test scope differs')
    stdout=a.read_regular(p.parent,'selected-ingress.stdout')[0];stderr=a.read_regular(p.parent,'selected-ingress.stderr')[0]
    a.require(a.identity(stdout)==row['stdout'] and a.identity(stderr)==row['stderr'] and row['test_terminals']==[x[len('test result: '):] for x in stdout.decode().splitlines() if x.startswith('test result: ')],'actual current ingress original test output differs')
    matches=re.findall(r'Running unittests src/lib.rs \((/[^\n]+)\)',stderr.decode());a.require(len(matches)==1,'actual current selected ingress binary locator absent')
    binary=Path(matches[0]);a.require(binary.is_absolute() and binary.resolve()==binary,'ingress actual test binary path must be canonical')
    p,data=external('ingress_binary_readback');readback=ingress['actual_ready_binary_readback']
    a.require(a.identity(data)==readback['receipt'] and a.json_exact(data)==readback['data'],'current ingress actual ready image receipt differs')
    record=readback['data'];ready_names={AUTH_PREFIX+n+'_ready_v1.elf' for n in AUTH_READY_SPEC['images']}
    a.require({x['path'] for x in record['ready_images']}==ready_names and len(record['ready_images'])==3,'current ingress three ready images roster differs')
    before=binary.stat()
    with binary.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:
        a.require({'bytes':len(mm),'sha256':hashlib.sha256(mm).hexdigest()}==record['binary'],'actual current ingress selected binary identity differs')
        for x in record['ready_images']:
            image=a.read_regular(root,x['path'])[0];offset=mm.find(image)
            a.require(a.identity(image)==x['identity'] and offset!=-1 and mm.find(image,offset+len(image))==-1 and x['complete_image_occurrences']==1,'actual selected ready image must occur exactly once')
    after=binary.stat();a.require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),'actual ingress test binary interval changed')
    return image_names|ready_names
