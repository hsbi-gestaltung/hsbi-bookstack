#!/usr/bin/env bash
# Creates the Bookstack service account "Video-Konverter" (if missing), issues a new
# API token and writes it to transcoder/transcoder.env (mode 600). The token is never
# printed. Running it again issues a fresh token (old tokens stay valid until deleted
# in Bookstack: Einstellungen → Benutzer → Video-Konverter).
#
# Usage (from the repository root, with Bookstack running):
#   scripts/create-transcoder-account.sh

set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"

ENV_FILE="transcoder/transcoder.env"
TMP_LOCAL="$(mktemp)"
trap 'rm -f "$TMP_LOCAL"; docker compose exec -T bookstack rm -f /tmp/create-transcoder-account.php /tmp/transcoder-token.env >/dev/null 2>&1 || true' EXIT

docker compose cp scripts/create-transcoder-account.php bookstack:/tmp/create-transcoder-account.php
docker compose exec -T bookstack php /app/www/artisan tinker --execute='require "/tmp/create-transcoder-account.php";'
docker compose cp bookstack:/tmp/transcoder-token.env "$TMP_LOCAL"

umask 077
{
    grep -v '^BOOKSTACK_API_TOKEN_' transcoder/transcoder.env.example
    cat "$TMP_LOCAL"
} > "$ENV_FILE"
chmod 600 "$ENV_FILE"

echo "Token gespeichert in $ENV_FILE"
echo "Konverter starten: docker compose --profile transcoder up -d --build transcoder"
