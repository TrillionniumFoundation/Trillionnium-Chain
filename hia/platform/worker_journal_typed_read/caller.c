/* Ordinary public ABI consumer. Only freshly built, trusted owner products,
 * live owned buffers and original-observed expected values are used. */
#include "worker_journal_typed_read.h"
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <unistd.h>
static uint64_t calls;
#define CHECK(x) do { if (!(x)) { fprintf(stderr,"consumer check line %d\n",__LINE__); exit(1); } } while (0)
#define CALL(x) do { ++calls; CHECK((x)==0); } while (0)
static uint64_t word(const void *data) { uint64_t value; memcpy(&value,data,8); return value; }
static void put(uint8_t *out,uint64_t value) { memcpy(out,&value,8); }
static uint64_t sum(const uint8_t *data,uint64_t length) {
    uint64_t value=UINT64_C(1469598103934665603);
    for (uint64_t i=0;i<length;i++) value=(value^data[i])*UINT64_C(1099511628211);
    return value;
}
static uint8_t *read_expected(const char *path,size_t *length) {
    FILE *f=fopen(path,"rb"); CHECK(f!=NULL); CHECK(fseek(f,0,SEEK_END)==0);
    long size=ftell(f); CHECK(size>=0); CHECK(fseek(f,0,SEEK_SET)==0);
    *length=(size_t)size; uint8_t *raw=(uint8_t *)malloc(*length+1); CHECK(raw!=NULL);
    CHECK(fread(raw,1,*length,f)==*length); CHECK(fclose(f)==0); return raw;
}
static void readonly_mapping(const uint8_t *blob) {
    FILE *maps=fopen("/proc/self/maps","r"); CHECK(maps!=NULL);
    char line[1024],perms[5]; unsigned long long begin,end; int found=0;
    while (fgets(line,sizeof(line),maps)) {
        if (sscanf(line,"%llx-%llx %4s",&begin,&end,perms)==3
            && (uintptr_t)blob>=begin && (uintptr_t)blob<end) {
            CHECK(perms[0]=='r' && perms[1]=='-' && perms[2]=='-'); found=1; break;
        }
    }
    CHECK(fclose(maps)==0 && found);
}
static void semantic_record(uint64_t kind,const trnm_worker_journal_typed_read_record *record,
                            const uint8_t *expected,uint64_t length) {
    const uint8_t *packet=record->encoded;
    CHECK(word(packet+8)==record->encoded_length && word(packet+40)==0);
    if (kind==2) {
        CHECK(memcmp(packet,"WJINGD01",8)==0 && word(packet+96)==256);
        CHECK(word(packet+104)==length && word(packet+112)==1 && record->encoded_length==256+length);
        CHECK(memcmp(packet+256,expected,(size_t)length)==0);
    } else {
        CHECK(memcmp(packet,"WJACKR01",8)==0 && record->encoded_length>=256);
        uint64_t cap=record->encoded_length; uint8_t *out=(uint8_t *)malloc((size_t)cap);
        CHECK(out!=NULL); memcpy(out,"WJACKO01",8); memcpy(out+8,packet+96,24);
        uint64_t at=32,flags=word(packet+120); CHECK((flags&1)!=0 && flags<32);
        for (uint64_t i=0;i<5;i++) {
            uint64_t present=(flags>>i)&1,offset=word(packet+128+16*i),size=word(packet+136+16*i);
            CHECK(at<cap); out[at++]=(uint8_t)present;
            if (present) {
                CHECK(offset+size<=word(packet+208) && at+8+size<=cap);
                put(out+at,size); at+=8; memcpy(out+at,packet+256+offset,(size_t)size); at+=size;
            } else CHECK(offset==0 && size==0);
        }
        CHECK(at==length && memcmp(out,expected,(size_t)length)==0); free(out);
    }
}
static uint64_t observe(trnm_worker_journal_typed_read_owner *owner,uint64_t kind,const char *expected_path) {
    trnm_worker_journal_typed_read_snapshot snapshot;
    const uint8_t *blob=NULL; uint64_t length=0;
    CALL(trnm_worker_journal_typed_read_snapshot_v1(owner,&snapshot));
    CALL(trnm_worker_journal_typed_read_view_v1(owner,&blob,&length));
    CHECK(blob==(const uint8_t *)owner && snapshot.magic==TRNM_JOURNAL_TYPED_BLOB_MAGIC);
    CHECK(snapshot.kind==kind && snapshot.record_count==2 && snapshot.blob_bytes==length);
    CHECK(snapshot.index_offset==160 && snapshot.index_stride==40 && snapshot.payload_offset==240);
    CHECK(snapshot.decoder_header_bytes==256 && snapshot.byte_limit==67108864 && snapshot.record_limit==100000);
    CHECK(snapshot.read_only==1 && snapshot.allocation_bytes>=length && snapshot.allocation_bytes%4096==0);
    CHECK(memcmp(blob,&snapshot,160)==0); readonly_mapping(blob);
    size_t expected_length=0; uint8_t *expected=read_expected(expected_path,&expected_length);
    CHECK(expected_length>=8 && word(expected)==snapshot.record_count);
    uint64_t at=8,previous=snapshot.payload_offset;
    for (uint64_t i=0;i<snapshot.record_count;i++) {
        trnm_worker_journal_typed_read_record record;
        CALL(trnm_worker_journal_typed_read_record_v1(owner,i,&record));
        CHECK(at+8<=expected_length); uint64_t n=word(expected+at); at+=8;
        CHECK(at+n<=expected_length && record.physical_line==i+2 && record.raw_length+2048>=record.encoded_length);
        uint64_t offset=(previous+7)&~UINT64_C(7);
        CHECK(record.encoded==blob+offset && offset+record.encoded_length<=length);
        for (uint64_t j=previous;j<offset;j++) CHECK(blob[j]==0);
        const uint8_t *index=blob+160+40*i;
        CHECK(word(index)==record.physical_line && word(index+8)==record.raw_offset);
        CHECK(word(index+16)==record.raw_length && word(index+24)==offset && word(index+32)==record.encoded_length);
        semantic_record(kind,&record,expected+at,n); at+=n; previous=offset+record.encoded_length;
    }
    CHECK(at==expected_length && previous==length); free(expected);
    trnm_worker_journal_typed_read_record untouched,before;
    memset(&untouched,0xa7,sizeof(untouched)); before=untouched; ++calls;
    CHECK(trnm_worker_journal_typed_read_record_v1(owner,snapshot.record_count,&untouched)==(UINT64_C(4)<<32|3));
    CHECK(memcmp(&untouched,&before,sizeof(before))==0);
    return sum(blob,length);
}
int main(int argc,char **argv) {
    CHECK(argc==5);
    size_t n=strlen(argv[1]); uint8_t *borrowed=(uint8_t *)malloc(n+1); CHECK(borrowed!=NULL);
    memcpy(borrowed,argv[1],n+1);
    trnm_worker_journal_typed_read_owner *ack=NULL,*ingress=NULL;
    trnm_worker_journal_typed_read_error error;
    CALL(trnm_worker_journal_typed_read_ack_v1(borrowed,(uint64_t)n,&ack,&error));
    CHECK(error.magic==TRNM_JOURNAL_TYPED_ERROR_MAGIC && error.kind==1 && error.phase==0);
    memset(borrowed,'?',n); free(borrowed);
    CALL(trnm_worker_journal_typed_read_ingress_v1((const uint8_t *)argv[2],(uint64_t)strlen(argv[2]),&ingress,&error));
    CHECK(error.kind==2 && error.phase==0);
    uint64_t ack_sum=observe(ack,1,argv[3]),ingress_sum=observe(ingress,2,argv[4]);
    /* The file lock/descriptor is already released while immutable views live. */
    int fd=open(argv[1],O_WRONLY); CHECK(fd>=0); CHECK(flock(fd,LOCK_EX|LOCK_NB)==0);
    CHECK(ftruncate(fd,0)==0 && write(fd,"{}\n",3)==3 && close(fd)==0);
    trnm_worker_journal_typed_read_owner *unchanged=ack; ++calls;
    uint64_t status=trnm_worker_journal_typed_read_ack_v1((const uint8_t *)argv[1],(uint64_t)strlen(argv[1]),&unchanged,&error);
    CHECK(status==(UINT64_C(9)<<32|40) && unchanged==ack && error.phase==2 && error.physical_line==1);
    CHECK(word(error.decoder_header+80)==0);
    const uint8_t *blob=NULL; uint64_t length=0;
    CALL(trnm_worker_journal_typed_read_view_v1(ack,&blob,&length)); CHECK(sum(blob,length)==ack_sum);
    CALL(trnm_worker_journal_typed_read_view_v1(ingress,&blob,&length)); CHECK(sum(blob,length)==ingress_sum);
    trnm_worker_journal_typed_read_error canary,before;
    memset(&canary,0xa7,sizeof(canary)); before=canary; ++calls;
    CHECK(trnm_worker_journal_typed_read_ack_v1((const uint8_t *)argv[1],(uint64_t)strlen(argv[1]),NULL,&canary)==(UINT64_C(4)<<32|1));
    CHECK(memcmp(&before,&canary,sizeof(before))==0);
    CALL(trnm_worker_journal_typed_read_release_v1(ack));
    CALL(trnm_worker_journal_typed_read_release_v1(ingress));
    printf("{\"status\":\"PASS\",\"ordinary_public_calls\":%" PRIu64 ",\"kinds\":2}\n",calls);
    return 0;
}
