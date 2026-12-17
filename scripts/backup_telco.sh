#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
root="$(pwd -P)"
destination="${1:?Indiquer un dossier privé existant, hors du dépôt}"
destination="$(cd "$destination" && pwd -P)"
case "$destination/" in "$root/"*) echo 'Choisir un dossier hors du dépôt.' >&2; exit 2;; esac
python3 - "$destination" <<'PY'
from pathlib import Path
import stat, sys
if stat.S_IMODE(Path(sys.argv[1]).stat().st_mode) != 0o700:
    raise SystemExit("Le dossier doit être en mode 700.")
PY
db="${TELCO_DB_CONTAINER:-telcochurn_mlops-accounts-db-1}"
bundle="$(mktemp -d "$destination/telco-XXXXXXXX")"
printf '%s\n' "$bundle"
docker exec "$db" pg_dump -U telco -d telco_accounts -Fc > "$bundle/accounts.dump"
paths=(artifacts reports deploy scripts params.yaml dvc.yaml dvc.lock data/raw)
for path in .dvc/cache mlruns mlartifacts data/processed workflows; do
  [[ ! -d "$path" ]] || paths+=("$path")
done
tar -czf "$bundle/project.tar.gz" "${paths[@]}"
python3 - "$bundle" <<'PY'
import sqlite3, sys
from pathlib import Path

dest = Path(sys.argv[1])
for source, name in [(Path("mlflow.db"), "mlflow.sqlite"), (Path(".venv-prefect/state/prefect.db"), "prefect.sqlite")]:
    if source.is_file():
        with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as src, sqlite3.connect(dest/name) as out:
            src.backup(out)
PY
if [[ "${TELCO_INCLUDE_PRIVATE_CONFIG:-0}" == 1 ]]; then
  cp .env "$bundle/environment.private"
  chmod 600 "$bundle/environment.private"
fi
if [[ -n "${TELCO_NODE_RED_CONTAINER:-}" ]]; then
  docker exec "$TELCO_NODE_RED_CONTAINER" tar -cz -C /data -f - . > "$bundle/node-red.tar.gz"
fi
(cd "$bundle" && for item in *; do
  [[ "$item" == SHA256SUMS ]] || shasum -a 256 "$item"
done) > "$bundle/SHA256SUMS"
