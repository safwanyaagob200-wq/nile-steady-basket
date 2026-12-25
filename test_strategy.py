import unittest
from decimal import Decimal

from strategy import BASKET, plan_orders, trim_plan

COMMIT = "testcommit123"


class TestBasket(unittest.TestCase):
    def test_basket_has_twelve_etfs_and_sums_to_46000(self):
        self.assertEqual(len(BASKET), 12)
        self.assertEqual(sum(notional for _, notional in BASKET), 46000)

    def test_full_basket_places_twelve_sequential_buy_orders(self):
        orders = plan_orders(set(), 100000, COMMIT)
        self.assertEqual(len(orders), 12)
        self.assertEqual(
            [order["client_order_id"] for order in orders],
            [f"mf1.{COMMIT}.{index}" for index in range(1, 13)],
        )
        self.assertEqual(
            sum(Decimal(order["notional"]) for order in orders), Decimal("46000")
        )
        for order in orders:
            self.assertEqual(order["asset_class"], "stock")
            self.assertEqual(order["side"], "buy")
            self.assertEqual(order["type"], "market")
            self.assertEqual(order["time_in_force"], "day")

    def test_held_symbols_are_skipped_and_ids_stay_stable(self):
        orders = plan_orders({"SPY", "QQQ"}, 100000, COMMIT)
        self.assertEqual(len(orders), 10)
        symbols = {order["symbol"] for order in orders}
        self.assertNotIn("SPY", symbols)
        self.assertNotIn("QQQ", symbols)
        self.assertIn("DIA", symbols)
        by_symbol = {order["symbol"]: order for order in orders}
        self.assertEqual(by_symbol["DIA"]["client_order_id"], f"mf1.{COMMIT}.3")
        self.assertEqual(by_symbol["EFA"]["client_order_id"], f"mf1.{COMMIT}.12")

    def test_scaled_down_proportionally_below_full_equity(self):
        orders = plan_orders(set(), 98000, COMMIT)
        self.assertEqual(len(orders), 12)
        self.assertEqual(
            sum(Decimal(order["notional"]) for order in orders), Decimal("45080")
        )
        self.assertEqual(orders[0]["notional"], "11760")

    def test_drawdown_guard_blocks_buys_under_96000(self):
        self.assertEqual(plan_orders(set(), 95999.99, COMMIT), [])
        self.assertEqual(plan_orders(set(), 96000, COMMIT)[0]["symbol"], "SPY")


class TestTrim(unittest.TestCase):
    POSITIONS = [
        {"symbol": "SPY", "qty": "100"},
        {"symbol": "QQQ", "qty": "50"},
        {"symbol": "DIA", "qty": "10"},
    ]

    def test_trim_sells_half_of_each_position_below_94000(self):
        orders = trim_plan(self.POSITIONS, 93999, COMMIT, 1)
        self.assertEqual(len(orders), 3)
        for order, position in zip(orders, self.POSITIONS):
            self.assertEqual(order["side"], "sell")
            self.assertEqual(order["symbol"], position["symbol"])
            self.assertEqual(order["qty"], str(int(position["qty"]) // 2))
        self.assertEqual([order["client_order_id"] for order in orders], [
            f"mf1.{COMMIT}.1",
            f"mf1.{COMMIT}.2",
            f"mf1.{COMMIT}.3",
        ])

    def test_trim_does_nothing_at_or_above_94000(self):
        self.assertEqual(trim_plan(self.POSITIONS, 94000, COMMIT, 1), [])
        self.assertEqual(trim_plan(self.POSITIONS, 100000, COMMIT, 1), [])

    def test_trim_ids_continue_from_start_n(self):
        orders = trim_plan(self.POSITIONS, 93000, COMMIT, 13)
        self.assertEqual(
            [order["client_order_id"] for order in orders],
            [f"mf1.{COMMIT}.{index}" for index in range(13, 16)],
        )


if __name__ == "__main__":
    unittest.main()
