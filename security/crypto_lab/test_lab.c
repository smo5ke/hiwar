#include "hiwar_lab.h"
#include <stdio.h>
#include <string.h>
#include <openssl/crypto.h>
#include <openssl/rand.h>
static int total=0, failures=0;
#define CHECK(name,cond) do { ++total; if (cond) printf("PASS %s\n",name); else { ++failures; printf("FAIL %s\n",name); } } while(0)
static int contains(const unsigned char *hay,size_t n,const unsigned char *needle,size_t k) {
    for (size_t i=0;i+k<=n;i++) if (!memcmp(hay+i,needle,k)) return 1;
    return 0;
}
static int good(const hw_identity *r,const hw_identity *s,const hw_packet *p,hw_replay *seen,const unsigned char *expected,size_t n) {
    unsigned char out[HW_MAX]; size_t len=0;
    int ok=hw_open(r,s->public_key,p,seen,out,sizeof out,&len) && len==n && !memcmp(out,expected,n);
    OPENSSL_cleanse(out,sizeof out); return ok;
}
static int bad(const hw_identity *r,const hw_identity *s,const hw_packet *p,hw_replay *seen,size_t cap) {
    unsigned char out[HW_MAX]; size_t len=42, before=seen->count; memset(out,0xFF,sizeof out);
    if (hw_open(r,s->public_key,p,seen,out,cap,&len) || len || seen->count!=before) return 0;
    for (size_t i=0;i<cap;i++) if (out[i]) return 0;
    return 1;
}
int main(void) {
    hw_identity a={0},b={0},eve={0}; hw_packet p={0},q={0},x={0}; hw_replay seen={0},reverse={0}, fresh={0};
    const unsigned char msg[]="مرحبا من حوار | synthetic test message"; size_t n=sizeof msg-1;
    unsigned char bulk[HW_MAX]; memset(bulk,0xA5,sizeof bulk);
    printf("Runtime: %s\n",OpenSSL_version(OPENSSL_VERSION));
    if (!hw_identity_new(&a)||!hw_identity_new(&b)||!hw_identity_new(&eve)) { fprintf(stderr,"Key setup failed\n"); failures++; goto end; }
    CHECK("distinct identities",memcmp(a.public_key,b.public_key,HW_PUB)!=0);
    if (!hw_seal(&a,b.public_key,msg,n,&p)) { fprintf(stderr,"Seal setup failed\n"); failures++; goto end; }
    CHECK("ciphertext length",p.length==n+HW_TAG);
    CHECK("relay fixture has no literal message",!contains((const unsigned char *)&p,sizeof p,msg,n));
    CHECK("wrong recipient rejected",bad(&eve,&a,&p,&fresh,HW_MAX));
    CHECK("wrong pinned sender rejected",bad(&b,&eve,&p,&fresh,HW_MAX));
    x=p; x.ciphertext[0]^=1; CHECK("modified ciphertext rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.ciphertext[x.length-1]^=1; CHECK("modified tag rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.enc[0]^=1; CHECK("modified encapsulation rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.header[1]^=1; CHECK("modified authenticated ID rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.header[0]=2; CHECK("unknown version rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.header[1+HW_ID+HW_PUB]^=1; CHECK("modified recipient rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.length--; CHECK("truncated ciphertext rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.length=HW_TAG-1; CHECK("undersized packet rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    x=p; x.length=HW_MAX+HW_TAG+1; CHECK("oversized packet rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    CHECK("insufficient output capacity rejected",bad(&b,&a,&p,&fresh,n-1));
    hw_identity impostor=eve; /* borrowed private key; do not free twice */
    memcpy(impostor.public_key,a.public_key,HW_PUB);
    CHECK("forged sender rejected even with matching authenticated header",hw_seal(&impostor,b.public_key,msg,n,&x) && bad(&b,&a,&x,&fresh,HW_MAX));
    CHECK("auth failures do not poison replay state",fresh.count==0);
    CHECK("Arabic and English roundtrip after failures",good(&b,&a,&p,&seen,msg,n));
    CHECK("same packet replay rejected",bad(&b,&a,&p,&seen,HW_MAX));
    CHECK("same plaintext gets distinct encapsulation and ciphertext",hw_seal(&a,b.public_key,msg,n,&q) && memcmp(p.enc,q.enc,HW_PUB)!=0 && memcmp(p.ciphertext,q.ciphertext,p.length)!=0);
    CHECK("second message decrypts",good(&b,&a,&q,&seen,msg,n));
    CHECK("out-of-order independent lab envelopes",good(&b,&a,&q,&fresh,msg,n)&&good(&b,&a,&p,&fresh,msg,n));
    CHECK("reverse direction",hw_seal(&b,a.public_key,msg,n,&x)&&good(&a,&b,&x,&reverse,msg,n));
    CHECK("empty message rejected by lab policy",!hw_seal(&a,b.public_key,msg,0,&x)&&x.length==0);
    x=p; x.length=HW_TAG; CHECK("empty ciphertext payload rejected",bad(&b,&a,&x,&fresh,HW_MAX));
    CHECK("maximum binary payload",hw_seal(&a,b.public_key,bulk,sizeof bulk,&x)&&good(&b,&a,&x,&seen,bulk,sizeof bulk));
    CHECK("oversized plaintext rejected",!hw_seal(&a,b.public_key,bulk,sizeof bulk+1,&x)&&x.length==0);
    int stress=1;
    for (int i=0;i<100;i++) { if (RAND_bytes(bulk,128)!=1||!hw_seal(&a,b.public_key,bulk,128,&x)||!good(&b,&a,&x,&seen,bulk,128)) {stress=0;break;} }
    CHECK("100 random binary roundtrips",stress);
    fresh.count=HW_REPLAY_CAP; CHECK("full replay cache fails closed",bad(&b,&a,&q,&fresh,HW_MAX));
    /* Demonstrate a documented limitation, not a security property. */
    memset(&fresh,0,sizeof fresh); CHECK("known limitation: replay after state reset is accepted",good(&b,&a,&p,&fresh,msg,n));
    CHECK("ML-KEM-768 separate encapsulation roundtrip",hw_mlkem_probe(0));
    CHECK("ML-KEM-768 modified ciphertext yields different secret",hw_mlkem_probe(1));
end:
    hw_identity_free(&a);hw_identity_free(&b);hw_identity_free(&eve);OPENSSL_cleanse(bulk,sizeof bulk);
    printf("RESULT %d/%d assertions passed; %d failures\n",total-failures,total,failures); return failures?1:0;
}
