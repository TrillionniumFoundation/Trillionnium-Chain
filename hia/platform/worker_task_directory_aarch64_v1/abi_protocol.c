/* Exact transport-protocol refusals using a private four-loan fixture.
 * This is ABI glue evidence, not execution of the emitted HIA object.
 */
#include <assert.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
extern uint32_t trnm_worker_task_directory_aarch64_step_v1(
    const uint8_t *,size_t,uint8_t *,size_t,uint8_t *,size_t);
static const size_t WINDOW=1048576;
static unsigned mode,calls,checks;
static const uint8_t *origin;
static size_t extent;
static uint64_t word(const uint8_t *p,size_t at) {
    uint64_t v=0;for(unsigned n=0;n<8;++n)v|=(uint64_t)p[at+n]<<(n*8);return v;
}
static void set(uint8_t *p,size_t at,uint64_t v) {
    for(unsigned n=0;n<8;++n)p[at+n]=(uint8_t)(v>>(n*8));
}
static uint64_t request(uint8_t *o,uint64_t stage,uint64_t at,uint64_t length,uint64_t cursor) {
    memset(o,0,80);set(o,0,UINT64_C(1413760817));set(o,8,stage);set(o,16,at);
    set(o,24,length);set(o,32,cursor);return 1;
}
uint64_t trnm_worker_task_directory_aarch64_borrowed_v1(
    const uint8_t *h,size_t hn,const uint8_t *p,size_t pn,uint8_t *o,size_t on,uint8_t *s,size_t sn) {
    (void)s;assert(h&&hn==96&&o&&on==80&&sn==0&&pn<=WINDOW);assert(++calls<=4);
    assert(word(h,64)==extent);
    if(word(h,72)==0){assert(p==origin+64&&pn==WINDOW);}
    switch(mode) {
    case 0:memset(o,0,80);return 0;
    case 1:memset(o,0,80);return UINT64_C(1)<<32;
    case 2:return (UINT64_C(7)<<32)|1;
    case 3:return 2;
    case 4:return UINT32_MAX;
    case 5:return UINT32_MAX-1;
    case 6:request(o,1,extent-1,1,0);set(o,0,0);return 1;
    case 7:return request(o,1,extent-1,WINDOW+1,0);
    case 8:return request(o,1,63,1,0);
    case 9:return request(o,1,extent,1,0);
    case 10:return request(o,3,extent-1,1,0);
    case 11:return request(o,1,extent-1,0,0);
    case 12:return request(o,1,extent-1,1,1);
    case 13:return request(o,1,extent-2,1,0);
    case 14:return request(o,2,64,WINDOW,0);
    case 15:
        if(calls==1)return request(o,1,extent-1,1,0);
        if(calls==2)return request(o,2,64,WINDOW,0);
        return request(o,2,64,WINDOW,0);
    case 16:request(o,1,extent-1,1,0);set(o,72,1);return 1;
    case 17:
        if(calls==1)return request(o,1,extent-1,1,0);
        return request(o,1,extent-1,1,0);
    case 18:
        if(calls==1)return request(o,1,extent-1,1,0);
        if(calls==2){assert(p==origin+extent-1&&pn==1);return request(o,2,64,WINDOW,0);}
        if(calls==3){assert(p==origin+64&&pn==WINDOW);return request(o,2,64+WINDOW,1,WINDOW);}
        assert(p==origin+64+WINDOW&&pn==1);memset(o,0,80);return 0;
    default:abort();
    }
}
static void run_protocol(unsigned test,uint32_t want) {
    uint8_t out[112];memset(out,0xa7,sizeof(out));calls=0;mode=test;uint8_t scratch=0x93;
    uint32_t rc=trnm_worker_task_directory_aarch64_step_v1(origin,extent,out+16,80,&scratch,0);
    assert(rc==want&&scratch==0x93);
    for(size_t n=0;n<16;++n)assert(out[n]==0xa7&&out[96+n]==0xa7);
    for(size_t n=16;n<96;++n)assert(out[n]==(want==0?0:0xa7));
    assert(calls>0);++checks;
}
static void refuse(const uint8_t *p,size_t pn,uint8_t *o,size_t on,uint8_t *s,size_t sn) {
    calls=0;mode=0;
    assert(trnm_worker_task_directory_aarch64_step_v1(p,pn,o,on,s,sn)==UINT32_MAX);
    assert(calls==0);++checks;
}
int main(void) {
    extent=64+WINDOW+2;uint8_t *memory=malloc(extent);assert(memory);memset(memory,'q',extent);
    origin=memory;
    for(unsigned n=0;n<=18;++n)run_protocol(n,n==0||n==18?0:n==5?UINT32_MAX-1:UINT32_MAX);
    uint8_t output[96],scratch[16];
    refuse(NULL,extent,output,80,scratch,0);
    refuse((const uint8_t *)(uintptr_t)(UINTPTR_MAX-7),16,output,80,scratch,0);
    refuse(memory,extent,NULL,80,scratch,0);
    refuse(memory,extent,(uint8_t *)(uintptr_t)(UINTPTR_MAX-7),16,scratch,0);
    refuse(memory,extent,output,80,NULL,1);
    refuse(memory,extent,output,80,(uint8_t *)(uintptr_t)(UINTPTR_MAX-7),16);
    refuse(memory,extent,memory+8,80,scratch,0);
    refuse(memory,extent,output,80,memory+8,1);
    refuse(memory,extent,output,80,output+8,1);
    assert(checks==28);free(memory);
    printf("{\"status\":\"PASS\",\"protocol_cases\":28,\"real_hia_executed\":false}\n");return 0;
}
