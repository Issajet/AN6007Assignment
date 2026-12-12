# Student Name: Hu Zhiyun
# Admin Number: G2600342D
# Course: AN6007 Advanced Programming - AI-Assisted Investment Portfolio Management System

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"

TRANSACTIONS_JSON = DATA_DIR / "transactions.json"
MARKET_PRICES_JSON = DATA_DIR / "market_prices.json"
TRANSACTIONS_CSV = DATA_DIR / "transactions_export.csv"
AUDIT_LOG_TXT = DATA_DIR / "audit_log.txt"

APP_TITLE = "SoloPulse Portfolio — AI-Assisted Investment Management"
DEFAULT_BROKERS = ["Moomoo", "Syfe", "Longbridge", "Interactive Brokers", "Tiger Brokers", "DBS Vickers", "Other"]
