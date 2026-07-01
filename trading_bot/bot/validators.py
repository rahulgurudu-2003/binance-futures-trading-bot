from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP


VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"}


class ValidationError(ValueError):
    """Raised when CLI input is invalid."""


def validate_side(side: str) -> str:
    normalized = side.upper()
    if normalized not in VALID_SIDES:
        raise ValidationError("side must be BUY or SELL")
    return normalized


def validate_order_type(order_type: str) -> str:
    normalized = order_type.upper().replace("-", "_")
    if normalized not in VALID_ORDER_TYPES:
        raise ValidationError("type must be MARKET, LIMIT, STOP_MARKET, or STOP_LIMIT")
    return normalized


def validate_positive_decimal(value: str, field_name: str) -> str:
    try:
        decimal_value = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValidationError(f"{field_name} must be a valid number") from exc

    if decimal_value <= 0:
        raise ValidationError(f"{field_name} must be greater than zero")

    return format(decimal_value, "f")


def validate_symbol(symbol: str) -> str:
    normalized = symbol.upper().strip()
    if not normalized:
        raise ValidationError("symbol is required")
    if not normalized.endswith("USDT"):
        raise ValidationError("symbol should be a USDT-M futures symbol, e.g. BTCUSDT")
    return normalized


def format_price(price: Decimal | str, tick_size_str: str) -> str:
    """Format price to be an exact multiple of the tick size."""
    p = Decimal(str(price))
    tick = Decimal(str(tick_size_str))
    rounded = (p / tick).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * tick
    decimals = len(tick_size_str.split(".")[1]) if "." in tick_size_str else 0
    return f"{rounded:.{decimals}f}"


def format_quantity(quantity: Decimal | str, step_size_str: str) -> str:
    """Format quantity to be an exact multiple of the step size (rounding down)."""
    q = Decimal(str(quantity))
    step = Decimal(str(step_size_str))
    rounded = (q / step).quantize(Decimal("1"), rounding=ROUND_DOWN) * step
    decimals = len(step_size_str.split(".")[1]) if "." in step_size_str else 0
    return f"{rounded:.{decimals}f}"


