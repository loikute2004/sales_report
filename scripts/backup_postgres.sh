#!/bin/sh
set -eu

: "${DATABASE_URL:?Set DATABASE_URL to the external PostgreSQL connection URL}"

backup_dir="${BACKUP_DIR:-backups}"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_file="${1:-$backup_dir/ticketdesk-$timestamp.dump}"

if [ -e "$backup_file" ]; then
    printf 'Refusing to overwrite existing backup: %s\n' "$backup_file" >&2
    exit 73
fi

umask 077
mkdir -p "$(dirname "$backup_file")"
pg_dump \
    --format=custom \
    --no-owner \
    --no-acl \
    --dbname="$DATABASE_URL" \
    --file="$backup_file"
pg_restore --list "$backup_file" >/dev/null

printf 'Backup created and archive index verified: %s\n' "$backup_file"
