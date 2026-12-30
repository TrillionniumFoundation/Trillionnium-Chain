/* Same action oracle on the retained x86-64 entry and new AArch64 entry.
 * Pure frame data only: no directory, process, or privileged operation.
 */
#include <assert.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef STEP
#define STEP trnm_worker_task_directory_aarch64_step_v1
#endif
extern uint32_t STEP(const uint8_t *, size_t, uint8_t *, size_t, uint8_t *, size_t);
enum { HEADER=64, OUTPUT=80, GUARD=16, WINDOW=1048576 };
static uint64_t cases;
static void set(uint8_t *p,size_t at,size_t width,uint64_t value) {
    for(size_t n=0;n<width;++n)p[at+n]=(uint8_t)(value>>(8*n));
}
static void header(uint8_t *p,uint32_t phase,uint64_t fd,uint64_t capacity) {
    memset(p,0,HEADER);memcpy(p,"NDN1",4);
    set(p,4,4,phase);set(p,8,8,fd);set(p,16,8,capacity);
}
static void check(const char *label,uint8_t *owner,size_t allocated,size_t size,size_t outcap,
                  uint32_t wanted,const uint64_t *action) {
    uint8_t out[GUARD+OUTPUT+GUARD],scratch=0x93;
    uint8_t *before=malloc(allocated);assert(before);memcpy(before,owner,allocated);
    memset(out,0xa7,sizeof(out));
    uint32_t actual=STEP(owner+GUARD,size,out+GUARD,outcap,&scratch,0);
    if(actual!=wanted)fprintf(stderr,"case=%" PRIu64 " label=%s size=%zu got=%" PRIu32 " want=%" PRIu32 "\n",
                             cases,label,size,actual,wanted);
    assert(actual==wanted&&memcmp(before,owner,allocated)==0&&scratch==0x93);
    for(size_t n=0;n<GUARD;++n)assert(out[n]==0xa7&&out[GUARD+OUTPUT+n]==0xa7);
    if(actual==0){assert(action);assert(memcmp(out+GUARD,action,OUTPUT)==0);}
    else for(size_t n=GUARD;n<GUARD+OUTPUT;++n)assert(out[n]==0xa7);
    printf("{\"case\":%" PRIu64 ",\"label\":\"%s\",\"frame_bytes\":%zu,\"output_bytes\":%zu,\"return\":%" PRIu32 ",\"words\":[",
           cases,label,size,outcap,actual);
    for(size_t n=0;n<10;++n) {
        uint64_t value=0;for(size_t j=0;j<8;++j)value|=(uint64_t)out[GUARD+n*8+j]<<(8*j);
        printf("%s%" PRIu64,n?",":"",value);
    }
    puts("]}");fflush(stdout);++cases;free(before);
}
static uint8_t *frame(size_t size,size_t *allocated) {
    *allocated=GUARD+size+1+GUARD;uint8_t *p=malloc(*allocated);assert(p);
    memset(p,0xa7,*allocated);memset(p+GUARD,0,size+1);return p;
}
static void capacity_cases(void) {
    const size_t sizes[]={32767,32768,32769,WINDOW-64,WINDOW-1,WINDOW,WINDOW+1};
    for(size_t n=0;n<sizeof(sizes)/sizeof(sizes[0]);++n) {
        size_t cap=sizes[n],size=HEADER+cap,allocated;
        uint8_t *owner=frame(size,&allocated),*f=owner+GUARD;
        header(f,3,17,cap);int valid=cap>=32768&&cap<=WINDOW;
        uint64_t read_action[10]={3,217,0,4,17,cap,0,0,0,0};
        check("capacity-exact",owner,allocated,size,80,valid?0:UINT32_MAX,valid?read_action:NULL);
        check("capacity-output-zero",owner,allocated,size,0,valid?UINT32_MAX-1:UINT32_MAX,NULL);
        check("capacity-output-short",owner,allocated,size,79,valid?UINT32_MAX-1:UINT32_MAX,NULL);
        check("capacity-frame-before",owner,allocated,size-1,80,UINT32_MAX,NULL);
        check("capacity-frame-after",owner,allocated,size+1,80,UINT32_MAX,NULL);
        if(valid) {
            size_t at=cap-24;uint8_t *record=f+HEADER+at;
            memset(record,0xcc,24);set(record,0,8,1);set(record,16,2,24);
            record[18]=0;record[19]='x';record[20]=0;
            set(f,24,8,at);set(f,32,8,cap);
            uint64_t name[10]={0,0,0,0,17,cap,cap,cap,at+19,1};
            check("last-record-at-complete-capacity",owner,allocated,size,80,0,name);
            header(f,4,17,cap);set(f,40,8,(uint64_t)-4);
            const uint64_t interrupted[10]={0,0,4,0,UINT64_MAX,0,0,0,0,0};
            check("capacity-read-errno",owner,allocated,size,80,0,interrupted);
            set(f,40,8,(uint64_t)-2);
            const uint64_t eos[10]={0,0,UINT64_C(4294967299),0,UINT64_MAX,0,0,0,0,0};
            check("capacity-read-not-found",owner,allocated,size,80,0,eos);
            set(f,40,8,cap+1);
            check("capacity-read-overflow",owner,allocated,size,80,UINT32_MAX,NULL);
        }
        free(owner);
    }
}
static void path_cases(void) {
    const size_t payloads[]={0,1,2,63,64,65,WINDOW-1,WINDOW,WINDOW+1,WINDOW+2,
                             2*WINDOW-1,2*WINDOW,2*WINDOW+1,3*WINDOW+7};
    const uint64_t opened[10]={1,257,0,1,UINT64_MAX,0,0,0,591872,(uint64_t)-100};
    const uint64_t empty[10]={0,0,2,0,UINT64_MAX,0,0,0,0,0};
    const uint64_t nul[10]={0,0,UINT64_C(4294967298),0,UINT64_MAX,0,0,0,0,0};
    for(size_t n=0;n<sizeof(payloads)/sizeof(payloads[0]);++n) {
        size_t payload=payloads[n],size=HEADER+payload,allocated;
        uint8_t *owner=frame(size,&allocated),*f=owner+GUARD;
        header(f,0,UINT64_MAX,0);memset(f+HEADER,'q',payload);
        if(payload)f[size-1]=0;
        const uint64_t *want=payload==1?empty:opened;
        check("path-complete",owner,allocated,size,80,payload?0:UINT32_MAX,payload?want:NULL);
        check("path-short-output",owner,allocated,size,79,payload?UINT32_MAX-1:UINT32_MAX,NULL);
        if(payload) {
            f[size-1]='q';
            check("path-missing-terminator",owner,allocated,size,80,UINT32_MAX,NULL);
            if(payload>1) {
                f[HEADER]=0;
                check("terminator-refusal-before-interior-nul",owner,allocated,size,0,UINT32_MAX,NULL);
                f[size-1]=0;
                check("path-first-interior-nul",owner,allocated,size,80,0,nul);
                f[HEADER]='q';
                const size_t locations[]={WINDOW-1,WINDOW,WINDOW+1,2*WINDOW-1,2*WINDOW,2*WINDOW+1};
                for(size_t j=0;j<sizeof(locations)/sizeof(locations[0]);++j) {
                    size_t at=locations[j];
                    if(at<payload-1) {
                        f[HEADER+at]=0;
                        check("path-window-boundary-interior-nul",owner,allocated,size,80,0,nul);
                        f[HEADER+at]='q';
                    }
                }
                f[size-2]=0;
                check("path-last-interior-nul",owner,allocated,size,80,0,nul);
                f[size-2]='q';
            }
        }
        free(owner);
    }
    size_t allocated,size=HEADER+WINDOW+2;uint8_t *owner=frame(size,&allocated),*f=owner+GUARD;
    header(f,0,UINT64_MAX,0);memset(f+HEADER,'q',size-HEADER);f[size-1]=0;
    for(size_t at=16;at<=56;at+=8) {
        set(f,at,8,1);check("stream-header-refusal",owner,allocated,size,80,UINT32_MAX,NULL);set(f,at,8,0);
    }
    set(f,8,8,0);check("stream-fd-refusal",owner,allocated,size,80,UINT32_MAX,NULL);set(f,8,8,UINT64_MAX);
    f[0]^=1;check("stream-magic-refusal",owner,allocated,size,80,UINT32_MAX,NULL);f[0]^=1;
    free(owner);
}
int main(void) {
    capacity_cases();path_cases();
    printf("{\"status\":\"PASS\",\"capacity_and_path_cases\":%" PRIu64 ",\"maximum_directory_payload\":1048576,"
           "\"header_bytes\":64,\"path_total_bounded\":false}\n",cases);
    return 0;
}
