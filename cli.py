#!/usr/bin/env python3
"""
Trading Bot CLI – Binance Futures Testnet (USDT-M)

Usage examples
--------------
# Market BUY
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002

# Limit SELL
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.002 --price 140000

# Stop-Limit SELL (bonus) — triggers at 75000, limits at 74800
python cli.py place --symbol BTCUSDT --side SELL --type STOP --quantity 0.002 --stop-price 75000 --price 74800

# Check connectivity
python cli.py ping
"""
import argparse
import sys
import logging

from bot.logging_config import setup_logging
from bot.validators import validate_all
from bot.client import BinanceFuturesClient, BinanceClientError
from bot.orders import OrderManager

logger = logging.getLogger(__name__)


def cmd_place(args: argparse.Namespace) -> int:
    # 1. Validate input
    try:
        validated = validate_all(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=str(args.quantity),
            price=str(args.price) if args.price is not None else None,
        )
    except ValueError as exc:
        logger.error("Validation error: %s", exc)
        print(f"\n  Input error: {exc}\n")
        return 1

    symbol     = validated["symbol"]
    side       = validated["side"]
    order_type = validated["order_type"]
    quantity   = validated["quantity"]
    price      = validated["price"]
    tif        = (args.time_in_force or "GTC").upper()

    # Parse stop_price separately
    stop_price = None
    if args.stop_price is not None:
        from decimal import Decimal
        stop_price = Decimal(str(args.stop_price))

    # 2. Print request summary
    sep = "─" * 52
    print(f"\n Order Request Summary")
    print(sep)
    print(f"  Symbol      : {symbol}")
    print(f"  Side        : {side}")
    print(f"  Type        : {order_type}")
    print(f"  Quantity    : {quantity}")
    if stop_price is not None:
        print(f"  Stop Price  : {stop_price}")
    if price is not None:
        label = "Limit Price" if order_type == "STOP" else "Price"
        print(f"  {label:<12}: {price}")
    if order_type in ("LIMIT", "STOP"):
        print(f"  Time-in-Force: {tif}")
    print(sep)

    logger.info(
        "Order request | symbol=%s side=%s type=%s qty=%s stop_price=%s price=%s",
        symbol, side, order_type, quantity, stop_price, price,
    )

    # 3. Build client and place order
    try:
        client  = BinanceFuturesClient()
        manager = OrderManager(client)
    except BinanceClientError as exc:
        logger.critical("Cannot initialise client: %s", exc)
        print(f"\n  Configuration error: {exc}\n")
        return 2

    result = manager.place_order(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=tif,
    )

    result.print_summary()
    return 0 if result.success else 1


def cmd_ping(args: argparse.Namespace) -> int:
    try:
        import requests
        resp = requests.get("https://testnet.binancefuture.com/fapi/v1/ping", timeout=5)
        if resp.status_code == 200:
            print("\n  Binance Futures Testnet is reachable.\n")
            logger.info("Ping successful.")
            return 0
        else:
            print(f"\n Unexpected status {resp.status_code}.\n")
            return 1
    except Exception as exc:
        print(f"\n Cannot reach testnet: {exc}\n")
        logger.error("Ping failed: %s", exc)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
    )
    parser.add_argument("--log-level", default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    subparsers = parser.add_subparsers(dest="command", required=True)

    #place
    place = subparsers.add_parser("place", help="Place a futures order.")
    place.add_argument("--symbol", "-s", required=True, help="e.g. BTCUSDT")
    place.add_argument("--side", required=True, choices=["BUY", "SELL", "buy", "sell"])
    place.add_argument("--type", "-t", required=True, dest="type",
                       choices=["MARKET", "LIMIT", "STOP", "market", "limit", "stop"],
                       help="MARKET | LIMIT | STOP (stop-limit)")
    place.add_argument("--quantity", "-q", required=True, type=float)
    place.add_argument("--price", "-p", type=float, default=None,
                       help="Limit price (LIMIT) or limit leg price (STOP)")
    place.add_argument("--stop-price", type=float, default=None,
                       help="Trigger price for STOP orders")
    place.add_argument("--time-in-force", "--tif", default="GTC",
                       choices=["GTC", "IOC", "FOK"])
    place.set_defaults(func=cmd_place)

    # ── ping ───────────────────────────────────────────────────────────────
    ping = subparsers.add_parser("ping", help="Check connectivity.")
    ping.set_defaults(func=cmd_ping)

    return parser


def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()
    setup_logging(log_level=args.log_level)
    logger.debug("CLI args: %s", vars(args))
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()