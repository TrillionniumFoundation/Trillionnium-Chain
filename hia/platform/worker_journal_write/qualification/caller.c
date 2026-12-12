#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include "worker_journal_write.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr,"caller:%d: %s errno=%d\n",__LINE__,#x,errno); return 1; } } while(0)
typedef uint64_t (*entry_fn)(const unsigned char *,uint64_t,const unsigned char *,uint64_t);
#ifdef __cplusplus
static_assert(sizeof(entry_fn)==sizeof(void *),"ELF function-pointer representation");
#else
_Static_assert(sizeof(entry_fn)==sizeof(void *),"ELF function-pointer representation");
#endif

static int verify_file(const char *path,uint64_t length) {
    int fd=open(path,O_RDONLY|O_CLOEXEC);if(fd<0)return 0;
    struct stat st;if(fstat(fd,&st)!=0||!S_ISREG(st.st_mode)||(st.st_mode&0777)!=0600||st.st_nlink!=1||(uint64_t)st.st_size!=length){close(fd);return 0;}
    unsigned char buffer[65536];uint64_t at=0;
    while(at<length){size_t wanted=(size_t)((length-at)<sizeof(buffer)?length-at:sizeof(buffer));ssize_t n=read(fd,buffer,wanted);if(n<=0){close(fd);return 0;}
        for(ssize_t i=0;i<n;++i)if(buffer[i]!=(unsigned char)(((at+(uint64_t)i)*37+11)&255)){close(fd);return 0;}
        at+=(uint64_t)n;
    }
    unsigned char end;int okay=read(fd,&end,1)==0;close(fd);return okay;
}

int main(int argc,char **argv) {
    CHECK(argc==4);CHECK(chdir(argv[2])==0);
    void *library=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);CHECK(library!=NULL);
    void *symbol=dlsym(library,argv[3]);CHECK(symbol!=NULL);entry_fn call;memcpy(&call,&symbol,sizeof(call));
    CHECK(call(NULL,0,NULL,0)==((UINT64_C(3)<<32)|11));
    CHECK(call(NULL,1,NULL,0)==(UINT64_C(4)<<32));
    CHECK(call((const unsigned char *)"x",1,NULL,1)==(UINT64_C(4)<<32));
    CHECK(call((const unsigned char *)"x",UINT64_C(1)<<63,NULL,0)==(UINT64_C(4)<<32));
    CHECK(call((const unsigned char *)"x",1,NULL,UINT64_C(1)<<63)==(UINT64_C(4)<<32));
    const unsigned char nul_path[]={'a',0,'b'};
    CHECK(call(nul_path,sizeof(nul_path),NULL,0)==((UINT64_C(3)<<32)|6));
    long page=sysconf(_SC_PAGESIZE);CHECK(page==4096);
    const uint64_t length=UINT64_C(67108865); /* Original helper has no 64MiB cap. */
    size_t span=(size_t)((length+64+4095)&~UINT64_C(4095));
    unsigned char *mapping=(unsigned char *)mmap(NULL,span+8192,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    CHECK(mapping!=MAP_FAILED);unsigned char *arena=mapping+4096;
    CHECK(mprotect(arena,span,PROT_READ|PROT_WRITE)==0);memset(arena,0xa5,span);
    unsigned char *data=arena+32;for(uint64_t i=0;i<length;++i)data[i]=(unsigned char)((i*37+11)&255);
    CHECK(mprotect(arena,span,PROT_READ)==0);
    unsigned char path_arena[96];memset(path_arena,0xc7,sizeof(path_arena));
    const unsigned char path_bytes[]={'r','a','w','-',0xff,'-','j','o','u','r','n','a','l'};
    memcpy(path_arena+16,path_bytes,sizeof(path_bytes));
    char path[sizeof(path_bytes)+1];memcpy(path,path_bytes,sizeof(path_bytes));path[sizeof(path_bytes)]=0;
    struct sigaction before,after;CHECK(sigaction(SIGPIPE,NULL,&before)==0);
    CHECK(call(path_arena+16,sizeof(path_bytes),data,length)==0);
    CHECK(sigaction(SIGPIPE,NULL,&after)==0);CHECK(before.sa_handler==after.sa_handler&&before.sa_flags==after.sa_flags);
    for(int signo=1;signo<65;++signo)CHECK(sigismember(&before.sa_mask,signo)==sigismember(&after.sa_mask,signo));
    for(size_t i=0;i<16;++i)CHECK(path_arena[i]==0xc7);
    CHECK(memcmp(path_arena+16,path_bytes,sizeof(path_bytes))==0);
    for(size_t i=16+sizeof(path_bytes);i<sizeof(path_arena);++i)CHECK(path_arena[i]==0xc7);
    for(size_t i=0;i<32;++i)CHECK(arena[i]==0xa5&&data[length+i]==0xa5);
    CHECK(verify_file(path,length));
    CHECK(call(path_arena+16,sizeof(path_bytes),data,17)==0);CHECK(verify_file(path,17));
    CHECK(call(path_arena+16,sizeof(path_bytes),NULL,0)==0);CHECK(verify_file(path,0));
    int saved=dup(1);CHECK(saved>=0);CHECK(close(1)==0);
    uint64_t closed_status=call(path_arena+16,sizeof(path_bytes),data,7);
    errno=0;int closed_check=fcntl(1,F_GETFD),closed_errno=errno;
    CHECK(dup2(saved,1)==1);CHECK(close(saved)==0);
    CHECK(closed_status==0&&closed_check==-1&&closed_errno==EBADF);CHECK(verify_file(path,7));
    for(uint64_t i=0;i<length;++i)CHECK(data[i]==(unsigned char)((i*37+11)&255));
    CHECK(unlink(path)==0);CHECK(munmap(mapping,span+8192)==0);CHECK(dlclose(library)==0);
    CHECK(printf("PASS abi_guards=4 filename=1 nul=1 bytes=67108865 raw_path=1 read_only_input=1 canaries=1 replacement=1 empty=1 closed_stdout=1 signal_unchanged=1\n")>0);
    return 0;
}
