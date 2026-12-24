#include "worker_journal_replace_v2.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <unistd.h>

static const unsigned char empty_hash[32] = {
    0xe3,0xb0,0xc4,0x42,0x98,0xfc,0x1c,0x14,0x9a,0xfb,0xf4,0xc8,0x99,0x6f,0xb9,0x24,
    0x27,0xae,0x41,0xe4,0x64,0x9b,0x93,0x4c,0xa4,0x95,0x99,0x1b,0x78,0x52,0xb8,0x55
};
static uint64_t word(const unsigned char *p) {
    uint64_t v;
    memcpy(&v,p,8);
    return v;
}
static int write_bytes(const unsigned char *bytes, size_t n) {
    FILE *f=fopen("journal","wb");
    if(!f) return 1;
    int failed=fwrite(bytes,1,n,f)!=n;
    if(fclose(f)) failed=1;
    return failed;
}
int main(void) {
    unsigned char request[16]={'W','J','I','N','G','E','0','1',0,0,0,0,0,0,0,0};
    unsigned char expected[32],result[97];
    const unsigned char path[]="journal";
    memcpy(expected,empty_hash,32);
    for(unsigned call=0;call<5;call++) {
        trnm_worker_journal_replace_utf8_owner_v2 *owner=NULL;
        memset(result,0xa7,sizeof result);
        expected[0]=(unsigned char)(empty_hash[0]^(call==1));
        request[0]=(unsigned char)(call==3?'X':'W');
        uint64_t status=trnm_worker_journal_replace_v2(path,sizeof(path)-1,request,sizeof request,expected,result,&owner);
        uint64_t wanted=call==1?(((uint64_t)3<<32)|15):call==3?(((uint64_t)4<<32)|1):0;
        if(status!=wanted || owner || word(result)!=UINT64_C(0x00324c50524a5754)) return 10+(int)call;
        for(unsigned i=80;i<sizeof result;i++) if(result[i]!=0xa7) return 30+(int)call;
        if(call!=3 && (word(result+40)!=(call==1?4u:6u) || memcmp(result+48,empty_hash,32))) return 40+(int)call;
        if(call==3 && word(result+40)!=1) return 50;
    }
    /* Two real failed reads retain distinct immutable allocations. A later
     * ordinary path replacement cannot change either borrowed byte view. */
    const unsigned char bad0[]={0x61,0xff,0x0a};
    const unsigned char bad1[]={0x62,0xe2,0x82,0x0a};
    trnm_worker_journal_replace_utf8_owner_v2 *owners[2]={NULL,NULL};
    const unsigned char *views[2]={NULL,NULL};
    uint64_t lengths[2]={0,0};
    const unsigned char *bad[2]={bad0,bad1};
    size_t sizes[2]={sizeof bad0,sizeof bad1};
    memcpy(expected,empty_hash,32);
    request[0]='W';
    for(unsigned i=0;i<2;i++) {
        if(write_bytes(bad[i],sizes[i])) return 60;
        unsigned char original_request[16],original_expected[32];
        memcpy(original_request,request,sizeof request);
        memcpy(original_expected,expected,sizeof expected);
        uint64_t status=trnm_worker_journal_replace_v2(path,sizeof(path)-1,request,sizeof request,expected,result,&owners[i]);
        if(status!=(UINT64_C(6)<<32) || !owners[i] || word(result+40)!=3) return 61;
        if(memcmp(original_request,request,sizeof request) || memcmp(original_expected,expected,sizeof expected)) return 62;
        if(trnm_worker_journal_replace_utf8_view_v2(owners[i],&views[i],&lengths[i])) return 63;
        trnm_worker_journal_replace_utf8_context_v2_data context;
        if(trnm_worker_journal_replace_utf8_context_v2(owners[i],&context)) return 64;
        if(lengths[i]!=sizes[i] || memcmp(views[i],bad[i],sizes[i]) || context.raw_bytes!=sizes[i]
           || context.raw_bytes!=word(result+16) || context.valid_up_to!=word(result+24)
           || context.error_len!=word(result+32) || context.valid_up_to!=1
           || context.error_len!=(i?2u:1u) || !context.read_calls
           || context.metadata_length!=sizes[i] || context.allocation_bytes<4096+sizes[i]) return 65;
        int lock=open(".journal.snapshot.lock",O_RDWR);
        if(lock<0) return 66;
        if(flock(lock,LOCK_EX|LOCK_NB)) return 67;
        if(close(lock)) return 68;
    }
    if(owners[0]==owners[1] || views[0]==views[1]) return 69;
    const unsigned char changed[]="replacement after both returns\n";
    if(write_bytes(changed,sizeof(changed)-1)) return 70;
    for(unsigned i=0;i<2;i++) if(lengths[i]!=sizes[i] || memcmp(views[i],bad[i],sizes[i])) return 71;
    for(unsigned i=0;i<2;i++) if(trnm_worker_journal_replace_utf8_release_v2(owners[1-i])) return 72;
    if(puts("5 ordinary CAS calls and 2 genuine UTF-8 owners PASS")<0) return 73;
    return 0;
}
