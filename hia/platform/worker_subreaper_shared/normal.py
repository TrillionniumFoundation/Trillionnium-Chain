"""Ordinary executable and independent C11/C++17 consumers of the private ABI."""
from pathlib import Path
import json
import shutil
import subprocess
import time
from hia.platform.worker_subreaper_shared import contract, controls
from hia.platform.worker_subreaper_shared.build import save_json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PROTOCOL=(('empty',b'',(),0,0),('one',b'\1',(),0,1),('repeat',b'\1'*3,(),0,3),
          ('unknown',b'\0',(),64,0),('prefix-unknown',b'\1\1\0\1',(),64,2),
          ('extra-argument',b'\1',('unexpected',),64,0),('unknown-high',b'\xff',(),64,0))


def execute(argv,directory,stem,*,stdin=b'',timeout=25):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    (directory/(stem+'.stdin.raw')).write_bytes(stdin)
    started=time.monotonic()
    try:
        result=subprocess.run(list(map(str,argv)),input=stdin,capture_output=True,cwd=ROOT,timeout=timeout)
        stdout,stderr,code,timed_out=result.stdout,result.stderr,result.returncode,False
    except subprocess.TimeoutExpired as error:
        stdout,stderr,code,timed_out=error.stdout or b'',error.stderr or b'',None,True
    (directory/(stem+'.stdout.raw')).write_bytes(stdout)
    (directory/(stem+'.stderr.raw')).write_bytes(stderr)
    receipt={'argv':list(map(str,argv)),'cwd':str(ROOT),'timeout_seconds':timeout,'timed_out':timed_out,
             'exit_code':code,'seconds':time.monotonic()-started,
             **{name+'_sha256':contract.digest(raw) for name,raw in (('stdin',stdin),('stdout',stdout),('stderr',stderr))}}
    save_json(directory/(stem+'.command.json'),receipt)
    return receipt,stdout,stderr


def protocol(image,original,directory):
    directory=Path(directory);directory.mkdir(parents=True)
    rows=[]
    for name,data,args,code,count in PROTOCOL:
        for backend,artifact in (('original',original),('native',image)):
            stem=name+'-'+backend
            receipt,stdout,stderr=execute([artifact,*args],directory,stem,stdin=data,timeout=10)
            controls.require(receipt['exit_code']==code and not receipt['timed_out'] and not stderr
                             and len(stdout)==128*count,'Ordinary complete protocol failed: '+stem)
            rows.append({'name':name,'backend':backend,'observations':[
                controls.fields(stdout[index:index+128]) for index in range(0,len(stdout),128)]})
    report={'status':'PASS','rows':rows};save_json(directory/'report.json',report);return report


def caller_source():
    return r'''#define _GNU_SOURCE
#include "worker_subreaper_shared.h"
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
int main(int argc,char **argv) {
    if(argc!=2) return 2;
    int fd=open(argv[1],O_RDONLY|O_CLOEXEC);struct stat st;
    if(fd<0 || fstat(fd,&st) || st.st_size!=TRNM_SHARED_INSTALL_IMAGE_BYTES) return 3;
    void *base=mmap(0,TRNM_SHARED_INSTALL_IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE,fd,0);
    if(base==MAP_FAILED || close(fd)) return 4;
    if(mprotect(base,TRNM_SHARED_INSTALL_WRITABLE_OFFSET,PROT_READ|PROT_EXEC)) return 5;
    trnm_shared_install_fn install;trnm_shared_snapshot_fn snapshot;trnm_shared_release_fn release;
    void *entry=(uint8_t*)base+TRNM_SHARED_INSTALL_ENTRY;memcpy(&install,&entry,sizeof install);
    entry=(uint8_t*)base+TRNM_SHARED_SNAPSHOT_ENTRY;memcpy(&snapshot,&entry,sizeof snapshot);
    entry=(uint8_t*)base+TRNM_SHARED_RELEASE_ENTRY;memcpy(&release,&entry,sizeof release);
    uintptr_t first=install();uint8_t a[128],b[128],held[128],vector;
    if(trnm_shared_result_is_errno(first) || snapshot(first,a)) return 6;
    uintptr_t second=install();
    if(trnm_shared_result_is_errno(second) || first==second || snapshot(second,b)) return 7;
    if(snapshot(first,held) || memcmp(a,held,128) || mincore((void*)first,4096,&vector)) return 8;
    if(release(first)) return 9;
    errno=0;if(mincore((void*)first,4096,&vector)!=-1 || errno!=ENOMEM) return 10;
    if(snapshot(second,held) || memcmp(b,held,128) || release(second)) return 11;
    errno=0;if(mincore((void*)second,4096,&vector)!=-1 || errno!=ENOMEM) return 12;
    if(munmap(base,TRNM_SHARED_INSTALL_IMAGE_BYTES)) return 13;
    if(write(1,a,128)!=128 || write(1,b,128)!=128) return 14;
    return 0;
}
'''


def c_callers(image,directory):
    directory=Path(directory);directory.mkdir(parents=True)
    (directory/'caller.c').write_text(caller_source())
    rows=[]
    for name,compiler_name,language in (('c11','cc','c11'),('cxx17','c++','c++17')):
        compiler=Path(shutil.which(compiler_name) or compiler_name).resolve(strict=True)
        shutil.copyfile(compiler,directory/(name+'.compiler'))
        argv=[str(compiler),'-std='+language,'-Wall','-Wextra','-Werror','-O2','-I',str(HERE),
              str(directory/'caller.c'),'-o',str(directory/name)]
        # C++ already supplies _GNU_SOURCE on this supported GNU/Linux compiler.
        if name=='cxx17':argv.insert(1,'-U_GNU_SOURCE')
        receipt,stdout,stderr=execute(argv,directory,name+'.build',timeout=30)
        controls.require(receipt['exit_code']==0 and not receipt['timed_out'] and not stdout and not stderr,
                         'Independent caller compilation failed: '+name)
        receipt,stdout,stderr=execute([directory/name,image],directory,name+'.run',timeout=10)
        controls.require(receipt['exit_code']==0 and not receipt['timed_out'] and not stderr and len(stdout)==256,
                         'Independent actual C ABI caller failed: '+name)
        rows.append({'name':name,'compiler':str(compiler),'compiler_sha256':contract.digest(compiler.read_bytes()),
                     'binary_sha256':contract.digest((directory/name).read_bytes()),
                     'observations':[controls.fields(stdout[:128]),controls.fields(stdout[128:])]})
    report={'status':'PASS','rows':rows};save_json(directory/'report.json',report);return report
