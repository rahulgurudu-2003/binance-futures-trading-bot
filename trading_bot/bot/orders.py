from typing import Any


def build_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None = None,
    stop_price: str | None = None,
) -> dict[str, Any]:
    # Normalize order type for Binance
    # E.g. STOP_MARKET -> STOP_MARKET, STOP_LIMIT -> STOP
    binance_type = order_type
    if order_type == "STOP_LIMIT":
        binance_type = "STOP"

    params: dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": binance_type,
        "quantity": quantity,
    }

    if order_type == "LIMIT":
        if price is None:
            raise ValueError("price is required for LIMIT orders")
        params["price"] = price
        params["timeInForce"] = "GTC"

    elif order_type == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("stop_price is required for STOP_MARKET orders")
        params["stopPrice"] = stop_price

    elif order_type == "STOP_LIMIT":
        if price is None:
            raise ValueError("price is required for STOP_LIMIT orders")
        if stop_price is None:
            raise ValueError("stop_price is required for STOP_LIMIT orders")
        params["price"] = price
        params["stopPrice"] = stop_price
        params["timeInForce"] = "GTC"

    return params


def summarize_order_response(response: dict[str, Any]) -> dict[str, Any]:
    # Check if this is an algorithmic/conditional order response
    if "algoId" in response:
        return {
            "orderId": response.get("algoId"),
            "status": "NEW (Trigger Pending)",
            "executedQty": "0.00",
            "avgPrice": response.get("price") if response.get("price") and float(response.get("price")) > 0 else None,
            "type": response.get("orderType"),
            "side": response.get("side"),
            "stopPrice": response.get("triggerPrice"),
        }

    # Standard order response
    price = response.get("price", "0.00")
    avg_price = response.get("avgPrice", "0.00")
    if (not avg_price or float(avg_price) == 0.0) and price and float(price) > 0.0:
        avg_price = price

    return {
        "orderId": response.get("orderId"),
        "status": response.get("status"),
        "executedQty": response.get("executedQty", "0.00"),
        "avgPrice": avg_price,
        "type": response.get("type"),
        "side": response.get("side"),
        "stopPrice": response.get("stopPrice") if float(response.get("stopPrice", 0) or 0) > 0 else None,
    }



