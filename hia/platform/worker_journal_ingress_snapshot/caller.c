/* Ordinary C11/C++17 public consumer of the freshly built snapshot product. */
#define _POSIX_C_SOURCE 200809L
#include "worker_journal_ingress_snapshot.h"
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <unistd.h>

static uint64_t calls;
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"snapshot consumer line %d\n",__LINE__); exit(1); } } while (0)
#define CALL(x) do { ++calls; CHECK((x)==0); } while (0)
static uint64_t word(const void *p) { uint64_t value; memcpy(&value,p,8); return value; }
static uint64_t checksum(const uint8_t *p,uint64_t n) {
    uint64_t result=UINT64_C(1469598103934665603);
    for (uint64_t i=0;i<n;i++) result=(result^p[i])*UINT64_C(1099511628211);
    return result;
}
static uint8_t *read_expected(const char *path,size_t *length) {
    FILE *f=fopen(path,"rb"); CHECK(f!=NULL); CHECK(fseek(f,0,SEEK_END)==0);
    long size=ftell(f); CHECK(size>=0); CHECK(fseek(f,0,SEEK_SET)==0);
    *length=(size_t)size; uint8_t *raw=(uint8_t *)malloc(*length+1); CHECK(raw!=NULL);
    CHECK(fread(raw,1,*length,f)==*length); CHECK(fclose(f)==0); return raw;
}
static void readonly_mapping(const uint8_t *blob,uint64_t length) {
    FILE *maps=fopen("/proc/self/maps","r"); CHECK(maps!=NULL);
    char line[1024],permissions[5]; unsigned long long begin,end; int found=0;
    while (fgets(line,sizeof(line),maps)) {
        if (sscanf(line,"%llx-%llx %4s",&begin,&end,permissions)==3
            && (uintptr_t)blob>=begin && (uintptr_t)blob+length<=end) {
            CHECK(permissions[0]=='r' && permissions[1]=='-' && permissions[2]=='-');
            found=1; break;
        }
    }
    CHECK(fclose(maps)==0 && found);
}
int main(int argc,char **argv) {
    CHECK(argc==3);
    size_t expected_bytes=0;
    uint8_t *expected=read_expected(argv[2],&expected_bytes);
    CHECK(expected_bytes>=40 && word(expected+32)==2);
    size_t path_bytes=strlen(argv[1]);
    uint8_t *path=(uint8_t *)malloc(path_bytes+1); CHECK(path!=NULL);
    memcpy(path,argv[1],path_bytes+1);
    trnm_worker_journal_ingress_snapshot_owner *owner=NULL;
    trnm_worker_journal_typed_read_error error;
    CALL(trnm_worker_journal_ingress_snapshot_read_v1(path,path_bytes,&owner,&error));
    CHECK(owner!=NULL && error.magic==TRNM_JOURNAL_TYPED_ERROR_MAGIC && error.kind==2 && error.phase==0);
    memset(path,'?',path_bytes); free(path);
    uint8_t hash[49]; memset(hash,0xa7,sizeof(hash));
    CALL(trnm_worker_journal_ingress_snapshot_digest_v1(owner,hash));
    CHECK(memcmp(hash,expected,32)==0);
    for (size_t i=32;i<sizeof(hash);i++) CHECK(hash[i]==0xa7);
    const uint8_t *blob=NULL; uint64_t length=0;
    trnm_worker_journal_typed_read_snapshot metadata;
    CALL(trnm_worker_journal_ingress_snapshot_view_v1(owner,&blob,&length));
    CALL(trnm_worker_journal_ingress_snapshot_metadata_v1(owner,&metadata));
    CHECK(blob==(const uint8_t *)owner && metadata.blob_bytes==length && metadata.kind==2);
    CHECK(metadata.record_count==2 && metadata.read_only==1 && metadata.allocation_bytes>=length+40);
    CHECK(memcmp(blob,&metadata,160)==0);
    readonly_mapping(blob,metadata.allocation_bytes);
    uint64_t before=checksum(blob,length),cursor=40;
    for (uint64_t i=0;i<metadata.record_count;i++) {
        trnm_worker_journal_typed_read_record record;
        CALL(trnm_worker_journal_ingress_snapshot_record_v1(owner,i,&record));
        CHECK(cursor+8<=expected_bytes); uint64_t size=word(expected+cursor); cursor+=8;
        CHECK(cursor+size<=expected_bytes && record.encoded_length==256+size);
        CHECK(memcmp(record.encoded,"WJINGD01",8)==0 && word(record.encoded+40)==0);
        CHECK(word(record.encoded+96)==256 && word(record.encoded+104)==size && word(record.encoded+112)==1);
        CHECK(memcmp(record.encoded+256,expected+cursor,(size_t)size)==0);
        CHECK(record.physical_line==i+2); cursor+=size;
    }
    CHECK(cursor==expected_bytes);
    trnm_worker_journal_typed_read_record absent,absent_before;
    memset(&absent,0xa7,sizeof(absent)); absent_before=absent; ++calls;
    CHECK(trnm_worker_journal_ingress_snapshot_record_v1(owner,2,&absent)==(UINT64_C(4)<<32|3));
    CHECK(memcmp(&absent,&absent_before,sizeof(absent))==0);
    int fd=open(argv[1],O_WRONLY); CHECK(fd>=0);
    CHECK(flock(fd,LOCK_EX|LOCK_NB)==0 && ftruncate(fd,0)==0);
    CHECK(write(fd,"{}\n",3)==3 && close(fd)==0);
    trnm_worker_journal_ingress_snapshot_owner *unchanged=owner; ++calls;
    uint64_t status=trnm_worker_journal_ingress_snapshot_read_v1((const uint8_t *)argv[1],strlen(argv[1]),&unchanged,&error);
    CHECK(status>>32==9 && unchanged==owner && error.phase==2);
    CHECK(unlink(argv[1])==0);
    uint8_t after[32]; CALL(trnm_worker_journal_ingress_snapshot_digest_v1(owner,after));
    CHECK(memcmp(after,expected,32)==0 && checksum(blob,length)==before);
    CALL(trnm_worker_journal_ingress_snapshot_release_v1(owner));
    CHECK(memcmp(after,expected,32)==0 && memcmp(hash,expected,32)==0);
    free(expected);
    printf("{\"status\":\"PASS\",\"ordinary_public_calls\":%" PRIu64 ",\"complete_records\":2}\n",calls);
    return 0;
}
