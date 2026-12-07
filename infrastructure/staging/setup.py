#!/usr/bin/env python3
"""Initialize a disposable staging host. Never overwrites existing secrets."""
import argparse
import os
import re
import secrets
from pathlib import Path

LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")

def validate_domain(domain: str, public: bool) -> str:
    if domain == "localhost" and not public:
        return domain
    parts = domain.split(".")
    if (len(domain) > 253 or len(parts) < 2 or not all(LABEL.fullmatch(p) for p in parts)
            or not parts[-1].isalpha() or parts[-1] in {"localhost", "local", "test", "invalid", "example"}):
        raise ValueError("Use a lowercase DNS hostname (or localhost for local testing)")
    return domain

def write_new(path: Path, contents: str, mode: int) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(contents)
        f.flush()
        os.fsync(f.fileno())
    path.chmod(mode)

def initialize(base: Path, domain: str, public: bool = False) -> None:
    domain = validate_domain(domain, public)
    directory = base / "secrets"
    config = base / ".env"
    if os.path.lexists(directory) or os.path.lexists(config):
        raise FileExistsError("Existing staging config or secrets; refusing to overwrite")
    directory.mkdir(mode=0o700)
    # Compose file secrets are bind mounts on a single host; directory traversal is restricted.
    # The files must be readable by the distinct non-root container users.
    directory.chmod(0o700)
    write_new(directory / "db_admin_password", secrets.token_hex(32) + "\n", 0o444)
    write_new(directory / "db_runtime_password", secrets.token_hex(32) + "\n", 0o444)
    write_new(config, f"HIWAR_DOMAIN={domain}\nHIWAR_EDGE_BIND={'0.0.0.0' if public else '127.0.0.1'}\n", 0o600)

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain", default="localhost")
    p.add_argument("--public-health", action="store_true", help="Expose only health via HTTPS on the staging host")
    args = p.parse_args()
    if os.name != "posix":
        p.error("Run on Linux/WSL; POSIX file permissions are required")
    try:
        initialize(Path(__file__).resolve().parent, args.domain, args.public_health)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    print("Staging configuration created. Messaging remains disabled.")

if __name__ == "__main__":
    main()
