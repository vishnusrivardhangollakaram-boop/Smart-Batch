"""Run all tests with python -m unittest discover -v from the repository root.

Import the original cases for automatic discovery. No API key, remote database,
network, OCR installation or payment account is needed.
"""

import io
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import store
from checks import OfferTest, WorkflowTest  # noqa: F401  (original regression suite)
from workflow import Stock, interpret, read_menu


class PackingNoteTests(unittest.TestCase):
    def test_clarification_preserves_the_count_and_menu(self):
        draft, _, question = interpret("42 brownies baked. 3 already reserved.", 7, 490)
        self.assertIn("pieces or boxes", question)
        self.assertEqual(
            (draft.count, draft.held, draft.pack, draft.price), (42, 3, 7, 490)
        )
        with self.assertRaises(ValueError):
            draft.calculate()

    def test_correction_replaces_the_initial_count(self):
        draft, evidence, question = interpret(
            "48 brownies baked. Final count 36. Two boxes already booked."
        )
        self.assertIsNone(question)
        self.assertEqual([role for _, role in evidence], ["total", "revision", "hold"])
        self.assertEqual(draft.calculate(), (4, 0, 1800))

    def test_net_quantity_keeps_its_loose_pieces(self):
        draft, _, _ = interpret("31 brownies left after keeping two boxes aside.")
        self.assertEqual(draft.calculate(), (5, 1, 2250))

    def test_menu_changes_pack_size_and_price(self):
        draft, _, _ = interpret("42 brownies baked. 3 boxes reserved.", 7, 490)
        self.assertEqual(draft.calculate(), (3, 0, 1470))

    def test_complete_boxes_never_round_up(self):
        for pieces in range(81):
            for size in (1, 4, 6, 10):
                with self.subTest(pieces=pieces, size=size):
                    stock = Stock(pieces, "pieces", "total", 0, "boxes", 0, size, 99)
                    boxes, loose, amount = stock.calculate()
                    self.assertEqual(boxes * size + loose, pieces)
                    self.assertTrue(0 <= loose < size)
                    self.assertEqual(amount, 99 * boxes)

    def test_unsupported_notes(self):
        for note in (
            "",
            " ",
            "A" * 351,
            "30 brownies and 24 cookies",
            "30 brownies. Offer singles from the same tray.",
            "10 brownies baked. 2 boxes reserved.",
            "30 brownies baked, 2 pieces damaged, 1 piece damaged",
        ):
            with self.subTest(note=note), self.assertRaises(ValueError):
                interpret(note)


class MenuReaderTests(unittest.TestCase):
    """Stub the OCR engine, exercising the actual image and menu validation."""

    def setUp(self):
        buffer = io.BytesIO()
        Image.new("RGB", (40, 30), "white").save(buffer, "PNG")
        self.png = buffer.getvalue()

    def test_single_menu(self):
        with patch(
            "workflow.subprocess.run",
            return_value=SimpleNamespace(stdout=b"Fudge brownies\nBox of 6 INR 450"),
        ) as engine:
            label, size, amount = read_menu(self.png)
            self.assertIn("Fudge", label)
            self.assertEqual((size, amount), (6, 450))
            self.assertEqual(engine.call_args.kwargs["timeout"], 7)

    def test_uncertain_menu_requires_manual_input(self):
        for text in (
            b"",
            b"Box of 6",
            b"INR 450",
            b"Box of 6 INR 450 INR 480",
            b"Box of 6 INR 450 discount",
            b"Pack of 6 INR 450.50",
        ):
            with (
                self.subTest(text=text),
                patch(
                    "workflow.subprocess.run", return_value=SimpleNamespace(stdout=text)
                ),
                self.assertRaises(ValueError),
            ):
                read_menu(self.png)

    def test_oversize_image_never_reaches_ocr(self):
        with patch("workflow.subprocess.run") as engine:
            with self.assertRaises(ValueError):
                read_menu(b"0" * 5_000_001)
            engine.assert_not_called()


class ListingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        database = patch.object(store, "DB", Path(directory.name) / "demo.sqlite")
        database.start()
        self.addCleanup(database.stop)
        self.args = [
            "owner",
            "rev1",
            "Fudge",
            6,
            450,
            3,
            "Pickup",
            int(time.time()) + 600,
        ]
        self.offer = store.publish(*self.args)

    def test_buyer_sees_only_public_fields(self):
        self.assertEqual(
            set(store.read(self.offer)),
            {"id", "item", "pack", "price", "available", "pickup", "cutoff", "stopped"},
        )
        self.assertIsNone(store.read("unknown"))

    def test_duplicate_listing_requires_stopping_first(self):
        self.args[1] = "rev2"
        with self.assertRaises(ValueError):
            store.publish(*self.args)
        self.assertTrue(store.stop("owner", self.offer))
        self.assertNotEqual(store.publish(*self.args), self.offer)

    def test_order_replay_does_not_reduce_stock_twice(self):
        for _ in range(2):
            self.assertEqual(store.order(self.offer, 2, "request"), 900)
        self.assertEqual(store.read(self.offer)["available"], 1)
        with self.assertRaises(ValueError):
            store.order(self.offer, 1, "request")
        self.assertEqual(store.read(self.offer)["available"], 1)

    def test_stale_cart_cannot_exceed_remaining_stock(self):
        store.order(self.offer, 2, "first")
        with self.assertRaises(ValueError):
            store.order(self.offer, 2, "second")
        self.assertEqual(store.order(self.offer, 1, "third"), 450)
        self.assertEqual(store.state(store.read(self.offer)), "Sold out")

    def test_invalid_cart_leaves_stock_intact(self):
        for qty in (True, 1.5, 0, -1, 4, "1"):
            with self.subTest(qty=qty), self.assertRaises(ValueError):
                store.order(self.offer, qty, "invalid")
        self.assertEqual(store.read(self.offer)["available"], 3)

    def test_closed_offer_rejects_new_but_preserves_confirmed_order(self):
        store.order(self.offer, 1, "confirmed")
        store.stop("owner", self.offer)
        self.assertEqual(store.order(self.offer, 1, "confirmed"), 450)
        self.assertEqual(store.state(store.read(self.offer)), "Sales stopped")
        with self.assertRaises(ValueError):
            store.order(self.offer, 1, "late")

    def test_cutoff_is_exclusive(self):
        with patch("store.time.time", return_value=self.args[-1]):
            self.assertEqual(store.state(store.read(self.offer)), "Expired")
            with self.assertRaises(ValueError):
                store.order(self.offer, 1, "deadline")

    def test_invalid_offer_cannot_be_published(self):
        for index, value in ((2, ""), (3, 0), (4, 0), (5, 0), (6, " "), (7, 0)):
            invalid = self.args.copy()
            invalid[0] = "second-seller"
            invalid[1] = "other-revision"
            invalid[index] = value
            with self.subTest(field=index), self.assertRaises(ValueError):
                store.publish(*invalid)


if __name__ == "__main__":
    unittest.main()
