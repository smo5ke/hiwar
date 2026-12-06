#include "hiwar_lab.h"
#include <openssl/crypto.h>
#include <openssl/hpke.h>
#include <openssl/rand.h>
#include <openssl/err.h>
#include <string.h>
static const OSSL_HPKE_SUITE suite = { OSSL_HPKE_KEM_ID_X25519, OSSL_HPKE_KDF_ID_HKDF_SHA256, OSSL_HPKE_AEAD_ID_AES_GCM_256 };
static const unsigned char info[] = "HIWAR phase 0.2 local HPKE lab only";
int hw_identity_new(hw_identity *id) {
    size_t n = HW_PUB;
    if (!id) return 0;
    memset(id,0,sizeof *id);
    if (OSSL_HPKE_keygen(suite,id->public_key,&n,&id->private_key,NULL,0,NULL,NULL)!=1 || n!=HW_PUB) {
        hw_identity_free(id); return 0;
    }
    return 1;
}
void hw_identity_free(hw_identity *id) {
    if (id) { EVP_PKEY_free(id->private_key); OPENSSL_cleanse(id,sizeof *id); }
}
int hw_seal(const hw_identity *sender,const unsigned char recipient[HW_PUB],const unsigned char *plain,size_t len,hw_packet *out) {
    OSSL_HPKE_CTX *ctx=NULL; size_t n=HW_PUB, c=HW_MAX+HW_TAG; int ok=0;
    if (!out) return 0;
    memset(out,0,sizeof *out);
    if (!sender || !sender->private_key || !recipient || !plain || len==0 || len>HW_MAX) return 0;
    out->header[0]=1;
    if (RAND_bytes(out->header+1,HW_ID)!=1) goto end;
    memcpy(out->header+1+HW_ID,sender->public_key,HW_PUB);
    memcpy(out->header+1+HW_ID+HW_PUB,recipient,HW_PUB);
    ctx=OSSL_HPKE_CTX_new(OSSL_HPKE_MODE_AUTH,suite,OSSL_HPKE_ROLE_SENDER,NULL,NULL);
    if (!ctx || OSSL_HPKE_CTX_set1_authpriv(ctx,sender->private_key)!=1 ||
        OSSL_HPKE_encap(ctx,out->enc,&n,recipient,HW_PUB,info,sizeof info-1)!=1 || n!=HW_PUB ||
        OSSL_HPKE_seal(ctx,out->ciphertext,&c,out->header,HW_HEADER,plain,len)!=1 || c!=len+HW_TAG) goto end;
    out->length=c; ok=1;
end:
    OSSL_HPKE_CTX_free(ctx);
    if (!ok) { OPENSSL_cleanse(out,sizeof *out); ERR_clear_error(); }
    return ok;
}
int hw_open(const hw_identity *recipient,const unsigned char expected_sender[HW_PUB],const hw_packet *p,hw_replay *seen,unsigned char *plain,size_t capacity,size_t *out_len) {
    OSSL_HPKE_CTX *ctx=NULL; unsigned char tmp[HW_MAX]={0}; size_t n=sizeof tmp; int ok=0;
    if (out_len) *out_len=0;
    if (!recipient || !recipient->private_key || !expected_sender || !p || !seen || !plain || !out_len) goto end;
    if (p->length<=HW_TAG || p->length>HW_MAX+HW_TAG || capacity<p->length-HW_TAG ||
        p->header[0]!=1 || seen->count>=HW_REPLAY_CAP ||
        CRYPTO_memcmp(p->header+1+HW_ID,expected_sender,HW_PUB)!=0 ||
        CRYPTO_memcmp(p->header+1+HW_ID+HW_PUB,recipient->public_key,HW_PUB)!=0) goto end;
    for (size_t i=0;i<seen->count;i++) if (CRYPTO_memcmp(seen->ids[i],p->header+1,HW_ID)==0) goto end;
    ctx=OSSL_HPKE_CTX_new(OSSL_HPKE_MODE_AUTH,suite,OSSL_HPKE_ROLE_RECEIVER,NULL,NULL);
    if (!ctx || OSSL_HPKE_CTX_set1_authpub(ctx,expected_sender,HW_PUB)!=1 ||
        OSSL_HPKE_decap(ctx,p->enc,HW_PUB,recipient->private_key,info,sizeof info-1)!=1 ||
        OSSL_HPKE_open(ctx,tmp,&n,p->header,HW_HEADER,p->ciphertext,p->length)!=1 || n!=p->length-HW_TAG) goto end;
    memcpy(seen->ids[seen->count++],p->header+1,HW_ID);
    memcpy(plain,tmp,n); *out_len=n; ok=1;
end:
    OPENSSL_cleanse(tmp,sizeof tmp); OSSL_HPKE_CTX_free(ctx);
    if (!ok) { if (plain && capacity<=HW_MAX) OPENSSL_cleanse(plain,capacity); ERR_clear_error(); }
    return ok;
}
/* Standalone FIPS 203 algorithm exercise; never connected to HPKE messaging. */
int hw_mlkem_probe(int tamper) {
    EVP_PKEY *key=NULL,*pub=NULL; EVP_PKEY_CTX *e=NULL,*d=NULL;
    unsigned char ct[1088], s1[32], s2[32], pk[1184]; size_t cn=sizeof ct, a=sizeof s1,b=sizeof s2,pn=sizeof pk; int ok=0;
    key=EVP_PKEY_Q_keygen(NULL,NULL,"ML-KEM-768");
    if (!key || EVP_PKEY_get_raw_public_key(key,pk,&pn)!=1 || pn!=sizeof pk) goto end;
    pub=EVP_PKEY_new_raw_public_key_ex(NULL,"ML-KEM-768",NULL,pk,pn);
    if (!pub) goto end;
    e=EVP_PKEY_CTX_new_from_pkey(NULL,pub,NULL); d=EVP_PKEY_CTX_new_from_pkey(NULL,key,NULL);
    if (!e || !d || EVP_PKEY_encapsulate_init(e,NULL)!=1 || EVP_PKEY_encapsulate(e,ct,&cn,s1,&a)!=1 || cn!=sizeof ct || a!=sizeof s1) goto end;
    if (tamper) ct[0]^=1;
    if (EVP_PKEY_decapsulate_init(d,NULL)!=1 || EVP_PKEY_decapsulate(d,s2,&b,ct,cn)!=1 || b!=sizeof s2) goto end;
    ok = (CRYPTO_memcmp(s1,s2,sizeof s1)==0) == !tamper;
end:
    OPENSSL_cleanse(s1,sizeof s1); OPENSSL_cleanse(s2,sizeof s2);
    EVP_PKEY_CTX_free(e); EVP_PKEY_CTX_free(d); EVP_PKEY_free(pub); EVP_PKEY_free(key); ERR_clear_error(); return ok;
}
