#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s BACKUP.dump TARGET_DATABASE_NAME\n' "$0" >&2
    exit 64
fi

: "${RESTORE_DATABASE_URL:?Set RESTORE_DATABASE_URL to the target PostgreSQL URL}"

backup_file="$1"
confirmed_database="$2"
target_database="$(
    python - "$RESTORE_DATABASE_URL" <<'PY'
import sys
from urllib.parse import unquote, urlsplit

database = unquote(urlsplit(sys.argv[1]).path.lstrip("/"))
if not database:
    raise SystemExit("RESTORE_DATABASE_URL must include a database name")
print(database)
PY
)"

if [ "$confirmed_database" != "$target_database" ]; then
    printf 'Refusing restore: target URL is database "%s", not "%s".\n' \
        "$target_database" "$confirmed_database" >&2
    exit 65
fi

if [ ! -r "$backup_file" ]; then
    printf 'Backup file is not readable: %s\n' "$backup_file" >&2
    exit 66
fi

printf 'Restoring %s into database "%s"; existing objects may be replaced.\n' \
    "$backup_file" "$target_database"
pg_restore \
    --exit-on-error \
    --clean \
    --if-exists \
    --no-owner \
    --no-acl \
    --dbname="$RESTORE_DATABASE_URL" \
    "$backup_file"
