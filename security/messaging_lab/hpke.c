/* Research only. RFC 9180 HPKE Auth through OpenSSL; no custom crypto primitives. */
#include <openssl/hpke.h>
#include <openssl/evp.h>
#include <openssl/crypto.h>
#include <openssl/err.h>
#include <stddef.h>
static const OSSL_HPKE_SUITE suite={OSSL_HPKE_KEM_ID_X25519,OSSL_HPKE_KDF_ID_HKDF_SHA256,OSSL_HPKE_AEAD_ID_AES_GCM_256};
static const unsigned char info[]="HIWAR-2.1-RESEARCH-HPKE-AUTH";
int seal(const unsigned char *sk,const unsigned char *pk,const unsigned char *aad,size_t an,const unsigned char *pt,size_t pn,unsigned char *enc,unsigned char *ct){
 EVP_PKEY *k=NULL; OSSL_HPKE_CTX *c=NULL; size_t en=32,cn=pn+16; int ok=0;
 if(!pn || pn>4096 || !an || an>2048) return 0;
 k=EVP_PKEY_new_raw_private_key_ex(NULL,"X25519",NULL,sk,32); c=OSSL_HPKE_CTX_new(OSSL_HPKE_MODE_AUTH,suite,OSSL_HPKE_ROLE_SENDER,NULL,NULL);
 if(k && c && OSSL_HPKE_CTX_set1_authpriv(c,k)==1 && OSSL_HPKE_encap(c,enc,&en,pk,32,info,sizeof info-1)==1 && en==32 && OSSL_HPKE_seal(c,ct,&cn,aad,an,pt,pn)==1 && cn==pn+16) ok=1;
 EVP_PKEY_free(k); OSSL_HPKE_CTX_free(c); if(!ok){OPENSSL_cleanse(ct,pn+16);OPENSSL_cleanse(enc,32);ERR_clear_error();} return ok;
}
int open_packet(const unsigned char *sk,const unsigned char *pk,const unsigned char *aad,size_t an,const unsigned char *enc,const unsigned char *ct,size_t cn,unsigned char *pt){
 EVP_PKEY *k=NULL; OSSL_HPKE_CTX *c=NULL; size_t pn; int ok=0;
 if(cn<=16 || cn>4112 || !an || an>2048) return 0;
 pn=cn-16; k=EVP_PKEY_new_raw_private_key_ex(NULL,"X25519",NULL,sk,32); c=OSSL_HPKE_CTX_new(OSSL_HPKE_MODE_AUTH,suite,OSSL_HPKE_ROLE_RECEIVER,NULL,NULL);
 if(k && c && OSSL_HPKE_CTX_set1_authpub(c,pk,32)==1 && OSSL_HPKE_decap(c,enc,32,k,info,sizeof info-1)==1 && OSSL_HPKE_open(c,pt,&pn,aad,an,ct,cn)==1 && pn==cn-16) ok=1;
 EVP_PKEY_free(k); OSSL_HPKE_CTX_free(c); if(!ok){OPENSSL_cleanse(pt,cn-16);ERR_clear_error();} return ok;
}
