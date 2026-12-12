# Student Name: Hu Zhiyun
# Admin Number: G2600342D
# Course: AN6007 Advanced Programming - AI-Assisted Investment Portfolio Management System

import datetime
import os
from pathlib import Path
from typing import Optional

import flet as ft

from analytics import PortfolioEngine
from config import APP_TITLE, DATA_DIR, DEFAULT_BROKERS
from copilot import CopilotError, InvestmentCopilot
from models import Transaction
from storage import FileStorageManager, session_data_directory


def main(page: ft.Page) -> None:
    page.title = APP_TITLE
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 20
    page.scroll = ft.ScrollMode.AUTO

    session_isolation_enabled = (
        os.getenv("PORTFOLIO_SESSION_ISOLATION", "").strip().lower() == "true"
    )
    storage_root = Path(os.getenv("PORTFOLIO_DATA_DIR", str(DATA_DIR)))
    if session_isolation_enabled:
        storage_root = session_data_directory(page.session.id, storage_root)
    storage = FileStorageManager(storage_root)
    engine = PortfolioEngine(
        transactions=storage.load_transactions(),
        prices=storage.load_market_prices(),
    )
    copilot = InvestmentCopilot(engine)

    editing_tx_id: Optional[str] = None
    status_banner = ft.Text("", size=12, color=ft.Colors.GREEN_300)
    privacy_notice = (
        ft.Text(
            "Anonymous demo: data is separated by browser session, not by account. "
            "Do not enter real financial or other sensitive information.",
            size=12,
            color=ft.Colors.AMBER_300,
        )
        if session_isolation_enabled
        else ft.Container()
    )

    def show_message(msg: str, is_error: bool = False) -> None:
        status_banner.value = msg
        status_banner.color = ft.Colors.RED_300 if is_error else ft.Colors.GREEN_300
        storage.append_audit_log("ERROR" if is_error else "INFO", msg)
        page.update()

    # ---------------- KPI CARDS ----------------
    kpi_mv = ft.Text("$0.00", size=20, weight=ft.FontWeight.BOLD)
    kpi_unreal = ft.Text("$0.00", size=20, weight=ft.FontWeight.BOLD)
    kpi_real = ft.Text("$0.00", size=20, weight=ft.FontWeight.BOLD)
    kpi_net = ft.Text("$0.00", size=20, weight=ft.FontWeight.BOLD)

    def kpi_card(title: str, value_ctrl: ft.Text, icon_name) -> ft.Card:
        return ft.Card(
            content=ft.Container(
                padding=14,
                width=230,
                content=ft.Column(
                    spacing=6,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[ft.Text(title, size=12, color=ft.Colors.GREY_400), ft.Icon(icon_name, size=18)],
                        ),
                        value_ctrl,
                    ],
                ),
            )
        )

    kpi_row = ft.Row(
        wrap=True,
        spacing=12,
        controls=[
            kpi_card("Portfolio Market Value", kpi_mv, ft.Icons.ACCOUNT_BALANCE_WALLET),
            kpi_card("Unrealised P&L", kpi_unreal, ft.Icons.SHOW_CHART),
            kpi_card("Realised P&L (FIFO)", kpi_real, ft.Icons.PAID),
            kpi_card("Total Net P&L", kpi_net, ft.Icons.ANALYTICS),
        ],
    )

    # ---------------- TAB 1: TRANSACTIONS ----------------
    tx_id_input = ft.TextField(label="Transaction ID (e.g. TX008)", width=150)
    tx_symbol_input = ft.TextField(label="Ticker (e.g. AAPL)", width=130)
    tx_date_input = ft.TextField(label="Date (YYYY-MM-DD)", value=datetime.date.today().isoformat(), width=150)
    tx_side_dd = ft.Dropdown(
        label="Side",
        width=110,
        value="BUY",
        options=[ft.dropdown.Option("BUY"), ft.dropdown.Option("SELL")],
    )
    tx_qty_input = ft.TextField(label="Quantity", width=120)
    tx_price_input = ft.TextField(label="Unit Price", width=130)
    tx_broker_dd = ft.Dropdown(
        label="Broker / Platform",
        width=170,
        value=DEFAULT_BROKERS[0],
        options=[ft.dropdown.Option(b) for b in DEFAULT_BROKERS],
    )
    tx_fee_input = ft.TextField(label="Fee ($)", value="0.0", width=110)

    tx_table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text("ID")),
            ft.DataColumn(ft.Text("Symbol")),
            ft.DataColumn(ft.Text("Date")),
            ft.DataColumn(ft.Text("Side")),
            ft.DataColumn(ft.Text("Qty"), numeric=True),
            ft.DataColumn(ft.Text("Price"), numeric=True),
            ft.DataColumn(ft.Text("Broker")),
            ft.DataColumn(ft.Text("Fee"), numeric=True),
            ft.DataColumn(ft.Text("Actions")),
        ],
        rows=[],
    )

    def clear_tx_form() -> None:
        nonlocal editing_tx_id
        editing_tx_id = None
        next_number = len(engine.transactions) + 1
        existing_ids = {tx.tx_id for tx in engine.transactions}
        while f"TX{next_number:03d}" in existing_ids:
            next_number += 1
        tx_id_input.value = f"TX{next_number:03d}"
        tx_id_input.disabled = False
        tx_symbol_input.value = ""
        tx_date_input.value = datetime.date.today().isoformat()
        tx_side_dd.value = "BUY"
        tx_qty_input.value = ""
        tx_price_input.value = ""
        tx_broker_dd.value = DEFAULT_BROKERS[0]
        tx_fee_input.value = "0.0"

    def parse_tx_form() -> Optional[Transaction]:
        try:
            tx_id = (tx_id_input.value or "").strip()
            symbol = (tx_symbol_input.value or "").strip().upper()
            date_str = (tx_date_input.value or "").strip()
            side = (tx_side_dd.value or "BUY").strip().upper()
            qty = float((tx_qty_input.value or "").strip())
            price = float((tx_price_input.value or "").strip())
            broker = (tx_broker_dd.value or "Other").strip()
            fee = float((tx_fee_input.value or "0").strip())

            if not tx_id or not symbol:
                show_message("Transaction ID and stock symbol are required.", is_error=True)
                return None
            datetime.date.fromisoformat(date_str)
            if qty <= 0 or price <= 0 or fee < 0:
                show_message("Quantity and unit price must be > 0; fee must be >= 0.", is_error=True)
                return None
            return Transaction(
                tx_id=tx_id,
                symbol=symbol,
                date=date_str,
                side=side,
                quantity=qty,
                unit_price=price,
                broker=broker,
                fee=fee,
            )
        except ValueError as exc:
            show_message(f"Invalid transaction input: {exc}", is_error=True)
            return None

    def on_save_tx(e) -> None:
        nonlocal editing_tx_id
        tx = parse_tx_form()
        if not tx:
            return
        try:
            if editing_tx_id is not None:
                engine.update_transaction(editing_tx_id, tx)
                show_message(f"Updated transaction {tx.tx_id}.")
            else:
                engine.add_transaction(tx)
                show_message(f"Added transaction {tx.tx_id}.")
            storage.save_transactions(engine.transactions)
            clear_tx_form()
            refresh_all_views()
        except (ValueError, KeyError, OSError) as exc:
            show_message(str(exc), is_error=True)

    def start_edit_tx(tx: Transaction) -> None:
        nonlocal editing_tx_id
        editing_tx_id = tx.tx_id
        tx_id_input.value = tx.tx_id
        tx_id_input.disabled = True
        tx_symbol_input.value = tx.symbol
        tx_date_input.value = tx.date
        tx_side_dd.value = tx.side
        tx_qty_input.value = str(tx.quantity)
        tx_price_input.value = str(tx.unit_price)
        tx_broker_dd.value = tx.broker
        tx_fee_input.value = str(tx.fee)
        page.update()

    def delete_tx(tx_id: str) -> None:
        try:
            engine.delete_transaction(tx_id)
            storage.save_transactions(engine.transactions)
            show_message(f"Deleted transaction {tx_id}.")
            refresh_all_views()
        except (KeyError, OSError) as exc:
            show_message(str(exc), is_error=True)

    # ---------------- TAB 2: HOLDINGS DASHBOARD ----------------
    holdings_table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text("Symbol")),
            ft.DataColumn(ft.Text("Qty"), numeric=True),
            ft.DataColumn(ft.Text("Avg Cost"), numeric=True),
            ft.DataColumn(ft.Text("Mkt Price"), numeric=True),
            ft.DataColumn(ft.Text("Mkt Value"), numeric=True),
            ft.DataColumn(ft.Text("Unrealised P&L"), numeric=True),
            ft.DataColumn(ft.Text("Return %"), numeric=True),
            ft.DataColumn(ft.Text("Break-Even"), numeric=True),
        ],
        rows=[],
    )

    def on_refresh_prices(e) -> None:
        engine.refresh_market_prices()
        storage.save_market_prices(engine.prices)
        show_message("Refreshed simulated prices and recomputed portfolio performance.")
        refresh_all_views()

    # ---------------- TAB 3: REALISED P&L (FIFO) ----------------
    realised_table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text("Sell ID")),
            ft.DataColumn(ft.Text("Symbol")),
            ft.DataColumn(ft.Text("Sell Date")),
            ft.DataColumn(ft.Text("Month")),
            ft.DataColumn(ft.Text("Matched Qty"), numeric=True),
            ft.DataColumn(ft.Text("Buy $"), numeric=True),
            ft.DataColumn(ft.Text("Sell $"), numeric=True),
            ft.DataColumn(ft.Text("Realised P&L"), numeric=True),
        ],
        rows=[],
    )
    monthly_pnl_column = ft.Column(spacing=4)

    # ---------------- TAB 4: STOCK INQUIRY & BREAK-EVEN ----------------
    inquiry_symbol_input = ft.TextField(label="Stock Symbol (e.g. AAPL)", width=180)
    inquiry_result_box = ft.Container(
        padding=14,
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        border_radius=8,
        content=ft.Text("Enter a stock symbol and click Inquire to view holdings, break-even, and history."),
    )

    def on_inquire_stock(e) -> None:
        sym = (inquiry_symbol_input.value or "").strip().upper()
        if not sym:
            show_message("Please enter a stock symbol to inquire.", is_error=True)
            return
        info = engine.inquire_stock(sym)
        if not info:
            inquiry_result_box.content = ft.Text(f"No records found for symbol {sym}.")
            page.update()
            return
        be_str = f"${info['break_even_selling_price']:.4f}" if info["break_even_selling_price"] is not None else "N/A"
        tx_lines = [
            f"{t.date} | {t.tx_id} | {t.side} {t.quantity} @ ${t.unit_price:.2f} (fee ${t.fee:.2f}, {t.broker})"
            for t in info["transactions"]
        ]
        inquiry_result_box.content = ft.Column(
            spacing=6,
            controls=[
                ft.Text(f"Stock Inquiry: {info['symbol']}", size=16, weight=ft.FontWeight.BOLD),
                ft.Text(f"Current Market Price: ${info['current_market_price']:.4f}"),
                ft.Text(f"Total Units Held: {info['total_units_held']}"),
                ft.Text(f"Average Acquisition Cost: ${info['average_acquisition_cost']:.4f}"),
                ft.Text(f"Current Unrealised P&L: ${info['current_unrealised_pnl']:+,.2f}"),
                ft.Text(f"Estimated Break-Even Selling Price (incl. exit fee): {be_str}"),
                ft.Divider(),
                ft.Text("Transaction History for Selected Stock:", weight=ft.FontWeight.BOLD),
                *(ft.Text(line, size=12) for line in tx_lines),
            ],
        )
        page.update()

    # ---------------- TAB 5: RECOVERY / WHAT-IF PLANNING ----------------
    sim_symbol_input = ft.TextField(label="Symbol (e.g. NVDA)", value="NVDA", width=140)
    sim_purchases_input = ft.TextField(
        label="Hypothetical buys (qty@price; ...)",
        value="25@125.00",
        width=280,
    )
    sim_target_price_input = ft.TextField(label="Target Sell Price", value="136.00", width=160)
    sim_output_text = ft.Text(
        "Enter one or more buys as qty@price pairs separated by semicolons, e.g. 25@125;10@120.",
        size=13,
    )

    def on_run_simulation(e) -> None:
        try:
            sym = (sim_symbol_input.value or "").strip().upper()
            target_price = float((sim_target_price_input.value or "0").strip())
            future_purchases = []
            for entry in (sim_purchases_input.value or "").split(";"):
                if not entry.strip():
                    continue
                pair = entry.strip().split("@")
                if len(pair) != 2:
                    raise ValueError("Use qty@price pairs separated by semicolons, e.g. 25@125;10@120.")
                future_purchases.append((float(pair[0].strip()), float(pair[1].strip())))
            res = engine.simulate_recovery(
                symbol=sym,
                future_purchases=future_purchases,
                target_sell_price=target_price,
            )
            add_units_str = (
                f"{res.additional_units_to_breakeven:.2f} shares"
                if res.additional_units_to_breakeven is not None
                else "Not achievable at target price"
            )
            sim_output_text.value = (
                f"Symbol: {res.symbol} | Current Qty: {res.current_qty} @ ${res.current_avg_cost:.4f}\n"
                f"Revised Qty: {res.revised_qty} | Revised Avg Cost: ${res.revised_avg_cost:.4f}\n"
                f"Projected P&L at Target Sell (${res.target_sell_price:.2f}): ${res.projected_pnl_at_target:+,.2f}\n"
                f"Additional Units Required to Break Even at Target Price: {add_units_str}"
            )
            page.update()
        except ValueError as exc:
            show_message(f"Simulation error: {exc}", is_error=True)

    # ---------------- TAB 6: OPENAI INVESTMENT COPILOT ----------------
    copilot_q_input = ft.TextField(
        label="Ask about your portfolio (e.g. 'Which holdings are losing money?')",
        width=460,
    )
    copilot_consent = ft.Checkbox(
        label=(
            "I agree to send this question and a summary of my holdings/P&L "
            "to Groq. Raw transactions are not sent."
        ),
        value=False,
    )
    copilot_answer_text = ft.Text(
        "Check the consent box before sending a question to Groq.",
        size=13,
    )

    async def on_ask_copilot(e) -> None:
        question = copilot_q_input.value or ""
        if not copilot_consent.value:
            show_message("Consent is required before sending portfolio data to Groq.", is_error=True)
            return
        if not question.strip():
            show_message("Please enter a portfolio question.", is_error=True)
            return

        copilot_answer_text.value = "Waiting for Groq..."
        page.update()
        try:
            answer = await copilot.answer_question(question)
        except CopilotError as exc:
            copilot_answer_text.value = "No response received. See the status message for details."
            show_message(str(exc), is_error=True)
            return

        copilot_answer_text.value = answer
        show_message("Received a Groq response.")

    def refresh_all_views() -> None:
        overview = engine.get_portfolio_overview()
        kpi_mv.value = f"${overview['total_market_value']:,.2f}"
        kpi_unreal.value = f"${overview['total_unrealised_pnl']:+,.2f}"
        kpi_real.value = f"${overview['total_realised_pnl']:+,.2f}"
        kpi_net.value = f"${overview['total_net_pnl']:+,.2f}"

        tx_table.rows = [
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(tx.tx_id)),
                    ft.DataCell(ft.Text(tx.symbol)),
                    ft.DataCell(ft.Text(tx.date)),
                    ft.DataCell(ft.Text(tx.side)),
                    ft.DataCell(ft.Text(f"{tx.quantity:g}")),
                    ft.DataCell(ft.Text(f"${tx.unit_price:.2f}")),
                    ft.DataCell(ft.Text(tx.broker)),
                    ft.DataCell(ft.Text(f"${tx.fee:.2f}")),
                    ft.DataCell(
                        ft.Row(
                            spacing=4,
                            controls=[
                                ft.IconButton(ft.Icons.EDIT, icon_size=16, on_click=lambda _, t=tx: start_edit_tx(t)),
                                ft.IconButton(ft.Icons.DELETE, icon_size=16, on_click=lambda _, tid=tx.tx_id: delete_tx(tid)),
                            ],
                        )
                    ),
                ]
            )
            for tx in engine.transactions
        ]

        holdings = engine.get_holdings()
        holdings_table.rows = [
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(h.symbol)),
                    ft.DataCell(ft.Text(f"{h.quantity:g}")),
                    ft.DataCell(ft.Text(f"${h.avg_cost:.4f}")),
                    ft.DataCell(ft.Text(f"${h.market_price:.4f}")),
                    ft.DataCell(ft.Text(f"${h.market_value:,.2f}")),
                    ft.DataCell(ft.Text(f"${h.unrealised_pnl:+,.2f}")),
                    ft.DataCell(ft.Text(f"{h.unrealised_pnl_pct:+.2f}%")),
                    ft.DataCell(ft.Text(f"${h.break_even_price:.4f}" if h.break_even_price else "N/A")),
                ]
            )
            for h in holdings.values()
        ]

        trades, monthly = engine.get_realised_pnl_details()
        realised_table.rows = [
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(tr.sell_tx_id)),
                    ft.DataCell(ft.Text(tr.symbol)),
                    ft.DataCell(ft.Text(tr.sell_date)),
                    ft.DataCell(ft.Text(tr.month_key)),
                    ft.DataCell(ft.Text(f"{tr.quantity_matched:g}")),
                    ft.DataCell(ft.Text(f"${tr.buy_unit_price:.2f}")),
                    ft.DataCell(ft.Text(f"${tr.sell_unit_price:.2f}")),
                    ft.DataCell(ft.Text(f"${tr.realised_pnl:+,.2f}")),
                ]
            )
            for tr in trades
        ]
        monthly_pnl_column.controls = [
            ft.Text(f"{m}: ${v:+,.2f}", size=13) for m, v in monthly.items()
        ] or [ft.Text("No monthly realised P&L yet.", size=13)]

        page.update()

    tabs = ft.Tabs(
        selected_index=0,
        length=6,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label="Holdings"),
                        ft.Tab(label="Transactions"),
                        ft.Tab(label="Realised P&L (FIFO)"),
                        ft.Tab(label="Inquiry & Break-Even"),
                        ft.Tab(label="Recovery (What-If)"),
                        ft.Tab(label="Portfolio Q&A"),
                    ],
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        ft.Container(
                            padding=12,
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Button("Refresh Simulated Prices & Recompute", icon=ft.Icons.REFRESH, on_click=on_refresh_prices),
                                    ft.Text(
                                        "Prices are simulated from the cached/last-buy price; they are not live market quotes.",
                                        size=12,
                                        color=ft.Colors.GREY_400,
                                    ),
                                    holdings_table,
                                ],
                            ),
                        ),
                        ft.Container(
                            padding=12,
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Row(
                                        wrap=True,
                                        spacing=8,
                                        controls=[
                                            tx_id_input,
                                            tx_symbol_input,
                                            tx_date_input,
                                            tx_side_dd,
                                            tx_qty_input,
                                            tx_price_input,
                                            tx_broker_dd,
                                            tx_fee_input,
                                            ft.Button("Save Transaction", icon=ft.Icons.SAVE, on_click=on_save_tx),
                                            ft.OutlinedButton("Reset Form", on_click=lambda _: (clear_tx_form(), page.update())),
                                        ],
                                    ),
                                    tx_table,
                                ],
                            ),
                        ),
                        ft.Container(
                            padding=12,
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Text("Monthly Realised P&L Summary", weight=ft.FontWeight.BOLD),
                                    monthly_pnl_column,
                                    ft.Divider(),
                                    ft.Text("Matched FIFO Sale Lots", weight=ft.FontWeight.BOLD),
                                    realised_table,
                                ],
                            ),
                        ),
                        ft.Container(
                            padding=12,
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Row(
                                        spacing=8,
                                        controls=[
                                            inquiry_symbol_input,
                                            ft.Button("Inquire Stock", icon=ft.Icons.SEARCH, on_click=on_inquire_stock),
                                        ],
                                    ),
                                    inquiry_result_box,
                                ],
                            ),
                        ),
                        ft.Container(
                            padding=12,
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Row(
                                        wrap=True,
                                        spacing=8,
                                        controls=[
                                            sim_symbol_input,
                                            sim_purchases_input,
                                            sim_target_price_input,
                                            ft.Button("Simulate Scenario", icon=ft.Icons.CALCULATE, on_click=on_run_simulation),
                                        ],
                                    ),
                                    sim_output_text,
                                ],
                            ),
                        ),
                        ft.Container(
                            padding=12,
                            content=ft.Column(
                                spacing=12,
                                controls=[
                                    ft.Text(
                                        "Groq receives the question and derived holdings/P&L summary only. "
                                        "Review Groq's current privacy and data-retention terms.",
                                        size=12,
                                        color=ft.Colors.GREY_400,
                                    ),
                                    copilot_consent,
                                    ft.Row(
                                        wrap=True,
                                        spacing=8,
                                        controls=[
                                            copilot_q_input,
                                            ft.Button("Ask Copilot", icon=ft.Icons.SMART_TOY, on_click=on_ask_copilot),
                                        ],
                                    ),
                                    copilot_answer_text,
                                ],
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )

    clear_tx_form()
    refresh_all_views()

    page.add(
        ft.Column(
            spacing=12,
            controls=[
                ft.Text(APP_TITLE, size=22, weight=ft.FontWeight.BOLD),
                status_banner,
                privacy_notice,
                kpi_row,
                tabs,
            ],
        )
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8550"))
    host = "0.0.0.0" if os.getenv("PORT") else None
    ft.run(main, host=host, port=port, view=ft.AppView.WEB_BROWSER)
