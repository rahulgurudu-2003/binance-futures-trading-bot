import logging
import os
from typing import Any

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceRequestException
from dotenv import load_dotenv


logger = logging.getLogger(__name__)


class BinanceFuturesClient:
    """Wrapper around python-binance for USDT-M Futures Testnet with enhanced query capabilities."""

    def __init__(self) -> None:
        load_dotenv()

        api_key = os.getenv("BINANCE_API_KEY")
        api_secret = os.getenv("BINANCE_API_SECRET")

        if not api_key or not api_secret:
            raise RuntimeError("Missing BINANCE_API_KEY or BINANCE_API_SECRET in .env")

        self.client = Client(api_key, api_secret, testnet=True, ping=False)
        self.client.FUTURES_URL = "https://testnet.binancefuture.com/fapi"

    def place_order(self, **params: Any) -> dict[str, Any]:
        logger.info("Sending order request: %s", _redact_sensitive(params))

        order_type = params.get("type")
        try:
            if order_type in ["STOP_MARKET", "STOP"]:
                # Route to algoOrder endpoint for conditional orders
                algo_params = {
                    "symbol": params["symbol"],
                    "side": params["side"],
                    "algoType": "CONDITIONAL",
                    "type": order_type,
                    "quantity": params["quantity"],
                    "triggerPrice": params.get("stopPrice"),
                }
                if order_type == "STOP" and "price" in params:
                    algo_params["price"] = params["price"]

                algo_params["workingType"] = "CONTRACT_PRICE"

                if "reduceOnly" in params:
                    algo_params["reduceOnly"] = params["reduceOnly"]

                logger.info("Routing conditional order to algoOrder endpoint: %s", _redact_sensitive(algo_params))
                response = self.client._request_futures_api("post", "algoOrder", True, data=algo_params)
            else:
                response = self.client.futures_create_order(**params)
        except BinanceAPIException as exc:
            logger.exception("Binance API error: %s", exc)
            raise
        except BinanceRequestException as exc:
            logger.exception("Binance request error: %s", exc)
            raise
        except Exception as exc:
            logger.exception("Unexpected order placement error: %s", exc)
            raise

        logger.info("Order response: %s", response)
        return response


    def get_balance(self) -> dict[str, Any]:
        """Fetch USDT balance on Futures Testnet."""
        logger.info("Fetching USDT balance from Binance Futures Testnet...")
        try:
            balances = self.client.futures_account_balance()
            for b in balances:
                if b.get("asset") == "USDT":
                    return b
            return {}
        except BinanceAPIException as exc:
            logger.exception("Binance API error during balance check: %s", exc)
            raise
        except Exception as exc:
            logger.exception("Failed to fetch balance: %s", exc)
            raise

    def get_positions(self) -> list[dict[str, Any]]:
        """Fetch active positions (positions with non-zero size)."""
        logger.info("Fetching active positions from Binance Futures Testnet...")
        try:
            account = self.client.futures_account()
            positions = []
            for pos in account.get("positions", []):
                amt = pos.get("positionAmt", "0.0")
                if amt and float(amt) != 0.0:
                    positions.append(pos)
            return positions
        except BinanceAPIException as exc:
            logger.exception("Binance API error during positions check: %s", exc)
            raise
        except Exception as exc:
            logger.exception("Failed to fetch positions: %s", exc)
            raise

    def get_symbol_info(self, symbol: str) -> dict[str, Any] | None:
        """Fetch exchange details (step size, tick size, precision) for a specific symbol."""
        logger.info("Fetching exchange info for symbol %s...", symbol)
        try:
            info = self.client.futures_exchange_info()
            for sym_info in info.get("symbols", []):
                if sym_info.get("symbol") == symbol:
                    return sym_info
            return None
        except Exception as exc:
            logger.exception("Failed to fetch symbol exchange info: %s", exc)
            return None


def _redact_sensitive(payload: dict[str, Any]) -> dict[str, Any]:
    redacted = dict(payload)
    sensitive_keys = {"signature", "api_key", "apiKey", "secret_key", "secret"}
    for key in redacted:
        if any(s in key.lower() for s in sensitive_keys):
            redacted[key] = "[REDACTED]"
    return redacted



