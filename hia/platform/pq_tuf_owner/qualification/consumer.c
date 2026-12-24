#include "hia/platform/pq_tuf_owner/pq_tuf_owner.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

_Static_assert(sizeof(trnm_tuf_result)==16,"SysV result size");
_Static_assert(offsetof(trnm_tuf_result,value)==8,"SysV result fields");
_Static_assert(sizeof(trnm_pq_view)==16,"SysV view size");

static trnm_tuf_value *tuf(trnm_tuf_result result,uint64_t kind) {
    assert(result.status==0 && result.value);
    assert(trnm_tuf_kind(result.value)==kind);
    return result.value;
}
static trnm_pq_value *pq(trnm_pq_result result,uint64_t kind) {
    assert(result.status==0 && result.value);
    assert(trnm_pq_kind(result.value)==kind);
    return result.value;
}
int main(void) {
    const uint8_t scheme[]="ml-dsa-65/1";
    uint8_t source[]={0x4a,0x56,0x54,0x31,8,4,0,0,0,0,0,0,0};
    const uint8_t expected[]={0x4a,0x56,0x54,0x31,8,4,0,0,0,0,0,0,0};
    trnm_tuf_value *value=tuf(trnm_tuf_value_from_jvt1(source,sizeof source),TRNM_TUF_VALUE);
    memset(source,0xa5,sizeof source);
    trnm_pq_view value_view=trnm_tuf_value_jvt1(value);
    assert(value_view.size==sizeof expected && memcmp(value_view.data,expected,sizeof expected)==0);
    uint8_t seed_bytes[32];memset(seed_bytes,177,sizeof seed_bytes);
    trnm_pq_value *seed=pq(trnm_pq_seed_copy(seed_bytes,sizeof seed_bytes),TRNM_PQ_SEED);
    trnm_pq_value *identity=pq(trnm_pq_public_spki_from_seed(seed),TRNM_PQ_PUBLIC_IDENTITY);
    trnm_pq_view key_id=trnm_pq_identity_key_id(identity);
    trnm_pq_view spki=trnm_pq_identity_spki(identity);
    assert(key_id.size==32);
    uint8_t id[32];memcpy(id,key_id.data,sizeof id);
    trnm_pq_value *key=pq(trnm_pq_signing_from_owned_seed(seed,id),TRNM_PQ_SIGNING_KEY);
    trnm_pq_value *verifier=pq(trnm_pq_verifier_from_pinned_spki(spki.data,spki.size,id),TRNM_PQ_VERIFIER);
    assert(trnm_pq_drop(identity)==0);
    trnm_tuf_value *signature=tuf(trnm_tuf_sign_v1(key,scheme,sizeof scheme-1,value),TRNM_TUF_SIGNATURE);
    trnm_pq_view sig=trnm_tuf_signature_bytes(signature);
    assert(sig.size==3309);
    trnm_tuf_value *borrowed=tuf(trnm_tuf_verify_borrowed_v1(verifier,scheme,sizeof scheme-1,value,sig.data,sig.size),TRNM_TUF_BORROWED_OBSERVATION);
    trnm_tuf_value *owned=tuf(trnm_tuf_verify_owned_v1(verifier,scheme,sizeof scheme-1,value,sig.data,sig.size),TRNM_TUF_OWNED_OBSERVATION);
    assert(trnm_tuf_observation_signed_value(borrowed)==value);
    const trnm_tuf_value *clone=trnm_tuf_observation_signed_value(owned);
    assert(clone && clone!=value);
    trnm_tuf_value *error=tuf(trnm_tuf_verify_borrowed_v1(verifier,NULL,0,value,NULL,0),TRNM_TUF_ERROR);
    assert(trnm_tuf_error_code(error)==TRNM_TUF_SCHEME);
    trnm_tuf_value *first=tuf(trnm_tuf_error_display(error),TRNM_TUF_ERROR_TEXT);
    trnm_tuf_value *second=tuf(trnm_tuf_error_display(error),TRNM_TUF_ERROR_TEXT);
    trnm_pq_view a=trnm_tuf_error_text_bytes(first),b=trnm_tuf_error_text_bytes(second);
    assert(a.size==b.size && memcmp(a.data,b.data,a.size)==0);
    assert(trnm_tuf_drop(first)==0 && trnm_tuf_drop(error)==0);
    b=trnm_tuf_error_text_bytes(second);
    const char message[]="trusted TUF scheme must be exactly ml-dsa-65/1";
    assert(b.size==sizeof message-1 && memcmp(b.data,message,sizeof message-1)==0);
    assert(trnm_tuf_drop(second)==0);
    assert(trnm_tuf_drop(borrowed)==0 && trnm_tuf_drop(signature)==0 && trnm_tuf_drop(value)==0);
    assert(trnm_pq_drop(verifier)==0 && trnm_pq_drop(key)==0);
    trnm_pq_view retained=trnm_tuf_value_jvt1(clone),observed=trnm_tuf_observation_signer_key_id(owned);
    assert(retained.size==sizeof expected && memcmp(retained.data,expected,sizeof expected)==0);
    assert(observed.size==sizeof id && memcmp(observed.data,id,sizeof id)==0);
    assert(trnm_tuf_drop(owned)==0 && trnm_tuf_drop(NULL)==0);
    puts("normal_c_abi_lifetimes=PASS");
    return 0;
}
