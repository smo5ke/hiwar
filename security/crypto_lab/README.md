# HIWAR | حوار — cryptographic laboratory

**Research only — never deploy or use for real private messages.** The C harness calls OpenSSL's published HPKE implementation; it is not a production messaging protocol, Android JNI module, or replacement for Signal.

## Reproduce
Linux with a C11 compiler, Bash, pkg-config and OpenSSL development headers and runtime >= 3.5 (use a maintained, patched release). Python 3 is needed only for the architecture tests. From the repository root:

```sh
./scripts/test_crypto_lab.sh
SANITIZE=1 ./scripts/test_crypto_lab.sh
python3 -m unittest discover -s tests -v
```

No network, keys on disk, or third-party service needed for these tests. Temporary binaries are removed automatically. On Windows use a suitable WSL Linux environment with compatible OpenSSL; Windows/Android builds not tested. The lab does not include a downloadable APK.

## What happens
- Three synthetic identities are generated in memory. Each encryption creates a fresh OpenSSL HPKE Auth context: DHKEM(X25519, HKDF-SHA256), HKDF-SHA256, AES-256-GCM. OpenSSL manages the cryptographic key schedule and nonce. No primitives implemented here.
- The sender uses the independently pinned recipient public key; receiver uses independently pinned sender public key. The lab assumes this trust has already been established, and does not provide enrollment or identity verification UI.
- Header (version byte, random 16-byte message ID, two public keys) is authenticated as associated data. The mock relay fixture is only the packet struct, with encapsulation and ciphertext. This is not a standardized wire encoding and must not be used over the network.
- Receiver validates bounds, version, pinned identities and authentication before returning plaintext or committing replay state. Empty messages are rejected by explicit lab policy. Payload limit is 4096 bytes; binary data supported.
- In-memory replay cache has 256 slots and fails closed when full. It is single-threaded and deliberately non-persistent. A reset allows replay; the test demonstrates that limitation.
- The separate ML-KEM-768 EVP probe tests encapsulation using a public-only key and decapsulation using the private key. Correct ciphertext produces matching secrets; a modified ciphertext produces a different secret (implicit rejection). It does not establish authenticated sessions, and it is not integrated into the HPKE test.

## Security boundaries
HPKE Auth does not offer recipient-compromise forward secrecy, post-compromise recovery, post-quantum confidentiality in this classical suite, or a ratchet. Recipient key compromise can also undermine sender authentication. An attacker with endpoint access can read plaintext. The public header and lengths expose metadata. Keys are released and local buffers cleansed where possible, but process-memory erasure is not proven. No persistent replay defense, authenticated key distribution, group protocol, Android Keystore, networking, server deployment, or independent audit exists. No production fallback is allowed to this lab. It is not a new cryptographic protocol proposal.

## References
- RFC 9180: https://www.rfc-editor.org/rfc/rfc9180.html
- OpenSSL HPKE: https://docs.openssl.org/3.5/man3/OSSL_HPKE_CTX_new/
- OpenSSL ML-KEM: https://docs.openssl.org/3.5/man7/EVP_KEM-ML-KEM/
