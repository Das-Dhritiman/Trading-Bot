# 🤖 Binance Futures Testnet Trading Bot

A clean, production-style Python CLI trading bot for placing orders on **Binance USDT-M Futures Testnet**.

Built as part of a Python Developer application task — demonstrates structured code, proper logging, input validation, and error handling.

---

## 📁 Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package init
│   ├── client.py            # Binance REST client (auth, signing, HTTP)
│   ├── orders.py            # Order placement logic + OrderResult dataclass
│   ├── validators.py        # Input validation helpers
│   └── logging_config.py   # Rotating file + console logger
├── cli.py                   # CLI entry point (argparse)
├── logs/
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/trading-bot.git
cd trading-bot
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Get Testnet API Credentials

1. Visit [testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Register with email and password (separate from real Binance account)
3. Go to **API Management** → click **"Generate Key"**
4. Copy and save your **API Key** and **Secret Key**

### 4. Add Your Credentials

Open `bot/client.py` and replace the placeholders at the top of the file:

```python
# ── ✏️ CHANGE THESE to your own Testnet credentials ──────────────
API_KEY    = "YOUR_TESTNET_API_KEY"     # <-- paste here
API_SECRET = "YOUR_TESTNET_API_SECRET"  # <-- paste here
```

> **Recommended (optional):** Use a `.env` file instead of hardcoding:
> ```
> BINANCE_API_KEY=your_key_here
> BINANCE_API_SECRET=your_secret_here
> ```
> Then update `client.py` to use `os.environ.get("BINANCE_API_KEY")`.

---

## 🚀 How to Run

All commands are run from the `trading_bot/` directory.

### Check Connectivity

```bash
python cli.py ping
```

```
✅  Binance Futures Testnet is reachable.
```

---

### Place a Market Order

```bash
# BUY 0.002 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002

# SELL 0.002 BTC at market price
python cli.py place --symbol BTCUSDT --side SELL --type MARKET --quantity 0.002
```

**Output:**
```
📋  Order Request Summary
────────────────────────────────────────────────────
  Symbol      : BTCUSDT
  Side        : BUY
  Type        : MARKET
  Quantity    : 0.002
────────────────────────────────────────────────────

✅  Order Placed Successfully
────────────────────────────────────────────────────
  Order ID       : 12803274962
  Client Order ID: BLZ596IGNJUwI0BANFkDf6
  Symbol         : BTCUSDT
  Side           : BUY
  Type           : MARKET
  Status         : NEW
  Orig Quantity  : 0.002
  Executed Qty   : 0.000
  Time-in-Force  : GTC
────────────────────────────────────────────────────
```

---

### Place a Limit Order

```bash
# SELL at $140,000 (GTC)
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.002 --price 140000

# BUY with IOC time-in-force
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 40000 --time-in-force IOC
```

**Output:**
```
📋  Order Request Summary
────────────────────────────────────────────────────
  Symbol      : BTCUSDT
  Side        : SELL
  Type        : LIMIT
  Quantity    : 0.002
  Price       : 140000.0
  Time-in-Force: GTC
────────────────────────────────────────────────────

✅  Order Placed Successfully
────────────────────────────────────────────────────
  Order ID       : 12803283243
  Client Order ID: DIT1uarSqyUiidnY8HPVzH
  Symbol         : BTCUSDT
  Side           : SELL
  Type           : LIMIT
  Status         : NEW
  Orig Quantity  : 0.002
  Executed Qty   : 0.000
  Limit Price    : 140000.00
  Time-in-Force  : GTC
────────────────────────────────────────────────────
```

---

### Increase Log Verbosity

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002
```

---

## 📋 CLI Reference

```
usage: trading_bot [-h] [--log-level {DEBUG,INFO,WARNING,ERROR}] {place,ping} ...

Subcommands:
  place     Place a futures order
  ping      Check connectivity to Binance Testnet

place arguments:
  --symbol   / -s      Trading pair (e.g. BTCUSDT)             [required]
  --side               BUY or SELL                             [required]
  --type     / -t      MARKET | LIMIT | STOP                   [required]
  --quantity / -q      Order quantity                          [required]
  --price    / -p      Limit price (LIMIT) or limit leg (STOP) [required for LIMIT/STOP]
  --stop-price         Trigger price                           [required for STOP]
  --time-in-force      GTC | IOC | FOK  (default: GTC)        [optional]
```

---

## 📂 Logs

Runtime logs are written to `logs/trading_bot.log` (rotating, max 5 MB × 3 backups).

**Log format:**
```
2026-03-14 11:32:06 | INFO  | bot.orders | Placing MARKET order | symbol=BTCUSDT side=BUY qty=0.002
2026-03-14 11:32:08 | INFO  | bot.client | ← POST /fapi/v1/order  status=200
2026-03-14 11:32:08 | INFO  | bot.orders | MARKET order accepted | orderId=12803274962 status=NEW
```

Sample log files for both a MARKET and a LIMIT order are included in the `logs/` folder.

---

## 🏗️ Architecture

```
cli.py  (entry point)
  │
  ├── validators.py   → sanitise & type-check all user input
  ├── client.py       → HMAC-SHA256 signing, HTTP requests, error parsing
  └── orders.py       → build payloads, call client, return OrderResult
        │
        └── logging_config.py  (runs throughout — logs to file + console)
```

Each layer has a single responsibility and can be tested or replaced independently.

---

## ⚠️ Assumptions & Notes

- **Minimum order size:** Binance requires each order to be worth at least **$100 USDT**. For BTCUSDT at ~$84,000, minimum quantity is `0.002`.
- **Testnet limitations:** The Binance Futures Testnet only supports `MARKET` and `LIMIT` order types on the standard `/fapi/v1/order` endpoint. Advanced types (STOP, STOP_MARKET, OCO) return error `-4120` on testnet. The `STOP` order type is fully implemented in `orders.py` and will work on the live Binance Futures API.
- **Credentials:** API keys are set directly in `bot/client.py` for simplicity. In production, use environment variables or a secrets manager and never commit real keys to version control.
- **Testnet only:** The base URL is hardcoded to `https://testnet.binancefuture.com`. No real funds are involved.
- **No leverage management:** This bot places orders only. Position sizing, leverage configuration, and risk management are out of scope.

---

## 📦 Requirements

```
requests>=2.31.0
typing_extensions>=4.0.0
```

Install with:
```bash
pip install -r requirements.txt
```
