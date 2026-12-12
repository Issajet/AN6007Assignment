# Student Name: Hu Zhiyun
# Admin Number: G2600342D

import tempfile
import unittest
from pathlib import Path

from models import Transaction
from storage import FileStorageManager, session_data_directory


class SessionStorageIsolationTests(unittest.TestCase):
    def test_sessions_use_different_directories_and_transaction_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first_dir = session_data_directory("session-one", root)
            second_dir = session_data_directory("session-two", root)
            first_storage = FileStorageManager(first_dir)
            second_storage = FileStorageManager(second_dir)

            first_storage.save_transactions(
                [
                    Transaction(
                        tx_id="PRIVATE_TX",
                        symbol="XYZ",
                        date="2026-01-01",
                        side="BUY",
                        quantity=1,
                        unit_price=10,
                        broker="Test",
                    )
                ]
            )

            self.assertNotEqual(first_dir, second_dir)
            self.assertNotIn("session-one", str(first_dir))
            self.assertEqual(len(first_storage.load_transactions()), 1)
            self.assertEqual(second_storage.load_transactions(), [])

    def test_empty_session_id_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaisesRegex(ValueError, "session ID"):
                session_data_directory(" ", Path(temp_dir))


if __name__ == "__main__":
    unittest.main()
