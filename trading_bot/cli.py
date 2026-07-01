import argparse
import logging
import sys
from decimal import Decimal
from typing import Any

import questionary
from binance.exceptions import BinanceAPIException, BinanceRequestException
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from trading_bot.bot.client import BinanceFuturesClient
from trading_bot.bot.logging_config import setup_logging
from trading_bot.bot.orders import build_order_params, summarize_order_response
from trading_bot.bot.validators import (
    ValidationError,
    format_price,
    format_quantity,
    validate_order_type,
    validate_positive_decimal,
    validate_side,
    validate_symbol,
)

logger = logging.getLogger(__name__)
console = Console()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Place orders and manage positions on Binance Futures Testnet (USDT-M)."
    )
    parser.add_argument("--symbol", help="Trading symbol, e.g. BTCUSDT")
    parser.add_argument("--side", help="BUY or SELL")
    parser.add_argument("--type", help="MARKET, LIMIT, STOP_MARKET, or STOP_LIMIT")
    parser.add_argument("--quantity", help="Order quantity")
    parser.add_argument("--price", help="Required for LIMIT and STOP_LIMIT orders")
    parser.add_argument("--stop-price", help="Required for STOP_MARKET and STOP_LIMIT orders")
    parser.add_argument(
        "-i", "--interactive", action="store_true", help="Launch interactive wizard mode"
    )
    return parser.parse_args()


def extract_filters(symbol_info: dict[str, Any]) -> tuple[str | None, str | None]:
    """Extract tickSize and stepSize filters from exchange info."""
    tick_size = None
    step_size = None
    for f in symbol_info.get("filters", []):
        if f.get("filterType") == "PRICE_FILTER":
            tick_size = f.get("tickSize")
        elif f.get("filterType") == "LOT_SIZE":
            step_size = f.get("stepSize")
    return tick_size, step_size


def run_place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None = None,
    stop_price: str | None = None,
    auto_format: bool = True,
) -> int:
    try:
        # 1. Validation of Inputs
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        order_type = validate_order_type(order_type)
        quantity_val = validate_positive_decimal(quantity, "quantity")

        price_val = None
        if price is not None and price.strip() != "":
            price_val = validate_positive_decimal(price, "price")

        stop_price_val = None
        if stop_price is not None and stop_price.strip() != "":
            stop_price_val = validate_positive_decimal(stop_price, "stop-price")

        # Order Type logic validation
        if order_type == "LIMIT" and price_val is None:
            raise ValidationError("Price is required for LIMIT orders")
        if order_type == "STOP_MARKET" and stop_price_val is None:
            raise ValidationError("Stop price is required for STOP_MARKET orders")
        if order_type == "STOP_LIMIT":
            if price_val is None or stop_price_val is None:
                raise ValidationError("Both price and stop price are required for STOP_LIMIT orders")

        # 2. Query Exchange Info for Auto Precision Formatting
        if auto_format:
            console.print("[yellow]Querying exchange rules for precision auto-alignment...[/yellow]")
            symbol_info = client.get_symbol_info(symbol)
            if symbol_info:
                tick_size, step_size = extract_filters(symbol_info)
                if step_size:
                    old_qty = quantity_val
                    quantity_val = format_quantity(quantity_val, step_size)
                    if old_qty != quantity_val:
                        console.print(f"[dim]Note: Rounded quantity {old_qty} -> {quantity_val} based on lot size step {step_size}[/dim]")
                if tick_size:
                    if price_val:
                        old_prc = price_val
                        price_val = format_price(price_val, tick_size)
                        if old_prc != price_val:
                            console.print(f"[dim]Note: Rounded price {old_prc} -> {price_val} based on tick size {tick_size}[/dim]")
                    if stop_price_val:
                        old_stp = stop_price_val
                        stop_price_val = format_price(stop_price_val, tick_size)
                        if old_stp != stop_price_val:
                            console.print(f"[dim]Note: Rounded stop price {old_stp} -> {stop_price_val} based on tick size {tick_size}[/dim]")

        # 3. Build Order Params
        order_params = build_order_params(
            symbol, side, order_type, quantity_val, price_val, stop_price_val
        )

        # Print summary
        req_table = Table(title="Order Request Summary", show_header=True, header_style="bold magenta")
        req_table.add_column("Parameter", style="cyan")
        req_table.add_column("Value", style="green")
        req_table.add_row("Symbol", symbol)
        req_table.add_row("Side", side)
        req_table.add_row("Type", order_type)
        req_table.add_row("Quantity", quantity_val)
        if price_val:
            req_table.add_row("Price", price_val)
        if stop_price_val:
            req_table.add_row("Stop Price", stop_price_val)
        console.print(req_table)

        # Place Order
        console.print("\n[yellow]Placing order on Binance Futures Testnet...[/yellow]")
        response = client.place_order(**order_params)
        summary = summarize_order_response(response)

        # Print success details
        res_table = Table(title="Order Execution Report", show_header=True, header_style="bold green")
        res_table.add_column("Field", style="cyan")
        res_table.add_column("Value", style="yellow")
        for k, v in summary.items():
            if v is not None:
                res_table.add_row(str(k), str(v))
        console.print(res_table)

        console.print("\n[bold green]SUCCESS: Order successfully executed on Binance Futures Testnet.[/bold green]")
        return 0

    except ValidationError as exc:
        logger.error("Validation error: %s", exc)
        console.print(f"[bold red]FAILED: Validation Error - {exc}[/bold red]", style="red")
        return 2
    except (BinanceAPIException, BinanceRequestException) as exc:
        console.print(f"[bold red]FAILED: Binance API/Network Error - {exc}[/bold red]", style="red")
        return 1
    except Exception as exc:
        logger.exception("Unhandled exception during execution")
        console.print(f"[bold red]FAILED: Unhandled Error - {exc}[/bold red]", style="red")
        return 1


def run_interactive(client: BinanceFuturesClient) -> None:
    console.print(Panel(
        "[bold green]Binance Futures Testnet (USDT-M) Trading Terminal[/bold green]\n"
        "[dim]An interactive assistant to place orders, check balance, and view open positions.[/dim]",
        border_style="cyan"
    ))

    while True:
        choice = questionary.select(
            "What would you like to do?",
            choices=[
                "Place Order",
                "Check Wallet Balance (USDT)",
                "Show Active Positions",
                "Exit"
            ]
        ).ask()

        if not choice or choice == "Exit":
            console.print("[yellow]Exiting trading terminal. Goodbye![/yellow]")
            break

        if choice == "Check Wallet Balance (USDT)":
            try:
                bal = client.get_balance()
                table = Table(title="USDT Wallet Balance", show_header=True, header_style="bold green")
                table.add_column("Property", style="cyan")
                table.add_column("Value", style="yellow")
                table.add_row("Asset", bal.get("asset", "USDT"))
                table.add_row("Wallet Balance", f"{float(bal.get('balance', 0)):.2f} USDT")
                table.add_row("Cross Wallet Balance", f"{float(bal.get('crossWalletBalance', 0)):.2f} USDT")
                table.add_row("Available Balance", f"{float(bal.get('withdrawAvailable', 0)):.2f} USDT")
                console.print(table)
            except Exception as e:
                console.print(f"[bold red]Error checking balance: {e}[/bold red]")

        elif choice == "Show Active Positions":
            try:
                positions = client.get_positions()
                if not positions:
                    console.print("[yellow]No active positions found.[/yellow]")
                else:
                    table = Table(title="Active Futures Positions", show_header=True, header_style="bold magenta")
                    table.add_column("Symbol", style="cyan")
                    table.add_column("Side", style="bold")
                    table.add_column("Position Size", style="yellow")
                    table.add_column("Entry Price", style="green")
                    table.add_column("Mark Price", style="green")
                    table.add_column("Unrealized PNL", style="bold")

                    for p in positions:
                        amt = float(p.get("positionAmt", 0))
                        side = "[green]LONG[/green]" if amt > 0 else "[red]SHORT[/red]"
                        pnl = float(p.get("unrealizedProfit", 0))
                        pnl_str = f"[green]+{pnl:.2f}[/green]" if pnl >= 0 else f"[red]{pnl:.2f}[/red]"
                        table.add_row(
                            p.get("symbol"),
                            side,
                            f"{abs(amt):.3f}",
                            f"{float(p.get('entryPrice', 0)):.2f}",
                            f"{float(p.get('markPrice', 0)):.2f}",
                            pnl_str
                        )
                    console.print(table)
            except Exception as e:
                console.print(f"[bold red]Error fetching positions: {e}[/bold red]")

        elif choice == "Place Order":
            # 1. Ask Symbol
            sym_choice = questionary.select(
                "Choose trading pair:",
                choices=["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "[Enter Custom Symbol]"]
            ).ask()

            if sym_choice == "[Enter Custom Symbol]":
                symbol = questionary.text("Enter trading symbol (e.g. ADAUSDT):").ask()
            else:
                symbol = sym_choice

            if not symbol:
                continue

            # 2. Ask Side
            side = questionary.select("Select Side:", choices=["BUY", "SELL"]).ask()
            if not side:
                continue

            # 3. Ask Order Type
            order_type = questionary.select(
                "Select Order Type:",
                choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"]
            ).ask()
            if not order_type:
                continue

            # 4. Ask quantity
            quantity = questionary.text("Enter Quantity:").ask()
            if not quantity:
                continue

            # 5. Ask Price if LIMIT/STOP_LIMIT
            price = None
            if order_type in ["LIMIT", "STOP_LIMIT"]:
                price = questionary.text("Enter Limit Price:").ask()
                if not price:
                    continue

            # 6. Ask Stop Price if STOP_MARKET/STOP_LIMIT
            stop_price = None
            if order_type in ["STOP_MARKET", "STOP_LIMIT"]:
                stop_price = questionary.text("Enter Trigger/Stop Price:").ask()
                if not stop_price:
                    continue

            # Ask confirmation
            confirm = questionary.confirm("Do you want to send this order to Binance Futures?").ask()
            if confirm:
                run_place_order(client, symbol, side, order_type, quantity, price, stop_price, auto_format=True)
            else:
                console.print("[yellow]Order placement cancelled.[/yellow]")

        console.print("\n" + "-"*50 + "\n")


def main() -> int:
    setup_logging()
    args = parse_args()

    try:
        client = BinanceFuturesClient()
    except Exception as exc:
        console.print(f"[bold red]Configuration Error:[/bold red] {exc}", style="red")
        console.print("[yellow]Please verify your .env file is present and has valid API keys.[/yellow]")
        logger.exception("Failed to initialize Binance Client")
        return 1

    # If interactive flag is passed OR no specific order parameters are specified, enter interactive wizard
    is_order_arg_passed = bool(args.symbol or args.side or args.type or args.quantity)
    if args.interactive or not is_order_arg_passed:
        run_interactive(client)
        return 0
    else:
        # Command line order execution
        if not (args.symbol and args.side and args.type and args.quantity):
            console.print("[bold red]FAILED: Missing required arguments. Please specify --symbol, --side, --type, and --quantity, or run without arguments for interactive mode.[/bold red]")
            return 2

        return run_place_order(
            client=client,
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            auto_format=True,
        )


if __name__ == "__main__":
    raise SystemExit(main())
