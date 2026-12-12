# Student Name: Hu Zhiyun
# Admin Number: G2600342D
# Course: AN6007 Advanced Programming - AI-Assisted Investment Portfolio Management System

import csv
import datetime
import hashlib
import json
from pathlib import Path
from typing import Dict, List

from config import (
    AUDIT_LOG_TXT,
    DATA_DIR,
    MARKET_PRICES_JSON,
    TRANSACTIONS_CSV,
    TRANSACTIONS_JSON,
)
from models import Transaction


def session_data_directory(session_id: str, root_dir: Path) -> Path:
    """Return a filesystem-safe data directory dedicated to one Flet session."""
    if not session_id or not session_id.strip():
        raise ValueError("A non-empty Flet session ID is required.")
    session_hash = hashlib.sha256(session_id.strip().encode("utf-8")).hexdigest()
    return root_dir / session_hash


class FileStorageManager:
    """File-based persistence layer restricted strictly to JSON, CSV, and TXT files."""

    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.tx_json_path = data_dir / TRANSACTIONS_JSON.name
        self.prices_json_path = data_dir / MARKET_PRICES_JSON.name
        self.tx_csv_path = data_dir / TRANSACTIONS_CSV.name
        self.audit_txt_path = data_dir / AUDIT_LOG_TXT.name
        self._ensure_files_exist()

    def _ensure_files_exist(self) -> None:
        if not self.tx_json_path.exists():
            self.tx_json_path.write_text("[]", encoding="utf-8")
        if not self.prices_json_path.exists():
            self.prices_json_path.write_text("{}", encoding="utf-8")
        if not self.audit_txt_path.exists():
            self.audit_txt_path.write_text("", encoding="utf-8")

    def append_audit_log(self, action: str, detail: str) -> None:
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"{timestamp} | {action} | {detail}\n"
        try:
            with self.audit_txt_path.open("a", encoding="utf-8") as f:
                f.write(line)
        except OSError:
            pass

    def load_transactions(self) -> List[Transaction]:
        try:
            raw = self.tx_json_path.read_text(encoding="utf-8").strip()
            if not raw:
                return []
            items = json.loads(raw)
            if not isinstance(items, list):
                raise ValueError("transactions.json must contain a list.")
            transactions: List[Transaction] = []
            for item in items:
                try:
                    transactions.append(Transaction.from_dict(item))
                except (KeyError, TypeError, ValueError):
                    self.append_audit_log("WARN_SKIP_TX", f"Skipped malformed record: {item}")
            return transactions
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            self.append_audit_log("LOAD_TX_ERROR", str(exc))
            return []

    def save_transactions(self, transactions: List[Transaction]) -> None:
        payload = [tx.to_dict() for tx in transactions]
        with self.tx_json_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        self.export_transactions_csv(transactions)

    def export_transactions_csv(self, transactions: List[Transaction]) -> None:
        fieldnames = ["tx_id", "symbol", "date", "side", "quantity", "unit_price", "broker", "fee"]
        with self.tx_csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for tx in transactions:
                writer.writerow(tx.to_dict())

    def load_market_prices(self) -> Dict[str, Dict]:
        try:
            raw = self.prices_json_path.read_text(encoding="utf-8").strip()
            if not raw:
                return {}
            data = json.loads(raw)
            if not isinstance(data, dict):
                return {}
            cleaned: Dict[str, Dict] = {}
            for sym, info in data.items():
                key = str(sym).strip().upper()
                if isinstance(info, dict) and "price" in info:
                    cleaned[key] = {
                        "price": float(info["price"]),
                        "updated_at": str(info.get("updated_at", "")),
                        "source": str(info.get("source", "FileStore")),
                    }
                elif isinstance(info, (int, float)):
                    cleaned[key] = {
                        "price": float(info),
                        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "source": "FileStore",
                    }
            return cleaned
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            self.append_audit_log("LOAD_PRICE_ERROR", str(exc))
            return {}

    def save_market_prices(self, prices: Dict[str, Dict]) -> None:
        with self.prices_json_path.open("w", encoding="utf-8") as f:
            json.dump(prices, f, indent=2)
