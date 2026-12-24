#define _GNU_SOURCE
#include <assert.h>
#include <dlfcn.h>
#include <inttypes.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef uint64_t (*entry)(void*,uint64_t,void*,uint64_t,void*,uint64_t);
typedef struct { unsigned char in[16],out[33],scratch[1041]; uint64_t status; } frame;
static uint64_t cpu_ns(void){struct timespec t;assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
static void init(frame *f,uint64_t bits){memcpy(f->in,"BLOG0001",8);for(unsigned j=0;j<8;j++)f->in[8+j]=(unsigned char)(bits>>(8*j));memset(f->out,0xa5,sizeof f->out);memset(f->scratch,0xc3,sizeof f->scratch);f->status=UINT64_MAX;}
static uint64_t invoke(entry fn,frame *f){uint64_t start=cpu_ns();for(int i=0;i<4;i++)f[i].status=fn(f[i].in,16,f[i].out,33,f[i].scratch,1041);return cpu_ns()-start;}
int main(int argc,char **argv){assert(argc==3);cpu_set_t mask,one;assert(sched_getaffinity(0,sizeof mask,&mask)==0);int cpu=-1;for(int i=0;i<CPU_SETSIZE;i++)if(CPU_ISSET(i,&mask)){cpu=i;break;}assert(cpu>=0);CPU_ZERO(&one);CPU_SET(cpu,&one);assert(sched_setaffinity(0,sizeof one,&one)==0);void *a=dlopen(argv[1],RTLD_LOCAL|RTLD_NOW),*b=dlopen(argv[2],RTLD_LOCAL|RTLD_NOW);assert(a&&b);entry f=(entry)dlsym(a,"f0"),g=(entry)dlsym(b,"f0");assert(f&&g);uint64_t bits;unsigned row=0;while(scanf("%" SCNx64,&bits)==1){for(unsigned rep=0;rep<3;rep++){frame x[4],y[4];for(int i=0;i<4;i++){memset(&x[i],0,sizeof x[i]);memset(&y[i],0,sizeof y[i]);init(&x[i],bits);init(&y[i],bits);}int ab=(row+rep)%2==0;uint64_t t0,t1;if(ab){t0=invoke(f,x);t1=invoke(g,y);}else{t1=invoke(g,y);t0=invoke(f,x);}for(int i=0;i<4;i++){assert(x[i].status==0&&y[i].status==0);assert(memcmp(x[i].in,y[i].in,16)==0&&memcmp(x[i].out,y[i].out,33)==0&&memcmp(x[i].scratch,y[i].scratch,1041)==0);}assert(t0&&t1);uint64_t stage=0;for(int i=0;i<8;i++)stage|=(uint64_t)x[0].out[8+i]<<(8*i);printf("%u,%016" PRIx64 ",%u,%s,%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n",row,bits,rep,ab?"AB":"BA",stage,t0,t1);}row++;}assert(row>0);dlclose(a);dlclose(b);return 0;}
