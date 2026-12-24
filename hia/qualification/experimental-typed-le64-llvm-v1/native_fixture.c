/* Independent synthetic fixture adapter, not an application or public native ABI. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <inttypes.h>
#include <assert.h>
#define ARGS const uint8_t*, uint64_t, uint8_t*, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t*
typedef uint32_t (*function)(ARGS);
extern uint32_t load_value(ARGS), store_value(ARGS), transform(ARGS), late_write(ARGS), late_read(ARGS), overlap_store(ARGS), literal_transform(ARGS), add_only(ARGS);
#define CAP 256
static int nibble(char c) { if(c>='0'&&c<='9')return c-'0'; if(c>='a'&&c<='f')return c-'a'+10; return -1; }
static size_t decode(const char *s,uint8_t *out) {
    size_t n=strlen(s); assert(n%2==0 && n/2<=CAP);
    for(size_t i=0;i<n/2;i++){int a=nibble(s[2*i]),b=nibble(s[2*i+1]);assert(a>=0&&b>=0);out[i]=(uint8_t)((a<<4)|b);}
    return n/2;
}
static uint64_t number(const char *s){char *end;unsigned long long v=strtoull(s,&end,10);assert(*s && !*end);return (uint64_t)v;}
int main(void){
    char line[2048];
    while(fgets(line,sizeof line,stdin)){
        size_t n=strlen(line);assert(n>0&&line[n-1]=='\n');line[n-1]=0;
        char *parts[7];parts[0]=line;size_t count=1;
        for(char *p=line;*p;p++){if(*p=='|'){*p=0;assert(count<7);parts[count++]=p+1;}}
        assert(count==7);
        uint8_t src_back[CAP+16], dst_back[CAP+16], src_before[CAP+16], dst_before[CAP+16];
        memset(src_back,0x63,sizeof src_back);memset(dst_back,0xa5,sizeof dst_back);
        uint8_t *src=src_back+1,*dst=dst_back+3;
        uint64_t sn=decode(parts[1],src),dn=decode(parts[2],dst);
        memcpy(src_before,src_back,sizeof src_back);memcpy(dst_before,dst_back,sizeof dst_back);
        uint64_t r=number(parts[3]),w=number(parts[4]),scalar=number(parts[5]),delta=number(parts[6]);
        function f=NULL;uint64_t source_id=1,destination_id=2;
        if(!strcmp(parts[0],"load"))f=load_value;
        else if(!strcmp(parts[0],"store"))f=store_value;
        else if(!strcmp(parts[0],"transform"))f=transform;
        else if(!strcmp(parts[0],"late_write"))f=late_write;
        else if(!strcmp(parts[0],"late_read"))f=late_read;
        else if(!strcmp(parts[0],"overlap_store"))f=overlap_store;
        else if(!strcmp(parts[0],"literal_transform"))f=literal_transform;
        else if(!strcmp(parts[0],"add_only"))f=add_only;
        else if(!strcmp(parts[0],"alias")){f=transform;destination_id=source_id;}
        assert(f);
        uint64_t result=UINT64_C(0x89abcdef01234567);
        uint32_t status=f(src,sn,dst,dn,source_id,destination_id,r,w,scalar,delta,&result);
        assert(memcmp(src_back,src_before,sizeof src_back)==0);
        assert(memcmp(dst_back,dst_before,3)==0);
        assert(memcmp(dst+dn,dst_before+3+dn,sizeof dst_back-3-dn)==0);
        if(status!=0){assert(memcmp(dst_back,dst_before,sizeof dst_back)==0);assert(result==UINT64_C(0x89abcdef01234567));}
        static const char *names[]={"OK","READ_BOUNDS","WRITE_BOUNDS","ALIAS"};
        assert(status<4);
        printf("%s|",names[status]); if(status==0)printf("%" PRIu64,result);else printf("-");
        printf("|");for(uint64_t i=0;i<dn;i++)printf("%02x",(unsigned)dst[i]);printf("\n");
    }
    return 0;
}
