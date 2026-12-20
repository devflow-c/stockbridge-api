import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import stock
from demo import run


class JournalTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "test.sqlite"
        stock.setup(self.path)

    def move(self, key="A", delta=5, sku="FILTER"):
        return stock.apply(self.path, {"id": key, "sku": sku, "delta": delta})[0]

    def test_http_sequence(self):
        data = run()
        self.assertEqual([x["http"] for x in data["requests"]], [201, 200, 201, 409, 409])
        self.assertEqual(data["stock"]["FILTER"], 13)
        self.assertEqual(len(data["journal"]), 2)

    def test_concurrent_retries(self):
        with ThreadPoolExecutor(8) as pool:
            codes = list(pool.map(self.move, ["A"] * 32))
        self.assertCountEqual(codes, [201] + [200] * 31)
        self.assertEqual(stock.snapshot(self.path)["FILTER"], 17)

    def test_competing_orders(self):
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda key: self.move(key, -10), ["A", "B"]))
        self.assertCountEqual(codes, [201, 409])
        self.assertEqual(stock.snapshot(self.path)["FILTER"], 2)

    def test_restart_and_cursor(self):
        self.move()
        stock.setup(self.path)
        self.assertEqual(self.move(), 200)
        self.move("B", -1)
        self.assertEqual([x["id"] for x in stock.events(self.path, 1)], ["B"])

    def test_validation(self):
        for delta in [True, 0, "5", 100001, None, 1.5]:
            self.assertEqual(self.move(delta=delta), 422)
        self.assertEqual(self.move(sku="UNKNOWN"), 422)
        self.assertEqual(stock.events(self.path), [])

    def test_conflict_preserves_balance(self):
        self.move()
        self.assertEqual(self.move(sku="VALVE"), 409)
        self.assertEqual(stock.snapshot(self.path), dict(stock.OPENING, FILTER=17))
