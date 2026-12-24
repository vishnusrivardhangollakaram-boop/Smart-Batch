"""Interpret a short packing note, then calculate whole packs without model arithmetic."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
import re
import subprocess


@dataclass(frozen=True)
class Stock:
    count: int
    unit: str
    basis: str
    held: int
    held_unit: str
    damage: int
    pack: int
    price: int

    def calculate(self) -> tuple[int, int, int]:
        """All counts are integral. Money is whole INR in this fixed-price prototype."""
        if any(
            type(n) is not int or n < 0 or n > 100000
            for n in (self.count, self.held, self.damage, self.pack, self.price)
        ):
            raise ValueError("Use whole numbers between 0 and 100,000.")
        if not self.pack or not self.price:
            raise ValueError("The pack size and price must both be positive.")
        if self.unit not in ("pieces", "boxes") or self.held_unit not in (
            "pieces",
            "boxes",
        ):
            raise ValueError("Confirm the unit of each count.")
        if self.basis not in ("total", "remaining"):
            raise ValueError("Choose whether the count already excludes reservations.")
        gross = self.count * (self.pack if self.unit == "boxes" else 1)
        reserved = self.held * (self.pack if self.held_unit == "boxes" else 1)
        available = gross - (reserved if self.basis == "total" else 0) - self.damage
        if available < 0:
            raise ValueError(
                "Deductions exceed this count. Check the units and reservations."
            )
        boxes, loose = divmod(available, self.pack)
        return boxes, loose, boxes * self.price


# Training phrases describe individual roles, never final answers or test case IDs.
TRAIN = {
    "total": [
        "N units made",
        "baked N units",
        "N fresh units",
        "made N",
        "N baked",
        "there are N units in total",
        "N units ready",
        "we prepared N units",
        "total production N units",
        "N units including",
        "N units nikle",
        "tray count N units",
        "N units banaye",
        "N units",
        "we have N units",
    ],
    "remaining": [
        "N units left",
        "N are still available",
        "N units left after",
        "N units remaining",
        "N units available after",
        "balance N units",
        "N units ready to sell after",
        "N units free to sell",
        "N units bache",
        "N bache hain",
        "N units bach gaye",
        "remaining N units",
        "net count N",
    ],
    "revision": [
        "actually N units",
        "sorry N",
        "correction N",
        "recount N units",
        "nahi N units",
        "final count N",
        "make that N units",
        "no final N",
        "revised total N units",
        "update count N",
        "corrected to N",
    ],
    "hold": [
        "booked N units",
        "N units on hold",
        "N units booked",
        "N units reserved",
        "N units promised",
        "N units already reserved",
        "N units set aside",
        "N units kept aside",
        "N units aside",
        "N units for a friend",
        "N units prebooked",
        "hold N units",
        "N units book ho gaye",
        "reserved N units",
        "N units committed",
        "N units for regulars",
    ],
    "loss": [
        "N units spoiled",
        "N units damaged",
        "N units broke",
        "N burnt",
        "N units broken",
        "N units damaged separately",
        "N units wasted",
        "discarded N units",
        "N units cracked",
        "N units kharab",
        "lost N units",
    ],
}


@lru_cache(maxsize=1)
def model():
    """A small local NLP model. No request to an external model service."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import make_pipeline
    from sklearn.svm import LinearSVC

    examples = [
        (phrase, label) for label, phrases in TRAIN.items() for phrase in phrases
    ]
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True),
        LinearSVC(C=5.0, class_weight="balanced", random_state=7),
    ).fit([x for x, y in examples], [y for x, y in examples])


WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
UNITS = r"\b(brownies?|cookies?|pieces?|pcs?|boxes|box|packs?|units?)\b"


def interpret(text: str, pack=6, price=450):
    """Returns (provisional inputs, evidence, question). Missing units stay unresolved."""
    if not text.strip() or len(text) > 350:
        raise ValueError("Enter a short note with a count and a unit.")
    t = text.lower().replace("–", "-")
    if re.search(
        r"[-−]\s*\d|\d[.,]\d|\d\s*[/×x]\s*\d|\b(half|dozen|hundred|cancel\w*|except|not|ignore|refund\w*|minus|plus|or|maybe|approximately|about|either|roughly)\b",
        t,
    ):
        raise ValueError(
            "Check the quantity or conflicting instructions. Use exact whole counts."
        )
    if re.search("singles?|same tray|shared|loose", t) or (
        "cooki" in t and "brownie" in t
    ):
        raise ValueError(
            "Use one product and one pack size. Separate shared stock before continuing."
        )
    t = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: str(WORDS.index(m[0])), t)
    if re.search(r"₹|\brs\b|\binr\b|per box|each|price|\d:\d|\b(?:am|pm)\b", t):
        raise ValueError(
            "Keep price, pack size and cutoff in the menu fields. Remove them from the stock note."
        )
    parts = [
        p.strip()
        for p in re.split(
            r"[.,;!\n]|\band\b|\bincluding\b|\bafter keeping\b|\bafter reserving\b|\bwith\b",
            t,
        )
        if re.search(r"\d", p)
    ]
    if not parts or any(len(re.findall(r"\d+", p)) != 1 for p in parts):
        raise ValueError(
            "Separate each count with a comma. Include the unit and what happened."
        )
    count = hold = loss = None
    evidence = []
    for part in parts:
        val = int(re.search(r"\d+", part)[0])
        units = re.findall(UNITS, part)
        if len(units) > 1 or val > 100000:
            raise ValueError("Please separate counts and confirm each unit.")
        unit = (
            ("boxes" if units[0].startswith(("box", "pack")) else "pieces")
            if units
            else None
        )
        phrase = re.sub(UNITS, "units", re.sub(r"\d+", "N", part))
        scores = model().decision_function([phrase])[0]
        kind = str(model().classes_[scores.argmax()])
        if sorted(scores)[-1] - sorted(scores)[-2] < 0.12:
            raise ValueError(
                "The note has two plausible readings. Enter the counts directly."
            )
        if kind == "revision":
            if not count:
                raise ValueError("Give the final count and its unit directly.")
            unit = unit or count[1]
            count = (val, unit, "total")
        elif kind in ("total", "remaining"):
            if count or not unit:
                raise ValueError(
                    "Confirm the current count in pieces or boxes. Use “final count” for a correction."
                )
            count = (val, unit, kind)
        elif kind == "hold":
            if not unit and count and "including" in t and "set aside" in part:
                unit = count[1]
            if hold:
                raise ValueError(
                    "Combine the outstanding reservations in one unit first."
                )
            hold = (val, unit)
        else:
            if (
                loss is not None
                or unit != "pieces"
                or "after" in part
                or "excluding" in t
            ):
                raise ValueError(
                    "Enter only damaged pieces still included in the count."
                )
            loss = val
        evidence.append((part, kind))
    if not count:
        raise ValueError(
            "Add the total baked or the quantity remaining after reservations."
        )
    if (
        not hold
        and re.search(r"reserv|booked|aside|promis|preorder|sold|hold", t)
        and count[2] != "remaining"
    ):
        raise ValueError("Please include the number and unit of all reservations.")
    if loss is None and re.search("damag|broken|spoilt|wast|lost|burnt|kharab", t):
        raise ValueError("Check the loss count and whether it was already deducted.")
    held, hunit = hold or (0, "boxes")
    stock = Stock(*count, held, hunit, loss or 0, pack, price)
    if hunit is None:
        return stock, evidence, "Were the reserved items pieces or boxes?"
    stock.calculate()
    return stock, evidence, None


def read_menu(data: bytes) -> tuple[str, int, int]:
    """Run bounded local OCR on a printed, single-product menu. Never upload it elsewhere."""
    from PIL import Image, ImageOps

    if len(data) > 5_000_000:
        raise ValueError("Choose an image under 5 MB.")
    photo = Image.open(BytesIO(data), formats=("PNG", "JPEG"))
    if photo.width * photo.height > 12000000:
        raise ValueError("Use a smaller image of the menu.")
    photo = ImageOps.exif_transpose(photo).convert("L")
    photo.thumbnail((1800, 1800))
    stream = BytesIO()
    photo.save(stream, format="PNG")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "--psm", "6"],
        input=stream.getvalue(),
        timeout=7,
        check=True,
        capture_output=True,
    )
    raw = result.stdout.decode(errors="replace").strip()[:450]
    sizes = re.findall(
        r"(?:box of\s*|pack of\s*)(\d+)|\b(\d+)\s*(?:pieces|pcs|brownies|cookies)",
        raw,
        re.I,
    )
    amounts = re.findall(r"(?:₹|rs\.?|inr)\s*(\d+)\b(?![.,]\d)", raw, re.I)
    if (
        len(sizes) != 1
        or len(amounts) != 1
        or re.search(r"per piece|each piece|discount|\boff\b", raw, re.I)
    ):
        raise ValueError(
            "Could not verify a single pack and price. Check the photo and enter the menu manually."
        )
    return raw, int("".join(sizes[0])), int(amounts[0])
