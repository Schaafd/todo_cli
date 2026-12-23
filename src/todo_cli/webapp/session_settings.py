"""Local defaults shared by the two optional, separately deployed web services."""

import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from ..safe_files import checked_database


def signing_key(variable: str, algorithm: str) -> str:
    """Use an independent process key unless the operator supplied a persistent one."""
    sizes = {"HS256": 32, "HS384": 48, "HS512": 64}
    if algorithm not in sizes:
        raise ValueError("Select HS256, HS384 or HS512 for the web session algorithm.")
    value = os.environ.get(variable)
    if value is None:
        return secrets.token_urlsafe(64)
    if len(value.strip().encode("utf-8")) < sizes[algorithm]:
        raise ValueError(f"{variable} needs at least {sizes[algorithm]} random bytes for {algorithm}.")
    return value


def account_database(directory: Path, *, api: bool) -> Path:
    """Keep existing users on their original schema and separate new API installs.

    Both services used webapp.db with incompatible user IDs and session columns.
    Inspect a legacy file read-only. Never migrate it or replace either version.
    """
    legacy = directory / "webapp.db"
    separate = directory / ("webapp-api.db" if api else "webapp-ui.db")
    checked_database(legacy)
    checked_database(separate)
    if separate.exists():
        return separate
    if legacy.is_file():
        with closing(sqlite3.connect(legacy.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            fields = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
        if "token_hash" in fields:
            return legacy if api else separate
    return separate if api else legacy
