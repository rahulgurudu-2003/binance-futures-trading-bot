# Binance Futures Testnet Trading Bot (USDT-M)

A robust, structured Python CLI application and Interactive Terminal (TUI) for placing orders and managing positions on the Binance USDT-M Futures Testnet.

---

## Key Features

1. **Four Order Types Supported**:
   - **MARKET**: Executed immediately at current market price.
   - **LIMIT**: Executed at the specified limit price (uses `GTC` - Good 'Til Cancelled).
   - **STOP_MARKET** *(Bonus)*: Placed as a conditional algorithmic trigger order. Routed to the Binance Algo Order API endpoint (`/fapi/v1/algoOrder`).
   - **STOP_LIMIT** *(Bonus)*: Placed as a conditional algorithmic limit order with trigger price and limit price. Routed to `/fapi/v1/algoOrder`.

2. **Interactive TUI Mode** *(Bonus)*:
   - Run the application with no arguments (or with `--interactive` / `-i`) to launch a beautiful interactive console powered by `questionary` and `rich`.
   - Actions:
     - **Place Order**: Interactive form with validation, dropdown selections, and input rounding.
     - **Check Wallet Balance**: Fetches current USDT balance, available margin, and withdrawable balance.
     - **Show Active Positions**: Displays open positions with position side (LONG/SHORT), unrealized PnL, leverage, entry price, and mark price.

3. **Smart Precision Auto-Alignment**:
   - Before executing orders, the bot queries the exchange rules (`/fapi/v1/exchangeInfo`) for the selected symbol to fetch the exact `tickSize` (price filter) and `stepSize` (lot size filter).
   - Automatically rounds your price and quantity inputs to comply with Binance's strict precision rules, preventing `Precision is over the maximum` errors.

4. **Robust Exception Handling & Logging**:
   - Handles network dropouts, validation errors, and specific Binance APIExceptions (like insufficient balance or invalid api keys).
   - Logs requests, payloads (with keys/secrets redacted), and complete response payloads to a file (`logs/trading_bot.log`).

---

## Project Structure

```text
trading_bot/
  bot/
    __init__.py
    client.py          # Binance API wrapper (USDT-M Futures & Algo endpoints)
    orders.py          # Order builders and response summary formatting
    validators.py      # Input validation & tick/step size rounders
    logging_config.py  # Logger setup to logs/trading_bot.log and stderr
  cli.py               # Main CLI and TUI entry point
  README.md
  requirements.txt
```

---

## Setup Instructions

### 1. Create and Activate Virtual Environment
```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Setup Environment Variables
Create a `.env` file in the root directory (you can copy `.env.example` as a template):
```powershell
Copy-Item .env.example .env
```
Inside `.env`, populate your Binance Futures Testnet credentials:
```text
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```
*To get API credentials, log in with your GitHub/Discord account at the [Binance Futures Testnet Web Console](https://testnet.binancefuture.com).*

---

## How to Run Examples

### 1. Interactive Terminal Wizard (TUI)
Simply run the script with no arguments:
```powershell
python -m trading_bot.cli
```
*Or explicitly pass the interactive flag:*
```powershell
python -m trading_bot.cli --interactive
```

### 2. Command Line Interface (CLI)

#### **MARKET Order** (BUY 0.002 BTC)
```powershell
python -m trading_bot.cli --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002
```

#### **LIMIT Order** (BUY 0.002 BTC at 30,000 USDT)
```powershell
python -m trading_bot.cli --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 30000
```

#### **STOP_MARKET Order** (SELL 0.002 BTC Triggered at 50,000 USDT)
```powershell
python -m trading_bot.cli --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.002 --stop-price 50000
```

#### **STOP_LIMIT Order** (BUY 0.002 BTC Triggered at 70,000 USDT, Limit Price 70,100 USDT)
```powershell
python -m trading_bot.cli --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.002 --price 70100 --stop-price 70000
```

---

## Log Output

All API requests, query parameters, responses, and API exceptions are saved to:
`logs/trading_bot.log`

Example entry for a successful order:
```text
2026-07-01 14:19:44,513 | INFO | trading_bot.bot.client | Routing conditional order to algoOrder endpoint: {'symbol': 'BTCUSDT', 'side': 'SELL', 'algoType': 'CONDITIONAL', 'type': 'STOP_MARKET', 'quantity': '0.0020', 'triggerPrice': '50000.00', 'workingType': 'CONTRACT_PRICE'}
2026-07-01 14:19:44,731 | INFO | trading_bot.bot.client | Order response: {'algoId': 1000000121180262, 'algoStatus': 'NEW', ...}
```

---

## Assumptions & Design Choices

- **Asset Scope**: Targets USDT-M Futures contracts (e.g. `BTCUSDT`, `ETHUSDT`) on Binance Testnet.
- **Minimum Notional**: Binance Futures Testnet enforces a minimum notional size (typically 50 USDT for BTCUSDT). Quantity * Price must exceed this value for orders to pass Binance validation.
- **Redaction**: Any payload logged through `BinanceFuturesClient` is passed through a redactor to automatically scrub sensitive parameters like `signature`, `api_key`, or `secret` keys.
- **Conditional Orders**: Handled via the modern Binance Algo Order API endpoint to avoid deprecation errors.
