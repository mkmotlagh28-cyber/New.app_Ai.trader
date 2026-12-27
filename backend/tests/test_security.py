import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import ANY

from cryptography.fernet import Fernet

from ai_trader.security import CredentialStore


class CredentialStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "credentials.sqlite3"
        self.key = Fernet.generate_key().decode("ascii")
        self.store = CredentialStore(str(self.database), self.key)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_credentials_are_encrypted_and_never_listed(self):
        self.store.save("binance", "spot", "test-api-key", "test-secret")
        self.assertEqual(
            self.store.get("binance", "spot"),
            {"api_key": "test-api-key", "secret": "test-secret"},
        )
        self.assertEqual(
            self.store.list(),
            [{
                "exchange": "binance",
                "market_type": "spot",
                "created_at": ANY,
                "permission": "read-only",
            }],
        )
        with sqlite3.connect(self.database) as connection:
            ciphertext = connection.execute(
                "SELECT encrypted_credentials FROM exchange_connections"
            ).fetchone()[0]
        self.assertNotIn(b"test-api-key", ciphertext)
        self.assertNotIn(b"test-secret", ciphertext)

    def test_delete_removes_credentials(self):
        self.store.save("lbank", "swap", "another-key", "another-secret")
        self.assertTrue(self.store.delete("lbank", "swap"))
        self.assertFalse(self.store.delete("lbank", "swap"))
        self.assertIsNone(self.store.get("lbank", "swap"))

    def test_wrong_encryption_key_cannot_read_stored_credentials(self):
        self.store.save("binance", "spot", "test-api-key", "test-secret")
        other_store = CredentialStore(
            str(self.database), Fernet.generate_key().decode("ascii")
        )
        with self.assertRaisesRegex(RuntimeError, "could not be decrypted"):
            other_store.get("binance", "spot")


if __name__ == "__main__":
    unittest.main()
