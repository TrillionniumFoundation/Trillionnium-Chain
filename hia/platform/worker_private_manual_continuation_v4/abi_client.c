#include "worker_private_manual_continuation_v4.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void require(int ok) { if (!ok) abort(); }
static void put64(uint8_t *p,uint64_t x) { memcpy(p,&x,8); }
int main(int argc,char **argv) {
    require(argc==2);
    trnm_worker_private_owner_v1 *context=trnm_worker_private_owner_context_v1();
    trnm_worker_private_manual_pending_v4 *token=NULL;
    trnm_worker_private_manual_view_result_v4 view;
    trnm_worker_private_manual_release_v4 released;
    int64_t unmapped=123;
    unsigned controls=0;
    const uint64_t refused=UINT64_C(0x400000003);
    const uint8_t *path=(const uint8_t *)argv[1];
    const uint8_t line[]={123,125};
    require(trnm_worker_private_raw_prepare_v4(NULL,path,strlen(argv[1]),line,2,&token)==refused && token==NULL);controls++;
    require(trnm_worker_private_raw_prepare_v4(context,path,strlen(argv[1]),line,2,NULL)==refused);controls++;
    require(trnm_worker_private_raw_prepare_v4(context,path,strlen(argv[1]),line,2,&token)==0 && token!=NULL);controls++;
    require(trnm_worker_private_manual_view_v4(token,&view)==0 && view.words[2]==2 && view.words[8]==1 && view.words[5]==0 && view.words[9]==0);controls++;
    require(trnm_worker_private_manual_view_v4(token,NULL)==refused);controls++;
    require(trnm_worker_private_manual_view_v4(token,(trnm_worker_private_manual_view_result_v4 *)token)==refused);controls++;
    require(trnm_worker_private_typed_resume_v4(token,0,0)==refused);controls++;
    require(trnm_worker_private_manual_destroy_v4(token,&unmapped)==refused && unmapped==123);controls++;
    require(trnm_worker_private_manual_release_resources_v4(token,NULL)==refused);controls++;
    require(trnm_worker_private_manual_release_resources_v4(token,&released)==0 && released.words[2]==2 && released.words[8]==0);controls++;
    memset(&view,0xa7,sizeof(view));
    require(trnm_worker_private_manual_view_v4(token,&view)==refused && view.words[0]==UINT64_C(0xa7a7a7a7a7a7a7a7));controls++;
    memset(&released,0xa7,sizeof(released));
    require(trnm_worker_private_manual_release_resources_v4(token,&released)==refused && released.words[0]==UINT64_C(0xa7a7a7a7a7a7a7a7));controls++;
    require(trnm_worker_private_manual_destroy_v4(token,&unmapped)==0 && unmapped==0);controls++;
    token=NULL;
    const uint8_t invalid[]={10};
    require(trnm_worker_private_raw_prepare_v4(context,path,strlen(argv[1]),invalid,1,&token)==0);controls++;
    require(trnm_worker_private_manual_view_v4(token,&view)==0 && view.words[2]==1 && view.words[3]==UINT64_C(0x300000001));controls++;
    require(trnm_worker_private_manual_acquire_v4(token)==refused);controls++;
    require(trnm_worker_private_manual_release_resources_v4(token,&released)==0 && trnm_worker_private_manual_destroy_v4(token,&unmapped)==0);controls++;
    token=NULL;
    uint8_t request[48]={0};memcpy(request,"WPMREQ01",8);put64(request+8,17);
    require(trnm_worker_private_typed_prepare_v4(context,path,strlen(argv[1]),request,sizeof(request),&token)==0);controls++;
    require(trnm_worker_private_manual_view_v4(token,&view)==0 && view.words[2]==3 && view.words[8]==2 && view.words[9]==0 && view.words[10]==1 && view.words[5]==0 && view.words[34]==3);controls++;
    require(trnm_worker_private_manual_acquire_v4(token)==refused);controls++;
    require(trnm_worker_private_manual_release_resources_v4(token,&released)==0 && released.words[2]==3);controls++;
    require(trnm_worker_private_manual_destroy_v4(token,&unmapped)==0 && unmapped==0);controls++;
    printf("{\"status\":\"PASS\",\"controls\":%u,\"rust_clock_called\":false,\"native_context_acquired\":false}\n",controls);
    return 0;
}
