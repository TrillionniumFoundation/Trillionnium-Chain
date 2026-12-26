#include "worker_journal_replace.h"
#include <stdio.h>
#include <string.h>
static const unsigned char empty_hash[32] = {
0xe3,0xb0,0xc4,0x42,0x98,0xfc,0x1c,0x14,0x9a,0xfb,0xf4,0xc8,0x99,0x6f,0xb9,0x24,
0x27,0xae,0x41,0xe4,0x64,0x9b,0x93,0x4c,0xa4,0x95,0x99,0x1b,0x78,0x52,0xb8,0x55};
static uint64_t word(const unsigned char *p) { uint64_t v; memcpy(&v,p,8); return v; }
int main(void) {
 unsigned char request[16]={'W','J','I','N','G','E','0','1',0,0,0,0,0,0,0,0};
 unsigned char expected[32],result[97];
 const unsigned char path[]="journal";
 memcpy(expected,empty_hash,32);
 for (unsigned call=0;call<5;call++) {
  memset(result,0xa7,sizeof result);
  expected[0]=(unsigned char)(empty_hash[0]^(call==1));
  request[0]=(unsigned char)(call==3?'X':'W');
  uint64_t status=trnm_worker_journal_replace_v1(path,sizeof(path)-1,request,sizeof request,expected,result);
  uint64_t wanted=call==1?(((uint64_t)3<<32)|15):call==3?(((uint64_t)4<<32)|1):0;
  if(status!=wanted || word(result)!=UINT64_C(0x00314c50524a5754)) return 10+(int)call;
  for(unsigned i=80;i<sizeof result;i++) if(result[i]!=0xa7) return 30+(int)call;
  if(call!=3 && (word(result+40)!=(call==1?4u:6u) || memcmp(result+48,empty_hash,32))) return 40+(int)call;
  if(call==3 && word(result+40)!=1) return 50;
 }
 if(puts("5 ordinary owned calls PASS")<0) return 60;
 return 0;
}
