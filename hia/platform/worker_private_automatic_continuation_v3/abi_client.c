#define _POSIX_C_SOURCE 200809L
#include "worker_private_automatic_continuation_v3.h"
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <errno.h>

static unsigned controls;
static void require(int ok, const char *why) {
    if (!ok) { fprintf(stderr, "%s\n", why); exit(1); }
    controls++;
}
static void put(uint8_t *p, uint64_t v) { memcpy(p, &v, 8); }
int main(int argc, char **argv) {
    require(argc == 2, "task-owned journal path required");
    controls = 0;
    trnm_worker_private_owner_v1 *owner = trnm_worker_private_owner_context_v1();
    const uint8_t *path = (const uint8_t *)argv[1];
    size_t path_bytes = strlen(argv[1]);
    uint8_t request[177] = {0};
    memcpy(request, "WARPQ001", 8); put(request+8, 9000); put(request+16, 1);
    put(request+24, 64); put(request+32, 64); request[48]='w';
    memset(request+49, '1', 64); memset(request+113, '2', 64);
    trnm_worker_private_automatic_token_v3 *token = NULL;
    uint64_t bad = (UINT64_C(4)<<32)|3;
    require(trnm_worker_private_automatic_prepare_v3(NULL,path,path_bytes,request,sizeof(request),&token)==bad && token==NULL,"bad context changed output");
    require(trnm_worker_private_automatic_prepare_v3(owner,path,path_bytes,request,sizeof(request),NULL)==bad,"null output admitted");
    require(trnm_worker_private_automatic_prepare_v3(owner,path,path_bytes,request,8,&token)==0 && token!=NULL,"invalid frame did not publish its actual request error");
    trnm_worker_private_automatic_view_v3_data view, after;
    require(trnm_worker_private_automatic_view_v3(token,&view)==0 && view.words[2]==TRNM_WPAC_REQUEST_ERROR && view.words[5]==0,"wrong request-error custody phase");
    require(trnm_worker_private_automatic_resume_v3(token,0,0)==bad,"clock resume admitted before resources");
    require(trnm_worker_private_automatic_acquire_v3(token)==bad,"acquire admitted request failure");
    require(trnm_worker_private_automatic_view_v3(token,(trnm_worker_private_automatic_view_v3_data *)(void *)token)==bad,"view overwrote own frame");
    require(trnm_worker_private_automatic_release_v3(token,NULL)==bad,"null release output consumed token");
    require(trnm_worker_private_automatic_view_v3(token,&after)==0 && memcmp(&view,&after,sizeof(view))==0,"early refusal changed live token");
    trnm_worker_private_automatic_release_v3_data release;
    require(trnm_worker_private_automatic_release_v3(token,&release)==0 && release.previous_phase==TRNM_WPAC_REQUEST_ERROR && release.context_before_close==0,"request-error release failed");
    token=NULL;
    require(trnm_worker_private_automatic_prepare_v3(owner,path,path_bytes,request,sizeof(request),&token)==0 && token!=NULL,"valid prepare failed");
    require(trnm_worker_private_automatic_view_v3(token,&view)==0 && view.words[2]==TRNM_WPAC_NEEDS_RESOURCES && view.words[5]==0 && (int64_t)view.words[4]==-1,"prepare acquired resources before Rust guard");
    require(trnm_worker_private_automatic_resume_v3(token,0,0)==bad,"clock admitted before acquire");
    require(trnm_worker_private_automatic_release_v3(token,&release)==0 && release.previous_phase==TRNM_WPAC_NEEDS_RESOURCES && release.context_before_close==0,"prepared release failed");
    struct stat metadata;
    require(lstat(argv[1],&metadata)==-1 && errno==ENOENT,"prepare opened/appended a journal");
    printf("{\"status\":\"PASS\",\"controls\":%u,\"rust_clock_called\":false,\"native_context_acquired\":false}\n", controls);
    return 0;
}
