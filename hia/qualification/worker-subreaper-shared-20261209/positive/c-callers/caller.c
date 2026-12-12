#define _GNU_SOURCE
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
