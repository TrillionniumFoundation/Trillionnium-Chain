/* Profile actual slices: original 11 cases plus 29 guard/direction/boundary cases. */
#include "abi.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
static unsigned cases;
static void need(int ok){if(!ok)abort();}
static void put(uint8_t*p,uint64_t v){for(unsigned i=0;i<8;i++)p[i]=(uint8_t)(v>>(i*8));}
static void unchanged(const uint8_t*p,size_t n,uint8_t v){for(size_t i=0;i<n;i++)need(p[i]==v);}
static void call(uint8_t*i,size_t il,uint8_t*o,size_t ol,uint8_t*s,size_t sl,uint32_t want){
 need(trnm_executor_profile_aarch64_hia_v1(i,il,o,ol,s,sl)==want);cases++;
}
int main(void){
 const size_t sizes[3]={(1u<<20)-1,1u<<20,(1u<<20)+1};
 for(unsigned k=0;k<3;k++){
  size_t n=sizes[k];uint8_t*i=malloc(n),*o=malloc(n),*s=malloc(n);need(i&&o&&s);
  memset(i,0,n);memcpy(i,"EXPM0001",8);put(i+8,49);put(i+16,1);
  memset(o,0xa7,n);memset(s,0x5c,n);call(i,160,o,n,s,n,0);
  need(memcmp(o,"EXPMOUT1",8)==0);unchanged(o+24,n-24,0xa7);unchanged(s+2048,n-2048,0x5c);
  memset(o,0xa7,n);memset(s,0x5c,n);call(i,n,o,n,s,n,1);
  unchanged(o,n,0xa7);unchanged(s,n,0x5c);free(i);free(o);free(s);
 }
 uint8_t input[160]={0},output[24],scratch[2048];
 memcpy(input,"EXPM0001",8);memset(output,0xa7,24);memset(scratch,0x5c,2048);
 call(input,160,output,(size_t)INT64_MAX+1,scratch,2048,0x80000001u);
 call(input,160,NULL,24,scratch,2048,0x80000002u);
 call(input,160,(uint8_t*)(UINTPTR_MAX-7),24,scratch,2048,0x80000003u);
 call(input,160,input,24,scratch,2048,0x80000004u);
 call(NULL,0,NULL,0,NULL,0,1);
 need(cases==11); /* all original 11 cases retained */
 call(NULL,160,output,24,scratch,2048,0x80000002u);
 call(input,160,output,24,NULL,2048,0x80000002u);
 call((uint8_t*)(UINTPTR_MAX-7),160,output,24,scratch,2048,0x80000003u);
 call(input,160,output,24,(uint8_t*)(UINTPTR_MAX-7),2048,0x80000003u);
 /* No invalid pointer is dereferenced: each numeric boundary ends at an ABI refusal.
    These are representation tests, not claims to allocate isize::MAX bytes. */
 const size_t bounds[3]={(size_t)INT64_MAX-1,(size_t)INT64_MAX,(size_t)INT64_MAX+1};
 for(unsigned k=0;k<3;k++){
  uint32_t want=k==2?0x80000001u:0x80000002u;
  call(NULL,bounds[k],output,24,scratch,2048,want);
  call(input,160,NULL,bounds[k],scratch,2048,want);
  call(input,160,output,24,NULL,bounds[k],want);
 }
 uint8_t arena[2200],saved[2200];memset(arena,0x6b,sizeof arena);memcpy(saved,arena,sizeof arena);
 for(unsigned direction=0;direction<2;direction++){
  size_t p=direction?40:24;
  call(arena+32,160,arena+p,24,scratch,2048,0x80000004u);
  call(arena+32,160,output,24,arena+p,2048,0x80000004u);
  call(input,160,arena+32,24,arena+p,2048,0x80000004u);
 }
 call(arena+32,160,output,24,arena+32,2048,0x80000004u);
 call(input,160,arena+32,24,arena+32,2048,0x80000004u);
 need(memcmp(arena,saved,sizeof arena)==0);
 call(input,160,NULL,0,scratch,2048,3);
 call(input,160,output,24,NULL,0,3);
 call(NULL,0,output,24,scratch,2048,1);
 call((uint8_t*)UINTPTR_MAX,0,(uint8_t*)UINTPTR_MAX,0,(uint8_t*)UINTPTR_MAX,0,1);
 unchanged(output,24,0xa7);unchanged(scratch,2048,0x5c);
 /* Both exact-adjacent orderings are live allocations and must enter Core. */
 memset(arena,0xa7,sizeof arena);call(input,160,arena+8,24,arena+32,2048,0);
 unchanged(arena,8,0xa7);unchanged(arena+2080,sizeof arena-2080,0xa7);
 memset(arena,0xa7,sizeof arena);call(input,160,arena+2056,24,arena+8,2048,0);
 unchanged(arena,8,0xa7);unchanged(arena+2080,sizeof arena-2080,0xa7);
 /* With no carry, a later null output refuses before Core; carry refuses earlier. */
 call((uint8_t*)(UINTPTR_MAX-1),1,NULL,24,scratch,2048,0x80000002u);
 call((uint8_t*)UINTPTR_MAX,1,NULL,24,scratch,2048,0x80000003u);
 need(cases==40);puts("PROFILE_ACTUAL_SLICES_40_PASS");return 0;
}
