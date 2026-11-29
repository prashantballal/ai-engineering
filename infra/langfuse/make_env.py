"""Generate the secrets for the local Langfuse stack, on your machine. Run once:

    uv run --no-project python infra/langfuse/make_env.py

Writes two git-ignored files next to this script and never prints a secret:
  .env      every password/key docker-compose.yml needs (Langfuse, Postgres, ClickHouse...)
  app.env   the three variables TrailMate's services need to send traces:
            LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL

It refuses to overwrite existing files: the database volumes keep the first passwords.
To start over: `docker compose ... down -v`, delete both files, run this again.
"""

import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    env_file, app_file = HERE / ".env", HERE / "app.env"
    existing = [p.name for p in (env_file, app_file) if p.exists()]
    if existing:
        sys.exit(f"{', '.join(existing)} already exist in {HERE}; not overwriting.")
    public_key = "pk-lf-" + secrets.token_hex(16)
    secret_key = "sk-lf-" + secrets.token_hex(16)
    compose = {
        "POSTGRES_PASSWORD": secrets.token_hex(16),
        "CLICKHOUSE_PASSWORD": secrets.token_hex(16),
        "REDIS_AUTH": secrets.token_hex(16),
        "MINIO_ROOT_PASSWORD": secrets.token_hex(16),
        "SALT": secrets.token_hex(16),
        "ENCRYPTION_KEY": secrets.token_hex(32),  # Langfuse requires exactly 64 hex characters
        "NEXTAUTH_SECRET": secrets.token_hex(32),
        "LANGFUSE_PUBLIC_KEY": public_key,
        "LANGFUSE_SECRET_KEY": secret_key,
        # example.com is reserved for examples: this is a local login, not a real mailbox.
        "LANGFUSE_INIT_USER_EMAIL": "trailmate@example.com",
        "LANGFUSE_INIT_USER_PASSWORD": secrets.token_urlsafe(18),
    }
    app = {
        "LANGFUSE_PUBLIC_KEY": public_key,
        "LANGFUSE_SECRET_KEY": secret_key,
        "LANGFUSE_BASE_URL": "http://localhost:3000",
    }
    for path, values in ((env_file, compose), (app_file, app)):
        path.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
        path.chmod(0o600)  # readable by you only (ignored on Windows)
    print(f"Wrote {env_file} and {app_file} (secrets not shown).")
    print("Langfuse login: trailmate@example.com, password = LANGFUSE_INIT_USER_PASSWORD in .env")


if __name__ == "__main__":
    main()
