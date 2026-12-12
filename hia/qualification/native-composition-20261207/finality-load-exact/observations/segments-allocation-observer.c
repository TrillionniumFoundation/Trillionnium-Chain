/* Qualification-only allocation census. No control-guard behavior is implemented
 * here: the original emitted f0 symbol performs every operation. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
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
int main(int argc,char **argv) {
    if (argc!=4) return 2;
    FILE *input=fopen(argv[2],"rb");
    if (!input || fseek(input,0,SEEK_END)!=0) return 3;
    long end=ftell(input);
    if (end<0 || end>2097152 || fseek(input,0,SEEK_SET)!=0) return 3;
    size_t n=(size_t)end;
    char *tail=NULL;
    errno=0;
    unsigned long long parsed=strtoull(argv[3],&tail,10);
    if (errno || !tail || *tail || parsed>128) return 3;
    fail_at=(uint64_t)parsed;
    size_t an=n/3, bn=n/3, cn=n-an-bn;
    unsigned char *a=malloc(an?an:1), *b=malloc(bn?bn:1), *c=malloc(cn?cn:1);
    if (!a || !b || !c || fread(a,1,an,input)!=an || fread(b,1,bn,input)!=bn ||
        fread(c,1,cn,input)!=cn || fclose(input)!=0) return 4;
    void *library=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if (!library) { fputs(dlerror(),stderr); return 5; }
    void *symbol=dlsym(library,"f0");
    if (!symbol) return 5;
    typedef uint64_t (*entry)(void *,size_t,void *,size_t,void *,size_t);
    entry function;
    memcpy(&function,&symbol,sizeof(function));
    active=1;
    uint64_t result=function(a,an,b,bn,c,cn);
    active=0;
    word(result);word(calls);word(denied);word(live);
    if (fwrite(a,1,an,stdout)!=an || fwrite(b,1,bn,stdout)!=bn || fwrite(c,1,cn,stdout)!=cn) return 8;
    free(a);free(b);free(c);dlclose(library);
    return fflush(stdout)==0?0:8;
}
