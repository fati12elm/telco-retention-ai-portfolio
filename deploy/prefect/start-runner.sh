#!/bin/sh
set -eu

mkdir -p /runner-data/incoming \
         /runner-data/monthly \
         /runner-data/node-red

chown -R telco:telco /runner-data

export HOME=/home/telco

echo "=== Stockage persistant Prefect initialise ==="

exec setpriv \
    --reuid=10001 \
    --regid="$(id -g telco)" \
    --init-groups \
    "$@"
