#!/usr/bin/env bash
set -euo pipefail

app_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
database=${BOOKSHOP_DATABASE:-book_shop}
port=${BOOKSHOP_PORT:-5432}
if [[ ! $port =~ ^[0-9]{1,5}$ ]] || ((10#$port < 1 || 10#$port > 65535)); then
    printf '%s\n' 'Укажите корректный BOOKSHOP_PORT.' >&2
    exit 1
fi

sudo -v
psql_admin=(sudo -u postgres psql -X --no-password -h /var/run/postgresql -p "$port"
            --dbname="$database" -v ON_ERROR_STOP=1)
schema=$("${psql_admin[@]}" -Atc "SELECT to_regclass('public.\"Книга\"') IS NOT NULL
                                  AND to_regclass('public.\"Заказ\"') IS NOT NULL")
if [[ $schema != t ]]; then
    printf 'База %s на порту %s не содержит исходные таблицы BookShop.\n' "$database" "$port" >&2
    exit 1
fi

umask 077
backup_dir="${XDG_DATA_HOME:-$HOME/.local/share}/bookshop-backups"
mkdir -p -- "$backup_dir"
backup=$(mktemp "$backup_dir/bookshop-before-update.XXXXXXXX.dump")
# The invoking user owns the backup and opens the file before sudo runs pg_dump.
# shellcheck disable=SC2024
sudo -u postgres pg_dump -h /var/run/postgresql -p "$port" --dbname="$database" --format=custom > "$backup"
pg_restore --list "$backup" >/dev/null
printf 'Снимок исходной базы сохранён в %s\n' "$backup"

{
    printf '%s\n' 'SELECT pg_advisory_lock(214553762);'
    for migration in "$app_dir"/source/database/0[0-9][0-9]_*.sql; do
        printf '\n\\echo Миграция %s\n' "${migration##*/}"
        cat -- "$migration"
    done
} | "${psql_admin[@]}"

printf 'База %s обновлена на порту %s.\n' "$database" "$port"
