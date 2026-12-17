#!/usr/bin/env bash
set -euo pipefail
umask 077
bundle="$(cd "${1:?Indiquer le dossier de sauvegarde}" && pwd -P)"
(cd "$bundle" && shasum -a 256 -c SHA256SUMS)
name="telco-restore-$(date +%s)-$$"
docker run -d --name "$name" --network none --tmpfs /var/lib/postgresql/data:rw,mode=0700 \
  -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_USER=telco -e POSTGRES_DB=telco_accounts postgres:17.7-alpine >/dev/null
trap 'docker rm -f "$name" >/dev/null' EXIT
for ((i=0;i<40;i++)); do
  if docker exec "$name" pg_isready -q -U telco -d telco_accounts -h 127.0.0.1; then break; fi
  sleep 1
done
docker exec -i "$name" pg_restore -U telco -d telco_accounts --exit-on-error --single-transaction --no-owner --no-privileges < "$bundle/accounts.dump"
sql="select 'comptes',count(*) from users union all select 'liaisons Google',count(*) from oidc_identities union all select 'liaisons orphelines',count(*) from oidc_identities i left join users u on u.id=i.user_id where u.id is null;"
docker exec "$name" psql -v ON_ERROR_STOP=1 -XAt -U telco -d telco_accounts -c "$sql"
