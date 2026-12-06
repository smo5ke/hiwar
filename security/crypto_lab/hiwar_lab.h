/* Local research harness only. Not a messaging protocol or Android provider. */
#ifndef HIWAR_LAB_H
#define HIWAR_LAB_H
#include <stddef.h>
#include <stdint.h>
#include <openssl/evp.h>
#define HW_MAX 4096u
#define HW_TAG 16u
#define HW_PUB 32u
#define HW_ID 16u
#define HW_REPLAY_CAP 256u
#define HW_HEADER (1u + HW_ID + 2u * HW_PUB)
typedef struct { EVP_PKEY *private_key; unsigned char public_key[HW_PUB]; } hw_identity;
typedef struct {
    unsigned char header[HW_HEADER]; /* version, message ID, sender pub, recipient pub */
    unsigned char enc[HW_PUB];
    unsigned char ciphertext[HW_MAX+HW_TAG];
    size_t length;
} hw_packet;
typedef struct { unsigned char ids[HW_REPLAY_CAP][HW_ID]; size_t count; } hw_replay;
int hw_identity_new(hw_identity *identity);
void hw_identity_free(hw_identity *identity);
int hw_seal(const hw_identity *sender, const unsigned char recipient[HW_PUB],
            const unsigned char *plain, size_t len, hw_packet *out);
/* expected_sender is an independently verified/pinned public key, never from packet. */
int hw_open(const hw_identity *recipient, const unsigned char expected_sender[HW_PUB],
            const hw_packet *packet, hw_replay *seen, unsigned char *plain,
            size_t capacity, size_t *out_len);
int hw_mlkem_probe(int tamper);
#endif
