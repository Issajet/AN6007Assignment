# Student Name: Hu Zhiyun
# Admin Number: G2600342D
# Course: AN6007 Advanced Programming - AI-Assisted Investment Portfolio Management System

import datetime
import math
import random
from collections import defaultdict, deque
from typing import Dict, List, Optional, Tuple

from models import HoldingSummary, RealisedTrade, RecoveryScenarioResult, Transaction


class PortfolioEngine:
    """
    In-memory portfolio analytics engine using FIFO lot queues and hash maps.

    Complexity summary for key operations (N = total transactions):
    - Add a BUY: O(1) amortised after field validation and duplicate-ID lookup.
    - Add a SELL, update, or delete: O(N log N) because the candidate ledger is
      sorted and checked to prevent selling more shares than are held.
    - FIFO, holdings, inquiry, and recovery calculations: O(N log N) because
      they reconstruct the ledger in date order.
    """

    def __init__(self, transactions: Optional[List[Transaction]] = None, prices: Optional[Dict[str, Dict]] = None) -> None:
        self.transactions: List[Transaction] = [
            self._normalise_transaction(tx) for tx in transactions
        ] if transactions else []
        self.tx_index: Dict[str, int] = {}
        self.prices: Dict[str, Dict] = dict(prices) if prices else {}
        self._validate_transaction_history(self.transactions)
        self._rebuild_index()

    @staticmethod
    def _normalise_transaction(tx: Transaction) -> Transaction:
        try:
            return Transaction(
                tx_id=str(tx.tx_id).strip(),
                symbol=str(tx.symbol).strip().upper(),
                date=str(tx.date).strip(),
                side=str(tx.side).strip().upper(),
                quantity=float(tx.quantity),
                unit_price=float(tx.unit_price),
                broker=str(tx.broker).strip() or "Other",
                fee=float(tx.fee),
            )
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid transaction record: {exc}") from exc

    @staticmethod
    def _validate_transaction_record(tx: Transaction) -> None:
        if not tx.tx_id or not tx.symbol:
            raise ValueError("Transaction ID and stock symbol are required.")
        if tx.side not in {"BUY", "SELL"}:
            raise ValueError(f"Transaction {tx.tx_id} side must be BUY or SELL.")
        try:
            if datetime.date.fromisoformat(tx.date).isoformat() != tx.date:
                raise ValueError("Date must use YYYY-MM-DD format.")
        except ValueError as exc:
            raise ValueError(f"Invalid date for transaction {tx.tx_id}: {exc}") from exc
        if not all(math.isfinite(value) for value in (tx.quantity, tx.unit_price, tx.fee)):
            raise ValueError(f"Transaction {tx.tx_id} values must be finite numbers.")
        if tx.quantity <= 0 or tx.unit_price <= 0 or tx.fee < 0:
            raise ValueError(
                f"Transaction {tx.tx_id} requires quantity and unit price > 0 "
                "and fee >= 0."
            )

    @staticmethod
    def _validate_transaction_history(transactions: List[Transaction]) -> None:
        ids = set()
        ordered = sorted(transactions, key=lambda tx: (tx.date, tx.tx_id))
        quantities_by_symbol: Dict[str, float] = defaultdict(float)

        for tx in ordered:
            PortfolioEngine._validate_transaction_record(tx)
            if tx.tx_id in ids:
                raise ValueError(f"Duplicate transaction ID: {tx.tx_id}")
            ids.add(tx.tx_id)

            if tx.side == "BUY":
                quantities_by_symbol[tx.symbol] += tx.quantity
            else:
                available = quantities_by_symbol[tx.symbol]
                if tx.quantity > available + 1e-9:
                    raise ValueError(
                        f"Insufficient {tx.symbol} holdings on {tx.date}: "
                        f"{available:g} available, {tx.quantity:g} requested."
                    )
                quantities_by_symbol[tx.symbol] -= tx.quantity

    def _rebuild_index(self) -> None:
        self.tx_index = {tx.tx_id: idx for idx, tx in enumerate(self.transactions)}

    def add_transaction(self, tx: Transaction) -> None:
        """Append a BUY in O(1); SELL additions also validate chronological holdings."""
        tx = self._normalise_transaction(tx)
        self._validate_transaction_record(tx)
        if tx.tx_id in self.tx_index:
            raise ValueError(f"Duplicate transaction ID: {tx.tx_id}")
        if tx.side == "SELL":
            self._validate_transaction_history(self.transactions + [tx])
        self.transactions.append(tx)
        self.tx_index[tx.tx_id] = len(self.transactions) - 1

    def update_transaction(self, tx_id: str, updated_tx: Transaction) -> None:
        idx = self.tx_index.get(tx_id)
        if idx is None:
            raise KeyError(f"Transaction ID not found: {tx_id}")
        updated_tx = self._normalise_transaction(updated_tx)
        candidate = list(self.transactions)
        candidate[idx] = updated_tx
        self._validate_transaction_history(candidate)
        self.transactions = candidate
        self._rebuild_index()

    def delete_transaction(self, tx_id: str) -> None:
        idx = self.tx_index.get(tx_id)
        if idx is None:
            raise KeyError(f"Transaction ID not found: {tx_id}")
        candidate = list(self.transactions)
        del candidate[idx]
        self._validate_transaction_history(candidate)
        self.transactions = candidate
        self._rebuild_index()

    def get_transactions_for_symbol(self, symbol: str) -> List[Transaction]:
        sym = symbol.strip().upper()
        return [tx for tx in self.transactions if tx.symbol == sym]

    def refresh_market_prices(self, manual_overrides: Optional[Dict[str, float]] = None, jitter_pct: float = 0.015) -> Dict[str, Dict]:
        """
        Refreshes market prices for all held/transacted symbols.
        Applies manual overrides if given, otherwise simulates realistic market tick around existing price
        (or last buy price if new) and persists timestamp.
        """
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        symbols = {tx.symbol for tx in self.transactions} | set(self.prices.keys())
        last_buy_price: Dict[str, float] = {}
        for tx in self.transactions:
            if tx.side == "BUY":
                last_buy_price[tx.symbol] = tx.unit_price

        for sym in sorted(symbols):
            if manual_overrides and sym in manual_overrides and manual_overrides[sym] > 0:
                new_price = round(float(manual_overrides[sym]), 4)
                source = "Manual-Refresh"
            else:
                base = self.prices.get(sym, {}).get("price") or last_buy_price.get(sym) or 100.0
                factor = 1.0 + random.uniform(-jitter_pct, jitter_pct)
                new_price = round(max(0.01, float(base) * factor), 4)
                source = "Market-Tick-Refresh"

            self.prices[sym] = {
                "price": new_price,
                "updated_at": now_str,
                "source": source,
            }
        return self.prices

    def _compute_fifo_state(self) -> Tuple[Dict[str, deque], List[RealisedTrade], Dict[str, float]]:
        """
        Reconstructs remaining FIFO buy lots per symbol and computes realised P&L per matched sell lot.
        Each entry in open_lots[symbol] is a dict:
          {"remaining_qty": float, "unit_price": float, "remaining_fee": float}
        """
        sorted_txs = sorted(self.transactions, key=lambda t: (t.date, t.tx_id))
        open_lots: Dict[str, deque] = defaultdict(deque)
        realised_trades: List[RealisedTrade] = []
        total_fees_by_symbol: Dict[str, float] = defaultdict(float)

        for tx in sorted_txs:
            total_fees_by_symbol[tx.symbol] += tx.fee
            if tx.side == "BUY":
                open_lots[tx.symbol].append({
                    "remaining_qty": float(tx.quantity),
                    "unit_price": float(tx.unit_price),
                    "remaining_fee": float(tx.fee),
                })
            elif tx.side == "SELL":
                qty_to_sell = float(tx.quantity)
                total_sell_qty = max(qty_to_sell, 1e-9)
                sell_fee_total = float(tx.fee)
                month_key = tx.date[:7] if len(tx.date) >= 7 else "Unknown"

                while qty_to_sell > 1e-9 and open_lots[tx.symbol]:
                    lot = open_lots[tx.symbol][0]
                    matched_qty = min(qty_to_sell, lot["remaining_qty"])

                    lot_orig_qty = max(lot["remaining_qty"], 1e-9)
                    allocated_buy_fee = lot["remaining_fee"] * (matched_qty / lot_orig_qty)
                    allocated_sell_fee = sell_fee_total * (matched_qty / total_sell_qty)

                    gross_pnl = (tx.unit_price - lot["unit_price"]) * matched_qty
                    net_pnl = gross_pnl - allocated_buy_fee - allocated_sell_fee

                    realised_trades.append(RealisedTrade(
                        sell_tx_id=tx.tx_id,
                        symbol=tx.symbol,
                        sell_date=tx.date,
                        month_key=month_key,
                        quantity_matched=round(matched_qty, 6),
                        buy_unit_price=lot["unit_price"],
                        sell_unit_price=tx.unit_price,
                        allocated_buy_fee=round(allocated_buy_fee, 4),
                        sell_fee=round(allocated_sell_fee, 4),
                        realised_pnl=round(net_pnl, 4),
                    ))

                    lot["remaining_qty"] -= matched_qty
                    lot["remaining_fee"] = max(0.0, lot["remaining_fee"] - allocated_buy_fee)
                    qty_to_sell -= matched_qty

                    if lot["remaining_qty"] <= 1e-9:
                        open_lots[tx.symbol].popleft()

        return open_lots, realised_trades, total_fees_by_symbol

    def get_holdings(self, est_sell_fee_rate: float = 0.001) -> Dict[str, HoldingSummary]:
        """
        Computes current holdings for symbols with positive remaining quantity.
        Break-even selling price accounts for remaining buy cost + estimated exit fee rate.
        """
        open_lots, _, _ = self._compute_fifo_state()
        holdings: Dict[str, HoldingSummary] = {}

        for symbol, lots in sorted(open_lots.items()):
            total_qty = sum(lot["remaining_qty"] for lot in lots)
            if total_qty <= 1e-9:
                continue

            total_cost_with_fees = sum(
                lot["remaining_qty"] * lot["unit_price"] + lot["remaining_fee"]
                for lot in lots
            )
            avg_cost = total_cost_with_fees / total_qty
            market_price = float(self.prices.get(symbol, {}).get("price", avg_cost))
            market_value = total_qty * market_price
            unrealised_pnl = market_value - total_cost_with_fees
            unrealised_pnl_pct = (unrealised_pnl / total_cost_with_fees * 100.0) if total_cost_with_fees > 0 else 0.0

            denom = max(1.0 - est_sell_fee_rate, 1e-6)
            break_even_price = avg_cost / denom

            holdings[symbol] = HoldingSummary(
                symbol=symbol,
                quantity=round(total_qty, 4),
                avg_cost=round(avg_cost, 4),
                market_price=round(market_price, 4),
                market_value=round(market_value, 2),
                unrealised_pnl=round(unrealised_pnl, 2),
                unrealised_pnl_pct=round(unrealised_pnl_pct, 2),
                break_even_price=round(break_even_price, 4),
            )

        return holdings

    def get_realised_pnl_details(self) -> Tuple[List[RealisedTrade], Dict[str, float]]:
        _, realised_trades, _ = self._compute_fifo_state()
        monthly_pnl: Dict[str, float] = defaultdict(float)
        for trade in realised_trades:
            monthly_pnl[trade.month_key] = round(monthly_pnl[trade.month_key] + trade.realised_pnl, 2)
        sorted_monthly = dict(sorted(monthly_pnl.items()))
        return realised_trades, sorted_monthly

    def inquire_stock(self, symbol: str, est_sell_fee_rate: float = 0.001) -> Optional[Dict]:
        sym = symbol.strip().upper()
        holdings = self.get_holdings(est_sell_fee_rate=est_sell_fee_rate)
        holding = holdings.get(sym)
        tx_history = self.get_transactions_for_symbol(sym)

        if holding is None and not tx_history:
            return None

        current_price = float(self.prices.get(sym, {}).get("price", holding.avg_cost if holding else 0.0))
        qty = holding.quantity if holding else 0.0
        avg_cost = holding.avg_cost if holding else 0.0
        unrealised_pnl = holding.unrealised_pnl if holding else 0.0
        break_even_price = holding.break_even_price if holding else None

        return {
            "symbol": sym,
            "current_market_price": round(current_price, 4),
            "total_units_held": round(qty, 4),
            "average_acquisition_cost": round(avg_cost, 4),
            "current_unrealised_pnl": round(unrealised_pnl, 2),
            "break_even_selling_price": break_even_price,
            "transaction_count": len(tx_history),
            "transactions": tx_history,
        }

    def simulate_recovery(
        self,
        symbol: str,
        future_purchases: List[Tuple[float, float]],
        target_sell_price: float,
        fee_per_order: float = 1.50,
    ) -> RecoveryScenarioResult:
        """
        What-If recovery analysis:
        future_purchases is a list of (quantity, purchase_price) tuples.
        Computes revised average cost, projected profit/loss at target selling price,
        and additional units required at the latest hypothetical purchase price to reach break-even
        (if currently in unrealised loss and latest purchase price < current avg cost).
        """
        sym = symbol.strip().upper()
        if not sym:
            raise ValueError("A stock symbol is required for recovery analysis.")
        if not future_purchases:
            raise ValueError("Enter at least one hypothetical purchase.")
        if not math.isfinite(float(target_sell_price)) or target_sell_price <= 0:
            raise ValueError("Target selling price must be a finite positive number.")
        if not math.isfinite(float(fee_per_order)) or fee_per_order < 0:
            raise ValueError("Order fee must be a finite non-negative number.")

        holdings = self.get_holdings()
        current = holdings.get(sym)

        curr_qty = current.quantity if current else 0.0
        curr_avg_cost = current.avg_cost if current else 0.0
        curr_price = float(self.prices.get(sym, {}).get("price", curr_avg_cost if curr_avg_cost > 0 else 100.0))
        curr_total_cost = curr_qty * curr_avg_cost

        added_qty = 0.0
        added_cost_total = 0.0
        last_buy_price = curr_price
        for qty, price in future_purchases:
            if not math.isfinite(float(qty)) or not math.isfinite(float(price)) or qty <= 0 or price <= 0:
                raise ValueError("Every hypothetical purchase needs a finite positive quantity and price.")
            added_qty += float(qty)
            added_cost_total += float(qty) * float(price) + float(fee_per_order)
            last_buy_price = float(price)

        revised_qty = curr_qty + added_qty
        revised_total_cost = curr_total_cost + added_cost_total
        revised_avg_cost = (revised_total_cost / revised_qty) if revised_qty > 0 else 0.0

        # Projected P&L if selling entire revised position at target_sell_price
        gross_proceeds = revised_qty * float(target_sell_price)
        exit_fee = fee_per_order if revised_qty > 0 else 0.0
        projected_pnl = gross_proceeds - revised_total_cost - exit_fee

        # A further buy is one order and the full position incurs one exit fee.
        deficit = revised_total_cost + exit_fee + fee_per_order - revised_qty * float(target_sell_price)
        additional_units: Optional[float] = 0.0
        if deficit > 1e-6:
            spread = float(target_sell_price) - last_buy_price
            if spread > 1e-6:
                additional_units = math.ceil((deficit / spread) * 100 - 1e-9) / 100
            else:
                additional_units = None  # Cannot reach break-even at target price with non-positive spread

        return RecoveryScenarioResult(
            symbol=sym,
            current_qty=round(curr_qty, 4),
            current_avg_cost=round(curr_avg_cost, 4),
            current_price=round(curr_price, 4),
            added_qty=round(added_qty, 4),
            added_cost_total=round(added_cost_total, 2),
            revised_qty=round(revised_qty, 4),
            revised_avg_cost=round(revised_avg_cost, 4),
            target_sell_price=round(float(target_sell_price), 4),
            projected_pnl_at_target=round(projected_pnl, 2),
            additional_units_to_breakeven=additional_units,
        )

    def get_portfolio_overview(self) -> Dict[str, float]:
        holdings = self.get_holdings()
        realised_trades, _ = self.get_realised_pnl_details()

        total_market_value = sum(h.market_value for h in holdings.values())
        total_unrealised_pnl = sum(h.unrealised_pnl for h in holdings.values())
        total_realised_pnl = sum(t.realised_pnl for t in realised_trades)
        total_cost_basis = total_market_value - total_unrealised_pnl
        total_return_pct = ((total_unrealised_pnl + total_realised_pnl) / total_cost_basis * 100.0) if total_cost_basis > 0 else 0.0

        return {
            "total_market_value": round(total_market_value, 2),
            "total_unrealised_pnl": round(total_unrealised_pnl, 2),
            "total_realised_pnl": round(total_realised_pnl, 2),
            "total_net_pnl": round(total_unrealised_pnl + total_realised_pnl, 2),
            "total_return_pct": round(total_return_pct, 2),
            "active_positions": len(holdings),
            "total_transactions": len(self.transactions),
        }
