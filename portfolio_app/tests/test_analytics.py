# Student Name: Hu Zhiyun
# Admin Number: G2600342D

import unittest

from analytics import PortfolioEngine
from models import Transaction


def transaction(
    tx_id: str,
    side: str,
    quantity: float,
    price: float,
    date: str,
    fee: float = 0.0,
) -> Transaction:
    return Transaction(
        tx_id=tx_id,
        symbol="XYZ",
        date=date,
        side=side,
        quantity=quantity,
        unit_price=price,
        broker="Test",
        fee=fee,
    )


class PortfolioEngineTests(unittest.TestCase):
    def test_fifo_allocates_fees_and_keeps_remaining_lot_cost(self) -> None:
        engine = PortfolioEngine(
            [
                transaction("B1", "BUY", 10, 100, "2026-01-01", 1),
                transaction("S1", "SELL", 4, 120, "2026-01-02", 2),
            ]
        )

        trades, monthly = engine.get_realised_pnl_details()
        holding = engine.get_holdings()["XYZ"]

        self.assertAlmostEqual(trades[0].quantity_matched, 4)
        self.assertAlmostEqual(trades[0].realised_pnl, 77.6)
        self.assertEqual(monthly, {"2026-01": 77.6})
        self.assertAlmostEqual(holding.quantity, 6)
        self.assertAlmostEqual(holding.avg_cost, 100.1)

    def test_overselling_is_rejected_without_changing_ledger(self) -> None:
        buy = transaction("B1", "BUY", 10, 100, "2026-01-01")
        engine = PortfolioEngine([buy])

        with self.assertRaisesRegex(ValueError, "Insufficient XYZ holdings"):
            engine.add_transaction(transaction("S1", "SELL", 11, 110, "2026-01-02"))

        self.assertEqual(engine.transactions, [buy])

    def test_update_and_delete_cannot_leave_later_sales_uncovered(self) -> None:
        buy = transaction("B1", "BUY", 10, 100, "2026-01-01")
        sell = transaction("S1", "SELL", 8, 110, "2026-01-02")
        engine = PortfolioEngine([buy, sell])

        with self.assertRaisesRegex(ValueError, "Insufficient XYZ holdings"):
            engine.update_transaction("S1", transaction("S1", "SELL", 11, 110, "2026-01-02"))
        with self.assertRaisesRegex(ValueError, "Insufficient XYZ holdings"):
            engine.delete_transaction("B1")

        self.assertEqual(engine.transactions, [buy, sell])

    def test_recovery_accepts_multiple_purchases_and_accounts_for_fees(self) -> None:
        engine = PortfolioEngine(
            [transaction("B1", "BUY", 10, 100, "2026-01-01")],
            {"XYZ": {"price": 80}},
        )

        result = engine.simulate_recovery(
            "XYZ",
            [(2, 80), (3, 70)],
            target_sell_price=90,
            fee_per_order=1.5,
        )

        self.assertEqual(result.added_qty, 5)
        self.assertEqual(result.added_cost_total, 373)
        self.assertEqual(result.additional_units_to_breakeven, 1.3)

    def test_non_finite_transaction_values_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite numbers"):
            PortfolioEngine(
                [transaction("B1", "BUY", float("nan"), 100, "2026-01-01")]
            )


if __name__ == "__main__":
    unittest.main()
