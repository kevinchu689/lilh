#!/usr/bin/env bash
set -euo pipefail

USER_NAME="${1:-wellness}"

echo "Testing loopback access"
sudo -u "${USER_NAME}" curl --fail --silent --show-error https://api.telegram.org >/dev/null

if sudo -u "${USER_NAME}" curl --fail --silent --show-error https://example.com >/dev/null; then
  echo "Unexpected egress to example.com was allowed" >&2
  exit 1
fi

echo "Egress allowlist looks active"
