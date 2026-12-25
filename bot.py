#!/usr/bin/env python3
"""Paper-trading bot for predicted.gg US equities.

Default mode is dry-run: it prints the planned orders and places nothing.
Use --live to submit orders with a Bearer API key. The key is never printed.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

from strategy import plan_orders, trim_plan

API_BASE = "https://predicted.gg"
ACCOUNT_PATH = "/v1/account"
POSITIONS_PATH = "/v1/positions"
ORDERS_PATH = "/v1/orders"
TIMEOUT = 30


class ApiError(Exception):
    pass


def _request(method, path, api_key=None, payload=None):
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        API_BASE + path, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read().decode("utf-8", errors="replace")
            status = getattr(response, "status", None) or response.getcode()
            if not body:
                return status, None
            try:
                return status, json.loads(body)
            except json.JSONDecodeError as exc:
                raise ApiError(f"invalid JSON from {path}") from exc
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise ApiError(f"HTTP {exc.code} from {path}: {detail}") from None
    except urllib.error.URLError as exc:
        raise ApiError(f"network error contacting {path}: {exc.reason}") from None


def _extract_list(payload, keys):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, list):
                return value
        for value in payload.values():
            if isinstance(value, dict):
                nested = _extract_list(value, keys)
                if nested:
                    return nested
    return []


def _find_number(payload, keys):
    if isinstance(payload, dict):
        for key in keys:
            if key in payload:
                value = payload[key]
                if isinstance(value, bool):
                    continue
                if isinstance(value, (int, float)):
                    return float(value)
                if isinstance(value, str):
                    try:
                        return float(value)
                    except ValueError:
                        pass
        for value in payload.values():
            found = _find_number(value, keys)
            if found is not None:
                return found
    elif isinstance(payload, list):
        for value in payload:
            found = _find_number(value, keys)
            if found is not None:
                return found
    return None


def _account_equity(account):
    """Return account equity for planning.

    The live account shape nests equity under the equities_options domain
    (``domain_equity``) with no top-level equity field. Fall back to a
    top-level equity-like field, then to cash.
    """
    if not isinstance(account, dict):
        return None
    domains = account.get("domains")
    if isinstance(domains, list):
        for domain in domains:
            if not isinstance(domain, dict):
                continue
            if domain.get("domain") != "equities_options":
                continue
            value = domain.get("domain_equity")
            if value is None or isinstance(value, bool):
                continue
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    equity = _find_number(
        account, ("equity", "total_equity", "account_equity", "portfolio_value", "equity_value")
    )
    if equity is not None:
        return equity
    return _find_number(account, ("cash",))


def _normalize_positions(payload):
    positions = []
    for item in _extract_list(payload, ("items", "positions", "data", "results", "holdings")):
        if not isinstance(item, dict):
            continue
        symbol = item.get("symbol") or item.get("sym") or item.get("ticker")
        qty = item.get("qty")
        if qty is None:
            qty = item.get("quantity")
        if qty is None:
            qty = item.get("position_qty")
        if qty is None:
            qty = item.get("shares")
        if symbol and qty is not None:
            positions.append({"symbol": symbol, "qty": qty})
    return positions


def _normalize_orders(payload):
    orders = _extract_list(payload, ("items", "orders", "data", "results"))
    return [order for order in orders if isinstance(order, dict)]


def _order_suffix(order):
    order_id = str(order.get("client_order_id", ""))
    prefix = "mf1."
    if not order_id.startswith(prefix):
        return None
    suffix = order_id[len(prefix):]
    if suffix.isdigit():
        return int(suffix)
    return None


def _next_start_n(orders):
    suffixes = [_order_suffix(order) for order in orders]
    suffixes = [suffix for suffix in suffixes if suffix is not None]
    return max(suffixes, default=0) + 1


def _filled_qty(response):
    if not isinstance(response, dict):
        return None
    for key in ("filled_qty", "filledQuantity", "filled_quantity", "executed_qty"):
        if key in response:
            return response[key]
    nested = response.get("order")
    if isinstance(nested, dict):
        for key in ("filled_qty", "filledQuantity", "filled_quantity", "executed_qty"):
            if key in nested:
                return nested[key]
    return None


def _print_result(order, status, response):
    filled = _filled_qty(response)
    print(
        f"POST {order['symbol']} -> status={status} "
        f"filled_qty={filled if filled is not None else 'n/a'}"
    )


def _place_orders(orders, api_key):
    if not orders:
        print("No orders to place.", file=sys.stderr)
        return 0
    for order in orders:
        status, response = _request("POST", "/v1/orders", api_key, order)
        _print_result(order, status, response)
    return 0


def _run_live(commit8, api_key, trim):
    account = _request("GET", ACCOUNT_PATH, api_key)[1]
    equity = _account_equity(account)
    if equity is None:
        raise ApiError(f"account response from {ACCOUNT_PATH} has no equity value")

    positions = _normalize_positions(_request("GET", POSITIONS_PATH, api_key)[1])
    orders = _normalize_orders(_request("GET", ORDERS_PATH, api_key)[1])

    if trim:
        plan = trim_plan(positions, equity, commit8, _next_start_n(orders))
    else:
        plan = plan_orders({position["symbol"] for position in positions}, equity, commit8)

    return _place_orders(plan, api_key)


def _run_dry_trim(commit8):
    # No positions are available without a live fetch; an empty plan is the
    # honest dry-run result for the trim branch.
    plan = trim_plan([], 0.0, commit8, 1)
    print(json.dumps(plan, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Paper-trade a diversified US-equity ETF basket on predicted.gg."
    )
    parser.add_argument("--dry-run", action="store_true", help="print planned orders and place nothing (default)")
    parser.add_argument("--live", action="store_true", help="place orders with the API key")
    parser.add_argument("--trim", action="store_true", help="run the drawdown trim plan")
    args = parser.parse_args(argv)

    commit8 = os.environ.get("COMMIT8")
    if not commit8:
        print("ERROR: COMMIT8 environment variable is required", file=sys.stderr)
        return 2

    if args.live:
        api_key = os.environ.get("CT_API_KEY")
        if not api_key:
            print("ERROR: CT_API_KEY environment variable is required for --live", file=sys.stderr)
            return 2
        try:
            return _run_live(commit8, api_key, args.trim)
        except ApiError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    if args.trim:
        return _run_dry_trim(commit8)

    plan = plan_orders(set(), 100000.0, commit8)
    print(json.dumps(plan, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
