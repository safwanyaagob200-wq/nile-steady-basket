import unittest
from unittest import mock

import bot

COMMIT = "testcommit123"

ACCOUNT_WITH_DOMAINS = {
    "cash": "100000",
    "buying_power": "200000",
    "domains": [
        {"domain": "crypto", "domain_equity": "5000", "net_market_value": "0"},
        {
            "domain": "equities_options",
            "domain_equity": "100000",
            "attributed_cash": "100000",
            "net_market_value": "0",
        },
    ],
}

ACCOUNT_TOP_LEVEL_EQUITY = {"equity": "95000", "cash": "100000", "buying_power": "200000"}

ACCOUNT_CASH_ONLY = {"cash": "100000", "buying_power": "200000"}


class TestAccountShapes(unittest.TestCase):
    def test_equity_from_equities_options_domain(self):
        self.assertEqual(bot._account_equity(ACCOUNT_WITH_DOMAINS), 100000.0)

    def test_equities_options_domain_takes_precedence_over_cash(self):
        account = dict(ACCOUNT_WITH_DOMAINS)
        account["cash"] = "999999"
        self.assertEqual(bot._account_equity(account), 100000.0)

    def test_equity_falls_back_to_top_level_equity(self):
        self.assertEqual(bot._account_equity(ACCOUNT_TOP_LEVEL_EQUITY), 95000.0)

    def test_equity_falls_back_to_cash(self):
        self.assertEqual(bot._account_equity(ACCOUNT_CASH_ONLY), 100000.0)

    def test_equity_none_when_no_usable_field(self):
        self.assertIsNone(bot._account_equity({"buying_power": "200000"}))
        self.assertIsNone(bot._account_equity({}))
        self.assertIsNone(bot._account_equity(None))

    def test_run_live_uses_domain_equity_for_planning(self):
        positions_payload = {"items": []}
        orders_payload = {"items": []}

        def fake_request(method, path, api_key=None, payload=None):
            if path == bot.ACCOUNT_PATH:
                return 200, ACCOUNT_WITH_DOMAINS
            return (
                200,
                positions_payload if path == bot.POSITIONS_PATH else orders_payload,
            )

        with mock.patch.object(bot, "_request", side_effect=fake_request):
            with mock.patch.object(bot, "_place_orders", return_value=0) as place_orders:
                bot._run_live(COMMIT, "key", False)

        place_orders.assert_called_once()
        orders = place_orders.call_args[0][0]
        self.assertEqual(len(orders), 12)
        self.assertEqual(orders[0]["symbol"], "SPY")

    def test_run_live_trim_reads_items_positions(self):
        account = dict(ACCOUNT_WITH_DOMAINS)
        account["domains"] = [
            {
                "domain": "equities_options",
                "domain_equity": "93000",
                "attributed_cash": "93000",
                "net_market_value": "0",
            }
        ]
        positions_payload = {
            "items": [{"symbol": "SPY", "qty": "100"}, {"symbol": "QQQ", "qty": "50"}]
        }
        orders_payload = {"items": []}

        def fake_request(method, path, api_key=None, payload=None):
            if path == bot.ACCOUNT_PATH:
                return 200, account
            return (
                200,
                positions_payload if path == bot.POSITIONS_PATH else orders_payload,
            )

        with mock.patch.object(bot, "_request", side_effect=fake_request):
            with mock.patch.object(bot, "_place_orders", return_value=0) as place_orders:
                bot._run_live(COMMIT, "key", True)

        place_orders.assert_called_once()
        orders = place_orders.call_args[0][0]
        self.assertEqual([order["symbol"] for order in orders], ["SPY", "QQQ"])
        self.assertEqual([order["side"] for order in orders], ["sell", "sell"])
        self.assertEqual([order["qty"] for order in orders], ["50", "25"])
        self.assertEqual(
            [order["client_order_id"] for order in orders],
            [f"mf1.{COMMIT}.1", f"mf1.{COMMIT}.2"],
        )


class TestNormalizationReadsItems(unittest.TestCase):
    def test_normalize_positions_reads_items(self):
        positions = bot._normalize_positions(
            {"items": [{"symbol": "SPY", "qty": "100"}, {"symbol": "QQQ", "qty": "50"}]}
        )
        self.assertEqual(
            positions, [{"symbol": "SPY", "qty": "100"}, {"symbol": "QQQ", "qty": "50"}]
        )

    def test_normalize_positions_still_accepts_bare_list(self):
        positions = bot._normalize_positions([{"symbol": "SPY", "qty": "100"}])
        self.assertEqual(positions, [{"symbol": "SPY", "qty": "100"}])

    def test_normalize_orders_reads_items(self):
        orders = bot._normalize_orders(
            {"items": [{"id": 1, "client_order_id": "mf1.x.1"}]}
        )
        self.assertEqual(orders, [{"id": 1, "client_order_id": "mf1.x.1"}])

    def test_normalize_orders_still_accepts_bare_list(self):
        orders = bot._normalize_orders([{"id": 1}])
        self.assertEqual(orders, [{"id": 1}])


if __name__ == "__main__":
    unittest.main()
