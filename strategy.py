"""Pure paper-trading logic for a diversified US-equity ETF basket.

No network access and no API keys live in this module.
"""

from decimal import Decimal

BASKET = [
    ("SPY", 12000),
    ("QQQ", 7000),
    ("DIA", 4000),
    ("IWM", 3000),
    ("GLD", 4000),
    ("XLV", 3000),
    ("XLP", 3000),
    ("XLU", 2000),
    ("SCHD", 2500),
    ("VTV", 2500),
    ("XLE", 1500),
    ("EFA", 1500),
]

BASKET_TOTAL = 46000
PAPER_EQUITY = 100000
ADD_GUARD = 96000
TRIM_GUARD = 94000
CENT = Decimal("0.01")
QTY_PLACES = Decimal("0.000001")


def _money(value: Decimal) -> str:
    value = value.quantize(CENT)
    if value == value.to_integral_value():
        return str(int(value))
    return f"{value:.2f}"


def _qty(value: Decimal) -> str:
    value = value.quantize(QTY_PLACES)
    text = format(value.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _scale(equity: float) -> Decimal:
    if equity >= PAPER_EQUITY:
        return Decimal(1)
    return Decimal(str(equity)) / Decimal(str(PAPER_EQUITY))


def plan_orders(existing_symbols, equity, commit8):
    """Build buy orders for the target basket.

    Returns an empty list when the drawdown guard is tripped. With equity
    below the full paper account, every target notional is scaled proportionally
    so exposure stays at 46% of equity. Symbols already held are skipped.
    """
    equity = float(equity)
    if equity < ADD_GUARD:
        return []

    existing = {str(symbol).upper() for symbol in (existing_symbols or ())}
    scale = _scale(equity)
    orders = []
    targets = []

    for index, (symbol, target) in enumerate(BASKET, start=1):
        if symbol in existing:
            continue
        targets.append((index, symbol, Decimal(target) * scale))

    # Round each leg to cents, then put any aggregate rounding residual on the
    # largest leg so the total stays exactly proportional to equity.
    rounded = [(index, symbol, value.quantize(CENT)) for index, symbol, value in targets]
    desired_total = sum((value for _, _, value in targets), Decimal(0)).quantize(CENT)
    residual = desired_total - sum((value for _, _, value in rounded), Decimal(0))
    if residual != 0 and rounded:
        largest = max(range(len(rounded)), key=lambda i: rounded[i][2])
        index, symbol, value = rounded[largest]
        rounded[largest] = (index, symbol, value + residual)

    for index, symbol, notional in rounded:
        orders.append(
            {
                "client_order_id": f"mf1.{commit8}.{index}",
                "symbol": symbol,
                "asset_class": "stock",
                "side": "buy",
                "notional": _money(notional),
                "type": "market",
                "time_in_force": "day",
            }
        )

    return orders


def trim_plan(positions, equity, commit8, start_n=1):
    """Sell half of every position when equity is below the trim guard.

    ``positions`` may be a list of ``{"symbol": ..., "qty": ...}`` mappings or
    ``(symbol, qty)`` pairs. Order ids continue at ``start_n`` so trimming never
    collides with previously submitted buys.
    """
    equity = float(equity)
    if equity >= TRIM_GUARD:
        return []
    if positions is None:
        return []

    if isinstance(positions, dict):
        items = list(positions.items())
    else:
        items = list(positions)

    orders = []
    for offset, position in enumerate(items):
        if isinstance(position, dict):
            symbol = position.get("symbol") or position.get("sym") or position.get("ticker")
            qty_raw = position.get("qty")
            if qty_raw is None:
                qty_raw = position.get("quantity")
            if qty_raw is None:
                qty_raw = position.get("position_qty")
            if qty_raw is None:
                qty_raw = position.get("shares")
        else:
            symbol, qty_raw = position[0], position[1]

        if not symbol or qty_raw is None:
            continue

        qty = Decimal(str(qty_raw))
        if qty <= 0:
            continue

        half = (qty / Decimal(2)).quantize(QTY_PLACES)
        orders.append(
            {
                "client_order_id": f"mf1.{commit8}.{start_n + offset}",
                "symbol": symbol,
                "asset_class": "stock",
                "side": "sell",
                "qty": _qty(half),
                "type": "market",
                "time_in_force": "day",
            }
        )

    return orders
