# Student Name: Hu Zhiyun
# Admin Number: G2600342D
# Course: AN6007 Advanced Programming - AI-Assisted Investment Portfolio Management System

from dataclasses import dataclass, asdict
from typing import Dict, List, Optional


@dataclass
class Transaction:
    tx_id: str
    symbol: str
    date: str  # YYYY-MM-DD
    side: str  # BUY or SELL
    quantity: float
    unit_price: float
    broker: str
    fee: float = 0.0

    def to_dict(self) -> Dict:
        return asdict(self)

    @staticmethod
    def from_dict(data: Dict) -> "Transaction":
        return Transaction(
            tx_id=str(data["tx_id"]).strip(),
            symbol=str(data["symbol"]).strip().upper(),
            date=str(data["date"]).strip(),
            side=str(data["side"]).strip().upper(),
            quantity=float(data["quantity"]),
            unit_price=float(data["unit_price"]),
            broker=str(data.get("broker", "Other")).strip() or "Other",
            fee=float(data.get("fee", 0.0) or 0.0),
        )


@dataclass
class HoldingSummary:
    symbol: str
    quantity: float
    avg_cost: float
    market_price: float
    market_value: float
    unrealised_pnl: float
    unrealised_pnl_pct: float
    break_even_price: Optional[float]


@dataclass
class RealisedTrade:
    sell_tx_id: str
    symbol: str
    sell_date: str
    month_key: str  # YYYY-MM
    quantity_matched: float
    buy_unit_price: float
    sell_unit_price: float
    allocated_buy_fee: float
    sell_fee: float
    realised_pnl: float


@dataclass
class RecoveryScenarioResult:
    symbol: str
    current_qty: float
    current_avg_cost: float
    current_price: float
    added_qty: float
    added_cost_total: float
    revised_qty: float
    revised_avg_cost: float
    target_sell_price: float
    projected_pnl_at_target: float
    additional_units_to_breakeven: Optional[float]
