from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class CredentialStore:
    def __init__(self, path: str | None = None, encryption_key: str | None = None):
        key = encryption_key or os.environ.get("AIGENT_ENCRYPTION_KEY")
        if not key:
            raise RuntimeError("Exchange connection storage is not configured on this server")
        try:
            self._cipher = Fernet(key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as error:
            raise RuntimeError("Server encryption key is invalid") from error

        self.path = Path(path or os.environ.get(
            "AIGENT_DATABASE_PATH",
            str(Path.home() / ".aigent" / "aigent.sqlite3"),
        ))
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS exchange_connections (
                    exchange TEXT NOT NULL,
                    market_type TEXT NOT NULL,
                    encrypted_credentials BLOB NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (exchange, market_type)
                )
                """
            )
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def save(self, exchange: str, market_type: str, api_key: str, secret: str) -> None:
        import json

        encrypted = self._cipher.encrypt(
            json.dumps({"api_key": api_key, "secret": secret}).encode("utf-8")
        )
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO exchange_connections (exchange, market_type, encrypted_credentials)
                VALUES (?, ?, ?)
                ON CONFLICT(exchange, market_type)
                DO UPDATE SET encrypted_credentials = excluded.encrypted_credentials,
                              created_at = CURRENT_TIMESTAMP
                """,
                (exchange, market_type, encrypted),
            )

    def get(self, exchange: str, market_type: str) -> dict[str, str] | None:
        import json

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT encrypted_credentials FROM exchange_connections
                WHERE exchange = ? AND market_type = ?
                """,
                (exchange, market_type),
            ).fetchone()
        if row is None:
            return None
        try:
            credentials = json.loads(self._cipher.decrypt(row["encrypted_credentials"]))
        except (InvalidToken, ValueError) as error:
            raise RuntimeError("Stored exchange credentials could not be decrypted") from error
        if not isinstance(credentials, dict):
            raise RuntimeError("Stored exchange credentials are invalid")
        return credentials

    def list(self) -> list[dict[str, str]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT exchange, market_type, created_at
                FROM exchange_connections
                ORDER BY exchange, market_type
                """
            ).fetchall()
        return [
            {
                "exchange": row["exchange"],
                "market_type": row["market_type"],
                "created_at": row["created_at"],
                "permission": "read-only",
            }
            for row in rows
        ]

    def delete(self, exchange: str, market_type: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM exchange_connections
                WHERE exchange = ? AND market_type = ?
                """,
                (exchange, market_type),
            )
        return cursor.rowcount > 0

