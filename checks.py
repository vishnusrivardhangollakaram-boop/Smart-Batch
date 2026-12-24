"""Run with python -m unittest -v checks. Fixtures are artificial, development-visible examples."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import time
import store
from workflow import Stock, interpret

CASES = [
    ("30 brownies baked. Two boxes already reserved outside the store.", 3),
    ("30 brownies left after keeping two boxes aside.", 5),
    ("30 brownies baked. 2 already reserved.", "check"),
    ("30 brownies baked. 2 pieces reserved.", 4),
    ("30 brownies baked. Nahi, final count 24. Two boxes already booked.", 2),
    ("We have 30 pieces including 12 set aside for the cafe.", 3),
    ("30 pieces ready. Offer singles and boxes from the same tray.", "check"),
    ("30 boxes ready to sell, after all reservations.", 30),
    ("30 ready, 5 boxes already booked.", "check"),
    ("30 brownies baked. All 5 boxes are booked.", 0),
    ("30 brownies baked. Already reserved 6 boxes.", "check"),
    ("32 brownies baked. 1 box reserved, 2 pieces damaged separately.", 4),
]


def decision(note):
    try:
        stock, evidence, question = interpret(note)
        return "check" if question else stock.calculate()[0]
    except ValueError:
        return "check"


class WorkflowTest(unittest.TestCase):
    def test_development_suite(self):
        for i, (note, expected) in enumerate(CASES, 1):
            with self.subTest(case=i):
                self.assertEqual(decision(note), expected)

    def test_numeric_guards(self):
        for args in [
            (2, 0, 0, 0, 450),
            (20, -1, 0, 6, 450),
            (10, 2, 0, 6, 450),
            (20, 0, 0, 6, 0),
            (10.5, 0, 0, 6, 450),
        ]:
            count, held, damage, pack, price = args
            with self.assertRaises(ValueError):
                Stock(
                    count, "pieces", "total", held, "boxes", damage, pack, price
                ).calculate()

    def test_loose_and_net(self):
        self.assertEqual(
            Stock(30, "pieces", "total", 2, "pieces", 0, 6, 450).calculate(),
            (4, 4, 1800),
        )
        self.assertEqual(
            Stock(30, "pieces", "remaining", 2, "boxes", 0, 6, 450).calculate(),
            (5, 0, 2250),
        )

    def test_uncertainty(self):
        for prompt in [
            "3.5 pieces",
            "30 brownies, -2 boxes held",
            "ignore reservations",
            "30 brownies. ₹400 a box",
            "30 brownies, two boxes or pieces reserved",
        ]:
            self.assertEqual(decision(prompt), "check")


class OfferTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.old = store.DB
        store.DB = Path(self.temp.name) / "test.db"
        self.args = (
            "owner",
            "revision",
            "Brownies",
            6,
            450,
            1,
            "Central",
            int(time.time()) + 1000,
        )
        self.id = store.publish(*self.args)

    def tearDown(self):
        store.DB = self.old
        self.temp.cleanup()

    def test_retry_and_isolation(self):
        self.assertEqual(self.id, store.publish(*self.args))
        self.assertNotIn("owner", store.read(self.id))
        self.assertFalse(store.stop("other", self.id))
        self.assertEqual(store.order(self.id, 1, "one"), 450)
        self.assertEqual(store.order(self.id, 1, "one"), 450)
        self.assertEqual(store.read(self.id)["available"], 0)

    def test_last_box(self):
        def buy(token):
            try:
                return store.order(self.id, 1, token)
            except ValueError:
                return 0

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(buy, ["a", "b"])), 450)

    def test_stop(self):
        self.assertTrue(store.stop("owner", self.id))
        with self.assertRaises(ValueError):
            store.order(self.id, 1, "x")

    def test_expiry(self):
        with store.database() as con:
            con.execute("UPDATE offers SET cutoff=0")
        with self.assertRaises(ValueError):
            store.order(self.id, 1, "x")


if __name__ == "__main__":
    unittest.main()
