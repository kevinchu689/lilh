# Install Notes

## Local MVP

1. Create a virtual environment.
2. Install dependencies from `requirements-mvp.txt`.
3. Copy `.env.example` to `.env` and fill secrets manually.
4. Run `python3 -m wellness.main`.

## Hardened Host Migration

1. Provision Debian on a Mini PC, Raspberry Pi, or NAS VM.
2. Enable LUKS and encrypted swap during OS setup.
3. Create a dedicated `wellness` user with no shell password login.
4. Copy the project to `/opt/lilP`.
5. Mount the encrypted photo store before starting the service.
6. Install the systemd unit from `deploy/systemd/wellness.service`.
7. Apply egress controls after confirming the allowlist addresses.

Use the full `requirements.txt` only on a Python 3.12-compatible target where SQLCipher and the local AI dependencies are supported.

## Secrets

- `TELEGRAM_BOT_TOKEN`
- `OWNER_CHAT_ID`
- `SQLCIPHER_KEY`
- `GOCRYPTFS_PASSPHRASE`
- `ANTHROPIC_API_KEY`

Use `.env` for local MVP only. Move to `systemd-creds` or age-encrypted files when migrating to a long-running host.
