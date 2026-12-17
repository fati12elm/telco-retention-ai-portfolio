FROM debian:bookworm-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    postfix opendkim ca-certificates && rm -rf /var/lib/apt/lists/*
COPY entrypoint.sh /usr/local/bin/telco-postfix
ENTRYPOINT ["/usr/local/bin/telco-postfix"]
HEALTHCHECK --interval=15s --timeout=5s --retries=4 CMD postfix status && kill -0 "$(cat /run/telco-dkim/opendkim.pid)"
