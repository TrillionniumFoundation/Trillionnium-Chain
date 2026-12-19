/* Qualification-only allocation and real-FD census for the public file wrapper.
 * No file/JSON/cryptographic acceptance logic is implemented by this observer. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern void *__libc_calloc(size_t, size_t);
extern void __libc_free(void *);
static int active;
static uint64_t calls, denied, live, fail_at;
static void *owned[64];
void *calloc(size_t n, size_t size) {
    if (active) {
        calls++;
        if (calls == fail_at) { denied++; return NULL; }
    }
    void *p = __libc_calloc(n, size);
    if (active && p) {
        size_t i;
        for (i=0; i<64; i++) if (!owned[i]) { owned[i]=p; live++; break; }
        if (i==64) abort();
    }
    return p;
}
void free(void *p) {
    if (active && p) {
        size_t i;
        for (i=0; i<64; i++) if (owned[i]==p) { owned[i]=NULL; live--; break; }
        if (i==64) abort();
    }
    __libc_free(p);
}
static void word(uint64_t value) {
    unsigned char bytes[8];
    for (size_t i=0; i<8; i++) bytes[i]=(unsigned char)(value>>(8*i));
    if (fwrite(bytes,1,8,stdout)!=8) exit(8);
}
static uint64_t descriptors(void) {
    uint64_t count=0;
    for (int fd=0; fd<1024; fd++) {
        errno=0;
        if (fcntl(fd,F_GETFD)!=-1 || errno!=EBADF) count++;
    }
    return count;
}
int main(int argc,char **argv) {
    if (argc!=5) return 2;
    FILE *input=fopen(argv[2],"rb");
    if (!input || fseek(input,0,SEEK_END)!=0) return 3;
    long end=ftell(input);
    if (end<0 || end>1024*1024 || fseek(input,0,SEEK_SET)!=0) return 3;
    size_t n=(size_t)end;
    char *tail=NULL;
    errno=0;
    unsigned long long parsed=strtoull(argv[3],&tail,10);
    if (errno || !tail || *tail || parsed>1024*1024) return 3;
    size_t output_size=(size_t)parsed;
    errno=0; parsed=strtoull(argv[4],&tail,10);
    if (errno || !tail || *tail || parsed>128) return 3;
    fail_at=(uint64_t)parsed;
    unsigned char *source=malloc(n?n:1), *output=malloc(output_size?output_size:1);
    if (!source || !output || fread(source,1,n,input)!=n || fclose(input)!=0) return 4;
    memset(output,0xa5,output_size);
    void *library=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if (!library) { fputs(dlerror(),stderr); return 5; }
    void *symbol=dlsym(library,"trnm_release_finality_files_v1");
    if (!symbol) return 5;
    typedef uint64_t (*entry)(void *,size_t,void *,size_t);
    entry function;
    memcpy(&function,&symbol,sizeof(function));
    uint64_t fds_before=descriptors();
    active=1;
    uint64_t result=function(source,n,output,output_size);
    active=0;
    uint64_t fds_after=descriptors();
    word(result);word(calls);word(denied);word(live);word(fds_before);word(fds_after);
    if (fwrite(output,1,output_size,stdout)!=output_size) return 8;
    if (fwrite(source,1,n,stdout)!=n) return 8;
    free(source);free(output);dlclose(library);
    return fflush(stdout)==0?0:8;
}
