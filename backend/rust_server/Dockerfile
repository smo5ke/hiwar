# Staging only: rolling base tags and unresolved lock are not a production supply-chain approval.
FROM rust:1-bookworm AS builder
WORKDIR /build
COPY Cargo.* ./
COPY src ./src
COPY migrations ./migrations
RUN if [ -f Cargo.lock ]; then cargo build --locked --release --bin hiwar-foundation; \
    else cargo build --release --bin hiwar-foundation; fi

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 hiwar && useradd --uid 10001 --gid 10001 --no-create-home hiwar
COPY --from=builder /build/target/release/hiwar-foundation /usr/local/bin/hiwar-foundation
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/hiwar-foundation"]
