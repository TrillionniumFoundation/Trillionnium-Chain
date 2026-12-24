/* Matched same-process scalar-call test, private public-synthetic fixtures only. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <inttypes.h>
#include <assert.h>
#include <time.h>
#define ARGS const uint8_t*,uint64_t,uint8_t*,uint64_t,uint64_t,uint64_t,uint64_t,uint64_t,uint64_t,uint64_t,uint64_t*
typedef uint32_t(*function)(ARGS);
extern uint32_t transform(ARGS),rust_transform(ARGS);
enum {ROW=24,N=16384,PASSES=64,REPEATS=21,CAP=256};
static const uint64_t MARK=UINT64_C(0x89abcdef01234567);
static int nibble(char c){if(c>='0'&&c<='9')return c-'0';if(c>='a'&&c<='f')return c-'a'+10;return -1;}
static size_t decode(const char *s,uint8_t *out){size_t n=strlen(s);assert(n%2==0&&n/2<=CAP);for(size_t i=0;i<n/2;i++){int a=nibble(s[2*i]),b=nibble(s[2*i+1]);assert(a>=0&&b>=0);out[i]=(uint8_t)((a<<4)|b);}return n/2;}
static uint64_t number(const char *s){char *end;unsigned long long v=strtoull(s,&end,10);assert(*s&&!*end);return (uint64_t)v;}
static void verify_fixture(void){
    char line[2048];
    while(fgets(line,sizeof line,stdin)){
        size_t n=strlen(line);assert(n>0&&line[n-1]=='\n');line[n-1]=0;
        char *part[7];part[0]=line;size_t count=1;
        for(char *p=line;*p;p++){if(*p=='|'){*p=0;assert(count<7);part[count++]=p+1;}}
        assert(count==7);
        uint8_t src[CAP+16],a[CAP+16],b[CAP+16],oldsrc[CAP+16],oldout[CAP+16];
        memset(src,0x63,sizeof src);memset(a,0xa5,sizeof a);
        uint64_t sn=decode(part[1],src+1),dn=decode(part[2],a+3);
        memcpy(oldsrc,src,sizeof src);memcpy(oldout,a,sizeof a);memcpy(b,a,sizeof a);
        uint64_t r=number(part[3]),w=number(part[4]),s=number(part[5]),d=number(part[6]),ra=MARK,rb=MARK,id=!strcmp(part[0],"alias")?1:2;
        assert(!strcmp(part[0],"transform")||!strcmp(part[0],"alias"));
        uint32_t sa=transform(src+1,sn,a+3,dn,1,id,r,w,s,d,&ra);
        uint32_t sb=rust_transform(src+1,sn,b+3,dn,1,id,r,w,s,d,&rb);
        assert(sa==sb && ra==rb && !memcmp(a,b,sizeof a));
        assert(!memcmp(src,oldsrc,sizeof src)&&!memcmp(a,oldout,3)&&!memcmp(a+3+dn,oldout+3+dn,sizeof a-3-dn));
        if(sa)assert(!memcmp(a,oldout,sizeof a)&&ra==MARK);
        static const char *names[]={"OK","READ_BOUNDS","WRITE_BOUNDS","ALIAS"};
        assert(sa<4);printf("%s|",names[sa]);if(!sa)printf("%" PRIu64,ra);else printf("-");
        printf("|");for(uint64_t i=0;i<dn;i++)printf("%02x",(unsigned)a[3+i]);printf("\n");
    }
}
static uint8_t src[N][ROW],oldsrc[N][ROW],dest[N][ROW],expected[N][ROW];
static uint64_t results[N],expected_result[N],ro[N],wo[N],delta[N];
static uint64_t nanos(void){struct timespec t;assert(clock_gettime(CLOCK_MONOTONIC,&t)==0);return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;}
static void setup(void){
    for(size_t i=0;i<N;i++){
        ro[i]=i%8;wo[i]=(i*3+1)%8;delta[i]=(uint64_t)i*UINT64_C(2654435761)+17;
        uint64_t v=0;
        for(size_t k=0;k<ROW;k++)src[i][k]=(uint8_t)(i*37+k*19+i/11);
        for(size_t k=0;k<8;k++)v|=(uint64_t)src[i][ro[i]+k]<<(8*k);
        v+=delta[i];expected_result[i]=v;
        memset(expected[i],0xa5,ROW);
        for(size_t k=0;k<8;k++)expected[i][wo[i]+k]=(uint8_t)(v>>(8*k));
    }
    memcpy(oldsrc,src,sizeof src);
}
__attribute__((noinline)) static uint64_t timed(function f,unsigned passes){
    memset(dest,0xa5,sizeof dest);
    for(size_t i=0;i<N;i++)results[i]=MARK;
    uint32_t status=0;uint64_t begin=nanos();
    for(unsigned j=0;j<passes;j++)for(size_t i=0;i<N;i++)
        status|=f(src[i],ROW,dest[i],ROW,1,2,ro[i],wo[i],0,delta[i],&results[i]);
    uint64_t elapsed=nanos()-begin;
    assert(status==0&&!memcmp(src,oldsrc,sizeof src)&&!memcmp(dest,expected,sizeof dest)&&!memcmp(results,expected_result,sizeof results));
    return elapsed;
}
static void benchmark(void){
    setup();
    function roles[2]={transform,rust_transform};
    (void)timed(roles[0],4);(void)timed(roles[1],4);
    for(unsigned i=0;i<REPEATS;i++){
        uint64_t elapsed[2];
        unsigned first=i%2;
        elapsed[first]=timed(roles[first],PASSES);
        elapsed[1-first]=timed(roles[1-first],PASSES);
        printf("%u,%u,%" PRIu64 ",%" PRIu64 "\n",i,first,elapsed[0],elapsed[1]);
    }
    printf("calls_per_arm,%u\n",N*PASSES);
}
int main(int argc,char **argv){assert(argc==2);if(!strcmp(argv[1],"verify"))verify_fixture();else if(!strcmp(argv[1],"bench"))benchmark();else return 2;return 0;}
