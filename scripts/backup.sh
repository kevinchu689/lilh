#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="${1:-/opt/lilP}"
BACKUP_DIR="${2:-${ROOT_DIR}/backups}"
STAMP="$(date +%Y%m%d-%H%M%S)"
TMP_DIR="$(mktemp -d)"
DB_PATH="${ROOT_DIR}/data/wellness.db"
ARCHIVE_PATH="${BACKUP_DIR}/wellness-${STAMP}.tar"

mkdir -p "${BACKUP_DIR}"

sqlite3 "${DB_PATH}" ".backup '${TMP_DIR}/wellness.db'"
cp -R "${ROOT_DIR}/data/logs" "${TMP_DIR}/logs"

tar -C "${TMP_DIR}" -cf "${ARCHIVE_PATH}" .

if [[ -n "${AGE_RECIPIENT:-}" ]]; then
  age -r "${AGE_RECIPIENT}" -o "${ARCHIVE_PATH}.age" "${ARCHIVE_PATH}"
  rm -f "${ARCHIVE_PATH}"
fi

rm -rf "${TMP_DIR}"
