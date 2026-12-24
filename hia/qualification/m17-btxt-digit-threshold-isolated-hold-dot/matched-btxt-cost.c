#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sched.h>
#include <dlfcn.h>
#include <assert.h>
typedef uint32_t (*func)(const uint8_t*,size_t,uint8_t*,size_t,uint8_t*,size_t);
enum { N=16, G=16 };
typedef struct { uint8_t i[G+40+G], o[G+61+G], s[G+29+G]; uint32_t status; } one;
static uint64_t now(clockid_t clock) { struct timespec t; assert(clock_gettime(clock,&t)==0);return (uint64_t)t.tv_sec*1000000000u+t.tv_nsec; }
static void init(one *p,const uint8_t *input) {
 memset(p->i,0xAC,sizeof(p->i)); memcpy(p->i+G,input,40);
 memset(p->o,0xA5,sizeof(p->o));memset(p->s,0xD3,sizeof(p->s));p->status=0xffffffffu;
}
static void check(one *p,const uint8_t *input) {
 assert(p->status==0 && memcmp(p->i+G,input,40)==0);
 for(int e=0;e<G;e++)assert(p->i[e]==0xAC&&p->i[G+40+e]==0xAC&&p->o[e]==0xA5&&p->o[G+61+e]==0xA5);
 for(size_t e=0;e<sizeof(p->s);e++)assert(p->s[e]==0xD3);
 uint64_t len;memcpy(&len,p->o+G,8);assert(len<=53);
 for(size_t e=G+8+len;e<G+61;e++)assert(p->o[e]==0xA5);
}
static void measured(func f,one *p, size_t scratch,uint64_t *cpu, uint64_t *wall) {
 uint64_t w=now(CLOCK_MONOTONIC), c=now(CLOCK_THREAD_CPUTIME_ID);
 for(int k=0;k<N;k++)p[k].status=f(p[k].i+G,40,p[k].o+G,61,p[k].s+G,scratch);
 *cpu=now(CLOCK_THREAD_CPUTIME_ID)-c;*wall=now(CLOCK_MONOTONIC)-w;
}
int main(int argc,char **argv){
 assert(argc==4);
 cpu_set_t a,b;CPU_ZERO(&a);assert(sched_getaffinity(0,sizeof(a),&a)==0);int cpu=0;
 while(cpu<CPU_SETSIZE&&!CPU_ISSET(cpu,&a))cpu++;assert(cpu<CPU_SETSIZE);CPU_ZERO(&b);CPU_SET(cpu,&b);
 assert(sched_setaffinity(0,sizeof(b),&b)==0);
 void *h0=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL), *h1=dlopen(argv[2],RTLD_NOW|RTLD_LOCAL);assert(h0&&h1);
 func fs=(func)dlsym(h0,"f0"),fc=(func)dlsym(h1,"f0");assert(fs&&fc);
 FILE *f=fopen(argv[3],"rb");assert(f);uint8_t frame[40];int row=0;
 printf("row,repeat,order,mode,stock_cpu_ns,candidate_cpu_ns,stock_wall_ns,candidate_wall_ns\n");
 while(fread(frame,1,40,f)==40){
  uint64_t mode;memcpy(&mode,frame+8,8);
  size_t scratch=mode==3?0:29;
  for(int rep=0;rep<4;rep++){
   one x[N],y[N];for(int k=0;k<N;k++){init(&x[k],frame);init(&y[k],frame);}
   // ABBA by row counter with no deletion, each row two orders.
   int order=((rep==1||rep==2)?1:0)^(row&1);uint64_t cs,cc,ws,wc;
   if(!order){measured(fs,x,scratch,&cs,&ws);measured(fc,y,scratch,&cc,&wc);}
   else{measured(fc,y,scratch,&cc,&wc);measured(fs,x,scratch,&cs,&ws);}
   for(int k=0;k<N;k++){check(&x[k],frame);check(&y[k],frame);assert(memcmp(x[k].o,y[k].o,sizeof(x[k].o))==0);}
   printf("%d,%d,%d,%llu,%llu,%llu,%llu,%llu\n",row,rep,order,(unsigned long long)mode,(unsigned long long)cs,(unsigned long long)cc,(unsigned long long)ws,(unsigned long long)wc);
  }row++;
 }
 assert(feof(f));fclose(f);fprintf(stderr,"rows=%d cpu=%d each_arm_per_group=%d exact\n",row,cpu,N);return 0;
}
