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
typedef struct {unsigned char in[16],out[33],scratch[1041];uint64_t status;} frame;
static uint64_t cpu_ns(void){struct timespec t;assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)==0);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
static void init(frame *f,uint64_t bits){memcpy(f->in,"BLOG0001",8);for(unsigned j=0;j<8;j++)f->in[8+j]=(unsigned char)(bits>>(8*j));memset(f->out,0xa5,sizeof f->out);memset(f->scratch,0xc3,sizeof f->scratch);f->status=UINT64_MAX;}
static uint64_t invoke(entry fn,frame *f){uint64_t start=cpu_ns();for(int i=0;i<4;i++)f[i].status=fn(f[i].in,16,f[i].out,33,f[i].scratch,1041);return cpu_ns()-start;}
int main(int argc,char **argv){assert(argc==4);cpu_set_t mask,one;assert(sched_getaffinity(0,sizeof mask,&mask)==0);int cpu=-1;for(int i=0;i<CPU_SETSIZE;i++)if(CPU_ISSET(i,&mask)){cpu=i;break;}assert(cpu>=0);CPU_ZERO(&one);CPU_SET(cpu,&one);assert(sched_setaffinity(0,sizeof one,&one)==0);void *lib[3];entry fn[3];for(int arm=0;arm<3;arm++){lib[arm]=dlopen(argv[arm+1],RTLD_LOCAL|RTLD_NOW);assert(lib[arm]);fn[arm]=(entry)dlsym(lib[arm],"f0");assert(fn[arm]);}static const int order[6][3]={{0,1,2},{0,2,1},{1,0,2},{1,2,0},{2,0,1},{2,1,0}};uint64_t bits;unsigned row=0;while(scanf("%" SCNx64,&bits)==1){for(unsigned rep=0;rep<6;rep++){frame data[3][4];for(int a=0;a<3;a++)for(int i=0;i<4;i++){memset(&data[a][i],0,sizeof(frame));init(&data[a][i],bits);}const int *perm=order[(row+rep)%6];uint64_t elapsed[3];for(int j=0;j<3;j++){int a=perm[j];elapsed[a]=invoke(fn[a],data[a]);assert(elapsed[a]);}for(int a=0;a<3;a++)for(int i=0;i<4;i++){assert(data[a][i].status==0);assert(memcmp(data[0][i].in,data[a][i].in,16)==0&&memcmp(data[0][i].out,data[a][i].out,33)==0&&memcmp(data[0][i].scratch,data[a][i].scratch,1041)==0);}uint64_t stage=0;for(int i=0;i<8;i++)stage|=(uint64_t)data[0][0].out[8+i]<<(8*i);printf("%u,%016" PRIx64 ",%u,%c%c%c,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n",row,bits,rep,'A'+perm[0],'A'+perm[1],'A'+perm[2],stage,elapsed[0],elapsed[1],elapsed[2]);}row++;}assert(row>0);for(int a=0;a<3;a++)dlclose(lib[a]);return 0;}
