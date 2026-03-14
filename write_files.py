#!/usr/bin/env python3
import os

# Create bot directory if needed
os.makedirs("bot", exist_ok=True)

files = {
    "requirements.txt": """requests
python-dotenv
""",
    "bot/__init__.py": """from bot.client import BinanceClient
from bot.orders import place_market_order, place_limit_order

__all__ = ["BinanceClient", "place_market_order", "place_limit_order"]
""",
    "bot/logging_config.py": """import logging
import os
from datetime import datetime


def setup_logging() -> logging.Logger:
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"trading_bot_{datetime.now().strftime('%Y%m%d')}.log")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(),
        ],
    )
    return logging.getLogger("trading_bot")
""",
    "bot/client.py": """import hashlib
import hmac
import time
import logging
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot.client")

BASE_URL = "https://testnet.binancefuture.com"


class BinanceClient:
    \"\"\"Lightweight REST client for Binance Futures Testnet.\"\"\"

    def __init__(self, api_key: str, api_secret: str) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = BASE_URL
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    def _sign(self, params: dict) -> dict:
        params["timestamp"] = int(time.time() * 1000)
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        url = self.base_url + endpoint
        params = params or {}
        if signed:
            params = self._sign(params)
        logger.info("Request: %s %s params=%s", method, endpoint, {k: v for k, v in params.items() if k != "signature"})
        try:
            response = self.session.request(method, url, params=params)
            logger.info("Response: status=%s body=%s", response.status_code, response.text[:500])
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as exc:
            logger.error("HTTP error: %s - %s", exc.response.status_code, exc.response.text)
            raise

    def get_exchange_info(self) -> dict:
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def place_order(self, **kwargs) -> dict:
        return self._request("POST", "/fapi/v1/order", params=kwargs, signed=True)

    def get_account(self) -> dict:
        return self._request("GET", "/fapi/v2/account", signed=True)
""",
    "bot/validators.py": """import logging

logger = logging.getLogger("trading_bot.validators")

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT"}


def validate_symbol(symbol: str) -> str:
    if not symbol or not isinstance(symbol, str):
        raise ValueError("Symbol must be a non-empty string.")
    return symbol.strip().upper()


def validate_side(side: str) -> str:
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(f"Side must be one of {sorted(VALID_SIDES)}.")
    return side


def validate_order_type(order_type: str) -> str:
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(f"Order type must be one of {sorted(VALID_ORDER_TYPES)}.")
    return order_type


def validate_quantity(quantity) -> float:
    try:
        qty = float(quantity)
    except (ValueError, TypeError):
        raise ValueError("Quantity must be a positive number.")
    if qty <= 0:
        raise ValueError("Quantity must be greater than zero.")
    return qty


def validate_price(price) -> float:
    try:
        p = float(price)
    except (ValueError, TypeError):
        raise ValueError("Price must be a positive number.")
    if p <= 0:
        raise ValueError("Price must be greater than zero.")
    return p
""",
    "bot/orders.py": """import logging

from bot.client import BinanceClient
from bot.validators import validate_price, validate_quantity, validate_side, validate_symbol

logger = logging.getLogger("trading_bot.orders")


def place_market_order(client: BinanceClient, symbol: str, side: str, quantity) -> dict:
    \"\"\"Place a MARKET order on Binance Futures Testnet.\"\"\"
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    quantity = validate_quantity(quantity)
    logger.info("Placing MARKET order: symbol=%s side=%s quantity=%s", symbol, side, quantity)
    result = client.place_order(symbol=symbol, side=side, type="MARKET", quantity=quantity)
    logger.info("Market order response: %s", result)
    return result


def place_limit_order(client: BinanceClient, symbol: str, side: str, quantity, price) -> dict:
    \"\"\"Place a LIMIT GTC order on Binance Futures Testnet.\"\"\"
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    quantity = validate_quantity(quantity)
    price = validate_price(price)
    logger.info("Placing LIMIT order: symbol=%s side=%s quantity=%s price=%s", symbol, side, quantity, price)
    result = client.place_order(
        symbol=symbol,
        side=side,
        type="LIMIT",
        quantity=quantity,
        price=price,
        timeInForce="GTC",
    )
    logger.info("Limit order response: %s", result)
    return result
""",
    "cli.py": """import os
import sys

from dotenv import load_dotenv

from bot.logging_config import setup_logging
from bot.client import BinanceClient
from bot.orders import place_market_order, place_limit_order
from bot.validators import validate_price, validate_quantity, validate_side, validate_symbol

load_dotenv()


def _get_credentials() -> tuple:
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
    if not api_key or not api_secret:
        print("Error: BINANCE_API_KEY and BINANCE_API_SECRET must be set in a .env file or environment.")
        sys.exit(1)
    return api_key, api_secret


def _prompt(label: str, validator=None):
    \"\"\"Repeatedly prompt until valid input is received.\"\"\"
    while True:
        value = input(f"  {label}: ").strip()
        if validator:
            try:
                return validator(value)
            except ValueError as exc:
                print(f"    Invalid input: {exc}")
        else:
            if value:
                return value
            print("    Input cannot be empty.")


def _handle_market_order(client: BinanceClient, logger) -> None:
    symbol = _prompt("Symbol (e.g. BTCUSDT)", validate_symbol)
    side = _prompt("Side (BUY/SELL)", validate_side)
    quantity = _prompt("Quantity", validate_quantity)
    try:
        result = place_market_order(client, symbol, side, quantity)
        print(f"\\n  Order placed: orderId={result.get('orderId')} status={result.get('status')}")
    except Exception as exc:
        logger.error("Failed to place market order: %s", exc)
        print(f"\\n  Error: {exc}")


def _handle_limit_order(client: BinanceClient, logger) -> None:
    symbol = _prompt("Symbol (e.g. BTCUSDT)", validate_symbol)
    side = _prompt("Side (BUY/SELL)", validate_side)
    quantity = _prompt("Quantity", validate_quantity)
    price = _prompt("Price", validate_price)
    try:
        result = place_limit_order(client, symbol, side, quantity, price)
        print(f"\\n  Order placed: orderId={result.get('orderId')} status={result.get('status')}")
    except Exception as exc:
        logger.error("Failed to place limit order: %s", exc)
        print(f"\\n  Error: {exc}")


def _handle_account_balance(client: BinanceClient, logger) -> None:
    try:
        account = client.get_account()
        assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        if assets:
            print("\\n  Asset Balances:")
            for asset in assets:
                print(f"    {asset['asset']}: {asset['walletBalance']}")
        else:
            print("\\n  No non-zero balances found.")
    except Exception as exc:
        logger.error("Failed to fetch account: %s", exc)
        print(f"\\n  Error: {exc}")


def main() -> None:
    logger = setup_logging()
    logger.info("Trading bot started.")

    api_key, api_secret = _get_credentials()
    client = BinanceClient(api_key, api_secret)

    print("\\n=== Binance Futures Testnet Trading Bot ===")

    menu = {
        "1": ("Place Market Order", _handle_market_order),
        "2": ("Place Limit Order", _handle_limit_order),
        "3": ("View Account Balance", _handle_account_balance),
        "4": ("Exit", None),
    }

    while True:
        print("\\nOptions:")
        for key, (label, _) in menu.items():
            print(f"  {key}. {label}")

        choice = input("\\nSelect option (1-4): ").strip()

        if choice == "4":
            print("Goodbye!")
            logger.info("Trading bot stopped.")
            break
        elif choice in menu:
            _, handler = menu[choice]
            handler(client, logger)
        else:
            print("  Invalid option. Please select 1-4.")


if __name__ == "__main__":
    main()
""",
    "README.md": """# Binance Futures Testnet Trading Bot

A simplified Python trading bot for the Binance Futures Testnet that supports market and limit order placement.

## Setup

1. **Install dependencies:**
   \`\`\`bash
   pip install -r requirements.txt
   \`\`\`

2. **Configure API keys:**

   Create a \`.env\` file in the project root:
   \`\`\`
   BINANCE_API_KEY=your_testnet_api_key
   BINANCE_API_SECRET=your_testnet_api_secret
   \`\`\`
   Obtain testnet API keys from: https://testnet.binancefuture.com

3. **Run the bot:**
   \`\`\`bash
   python cli.py
   \`\`\`

## Features

- Place **Market Orders** (BUY/SELL)
- Place **Limit Orders** (BUY/SELL) with GTC time-in-force
- View **Account Balance**
- Input validation for all order parameters with descriptive error messages
- Structured logging to console and \`logs/trading_bot_YYYYMMDD.log\`
- Graceful error handling for API failures

## Project Structure

\`\`\`
trading_bot/
├── bot/
│   ├── __init__.py         # Package exports
│   ├── client.py           # Binance Futures REST client
│   ├── logging_config.py   # Logging setup
│   ├── orders.py           # Order placement (market & limit)
│   └── validators.py       # Input validation
├── cli.py                  # Interactive CLI entry point
├── requirements.txt        # Python dependencies
└── README.md
\`\`\`

## Usage Example

\`\`\`
=== Binance Futures Testnet Trading Bot ===

Options:
  1. Place Market Order
  2. Place Limit Order
  3. View Account Balance
  4. Exit

Select option (1-4): 1
  Symbol (e.g. BTCUSDT): BTCUSDT
  Side (BUY/SELL): BUY
  Quantity: 0.01

  Order placed: orderId=123456 status=FILLED
\`\`\`
"""
}

# Write all files
for file_path, content in files.items():
    with open(file_path, "w") as f:
        f.write(content)
    print(f"✓ Written {file_path}")

print("\nAll files written successfully!")
