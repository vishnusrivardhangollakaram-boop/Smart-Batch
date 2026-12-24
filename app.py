"""Smart Batch | Merchant packing note -> checked stock -> customer link.

Run with streamlit run app.py. All listings and reservations are simulated.
There is no login, payment processor, merchant API or external inference service.
"""

from __future__ import annotations

import secrets
import time
from dataclasses import replace
from datetime import datetime, timedelta
from html import escape
from subprocess import SubprocessError
from urllib.parse import urlsplit

import streamlit as st
from PIL.Image import DecompressionBombError

import store
import ui
from workflow import Stock, interpret, read_menu

st.set_page_config(
    page_title="Smart Batch",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="collapsed",
)
s = st.session_state
EXAMPLES = {
    "Fresh batch": "30 brownies baked. Two boxes already reserved.",
    "After holds": "30 brownies left after keeping two boxes aside.",
    "Correction": "30 brownies baked. Nahi, final count 24. Two boxes already booked.",
    "Unclear": "30 brownies baked. 2 already reserved.",
    "Damage": "32 brownies baked. 1 box reserved, 2 pieces damaged separately.",
    "Sold out": "30 brownies baked. All 5 boxes are booked.",
}
SAMPLE = "Fudge brownies"
now = lambda: datetime.now(ui.IST)


def init():
    s.setdefault("owner", secrets.token_urlsafe(24))
    s.setdefault("changes", [])
    s.setdefault("events", [])
    s.setdefault("screen", "start")
    s.setdefault("draft", EXAMPLES["Fresh batch"])
    s.setdefault("item", SAMPLE)
    s.setdefault("pack", 6)
    s.setdefault("price", 450)
    s.setdefault("pickup", "Indiranagar, Bengaluru")
    s.setdefault("started", time.monotonic())
    s.setdefault("revision", secrets.token_urlsafe(18))
    s.setdefault(
        "cutoff",
        datetime.combine(
            now().date() + timedelta(days=int(now().hour >= 18)),
            datetime.min.time(),
            tzinfo=ui.IST,
        ).replace(hour=18),
    )
    s.setdefault("events_started", False)
    if not s.events_started:
        event("batch_started")
        s.events_started = True


def event(kind):
    s.events.append((kind, round(time.monotonic() - s.started, 1)))


def go(page):
    s.screen = page
    st.rerun()


def reset():
    for k in list(s.keys()):
        if k not in ("owner", "changes"):
            del s[k]
    st.rerun()


def quantity(boxes):
    return f"{boxes} box" if boxes == 1 else f"{boxes} boxes"


def load_example():
    if s.example:
        s.draft = EXAMPLES[s.example]
        s.note_input = s.draft
        s.pop("issue", None)


def new_draft():
    s.revision = secrets.token_urlsafe(18)
    s.pop("approval", None)


def start():
    ui.hero("Sell today’s batch", "Check what’s left before you share.")
    ui.progress(0)
    left, right = st.columns([1.35, 1], gap="medium")
    with left, st.container(key="cardinput"):
        ui.heading("What did you pack?")
        ui.note("Try a sample or type a fresh count. Leave customer details out.")
        st.segmented_control(
            "Sample notes",
            list(EXAMPLES),
            selection_mode="single",
            on_change=load_example,
            key="example",
            label_visibility="collapsed",
        )
        if "note_input" not in s:
            s.note_input = s.draft
        s.draft = st.text_area(
            "Packing note",
            height=103,
            max_chars=350,
            key="note_input",
            placeholder="Example: 24 brownies baked, one box reserved.",
        )
        if s.get("issue"):
            st.warning(s.issue)
        if st.button(
            "Prepare draft",
            type="primary",
            icon=":material/auto_awesome:",
            width="stretch",
        ):
            s.pop("issue", None)
            try:
                with st.spinner("Checking quantities…"):
                    s.stock, s.evidence, s.question = interpret(
                        s.draft, s.pack, s.price
                    )
                new_draft()
                event("clarification_shown" if s.question else "draft_ready")
                go("clarify" if s.question else "review")
            except ValueError as err:
                s.issue = str(err)
                st.rerun()
            except (ImportError, RuntimeError):
                s.issue = "The reader is unavailable. Use manual entry instead."
                st.rerun()
        if st.button("Enter counts manually", width="stretch"):
            s.stock = Stock(0, "pieces", "total", 0, "boxes", 0, s.pack, s.price)
            s.evidence = []
            new_draft()
            go("manual")
        st.caption("A local language model reads the note. You approve every listing.")
    with right, st.container(key="cardmenu"):
        ui.heading("Saved menu")
        ui.pair(s.item, f"₹{s.price:,} / box of {s.pack}")
        ui.pair("Pickup", s.pickup)
        ui.pair("Order cutoff", s.cutoff.strftime("%d %b, %I:%M %p IST"))
        with st.expander("Edit menu or read a photo"):
            ui.note(
                "One product per batch. Upload a printed sample menu, such as “Box of 6, INR 450”."
            )
            image = st.file_uploader(
                "Menu photo",
                type=["jpg", "jpeg", "png"],
                help="Printed English. Up to 5 MB. Processed on this server in memory.",
            )
            if image is not None and st.button("Read menu photo", width="stretch"):
                try:
                    text, size, price = read_menu(image.getvalue())
                    if not 0 < size <= 1000 or not 0 < price <= 100000:
                        raise ValueError("Confirm pack size and price manually.")
                    s.menu_size = size
                    s.menu_price = price
                    s.ocr = text
                except (ValueError, OSError, SubprocessError, DecompressionBombError):
                    s.pop("ocr", None)
                    st.warning(
                        "Could not read one pack size and price. Please enter them here."
                    )
            if s.get("ocr"):
                st.text(s.ocr)
                st.caption("Check the reading against your photo, then save the menu.")
            with st.form("menu"):
                item = st.text_input("Product", s.item, max_chars=55)
                pack = st.number_input(
                    "Pieces per box", 1, 1000, s.pack, key="menu_size"
                )
                price = st.number_input(
                    "Price per box (₹)", 1, 100000, s.price, key="menu_price"
                )
                if st.form_submit_button("Save menu", width="stretch"):
                    if not item.strip():
                        st.error("Please enter a product name.")
                    else:
                        s.item, s.pack, s.price = item.strip(), pack, price
                        s.pop("ocr", None)
                        st.rerun()
        with st.expander("How Smart Batch works"):
            ui.note(
                "It reads short clauses, finds reservations and corrections, then counts complete boxes. Use separate stock for online sales. Offer either boxes or singles from one tray, never both."
            )
            st.caption(
                "The photo supplies size and price only. Confirm the product name. No chat or contacts access."
            )


def proof():
    if s.evidence:
        ui.html('<div class="sb-proof">' + escape(s.draft) + "</div>")
        with st.expander("How the note was read"):
            names = {
                "hold": "Reserved",
                "loss": "Damaged",
                "total": "Total count",
                "remaining": "Already net",
                "revision": "Updated count",
            }
            for words, kind in s.evidence:
                ui.pair(words, names[kind])
            st.caption(
                "Number words are normalised. The latest explicit count replaces an earlier one."
            )


def clarify():
    ui.progress(1)
    with st.container(key="cardquestion"):
        ui.heading(s.question)
        proof()
        q = s.stock.held
        ui.note("Publishing is paused until you confirm the unit.")
        for unit in ("pieces", "boxes"):
            option = replace(s.stock, held_unit=unit)
            try:
                label = quantity(option.calculate()[0]) + " to sell"
            except ValueError:
                label = "check count"
            if st.button(f"{q} {unit}  →  {label}", width="stretch"):
                s.stock = option
                event("unit_confirmed")
                new_draft()
                go("review")
        if st.button("Edit note", width="stretch"):
            go("start")


def edit_counts(manual=False):
    a = s.stock
    with st.form("counts"):
        count = st.number_input("Count", 0, 100000, a.count)
        units = ["pieces", "boxes"]
        unit = st.radio("Counted in", units, index=units.index(a.unit), horizontal=True)
        basis = st.radio(
            "What does this count include?",
            ["total", "remaining"],
            format_func=lambda k: (
                "Total before reservations"
                if k == "total"
                else "Remaining after reservations"
            ),
            index=int(a.basis == "remaining"),
        )
        held = st.number_input("Already reserved", 0, 100000, a.held)
        hu = st.radio(
            "Reservation unit", units, index=units.index(a.held_unit), horizontal=True
        )
        loss = st.number_input(
            "Damaged pieces still in this count", 0, 100000, a.damage
        )
        pack = st.number_input("Pieces per box", 1, 1000, a.pack)
        price = st.number_input("Price per box (₹)", 1, 100000, a.price)
        reason = (
            "Manual entry"
            if manual
            else st.radio(
                "Reason for change",
                ["Note misread", "Stock changed", "Menu changed"],
                horizontal=True,
            )
        )
        if st.form_submit_button("Recalculate", type="primary", width="stretch"):
            updated = Stock(count, unit, basis, held, hu, loss, pack, price)
            try:
                updated.calculate()
            except ValueError as err:
                st.error(str(err))
                return
            s.changes.append(reason)
            s.stock = updated
            s.pack, s.price = pack, price
            s.adjusted = True
            new_draft()
            event("field_corrected")
            go("review")


def review():
    ui.progress(1)
    if s.screen == "manual":
        with st.container(key="cardmanual"):
            ui.heading("Enter the stock count")
            edit_counts(True)
            if st.button("Back to note"):
                go("start")
        return
    a = s.stock
    left, right = st.columns([1.15, 1], gap="medium")
    with left, st.container(key="cardstock"):
        ui.heading("Check the stock")
        proof()
        if s.get("adjusted"):
            st.caption("Using your updated values below.")
        if st.button("Edit note", type="tertiary", icon=":material/edit:"):
            s.adjusted = False
            go("start")
        total = a.count * (a.pack if a.unit == "boxes" else 1)
        held = a.held * (a.pack if a.held_unit == "boxes" else 1)
        ui.pair("Starting count", f"{total} pieces")
        ui.pair(
            f"Reserved · {a.held} {a.held_unit}",
            f"−{held} pieces" if a.basis == "total" else "Already excluded",
        )
        ui.pair("Damage still included", f"−{a.damage} pieces")
        try:
            qty, loose, value = a.calculate()
        except ValueError as err:
            st.error(str(err))
            qty = loose = value = 0
        ui.result(
            quantity(qty) + " to sell",
            f"{qty * a.pack + loose} usable pieces · {a.pack} per box · {loose} left over",
        )
        if qty:
            ui.pair("If all boxes sell", f"₹{value:,}")
        else:
            st.warning("No complete boxes available. This batch cannot be published.")
        if st.button("Change counts or price", width="stretch"):
            go("change")
    with right, st.container(key="cardterms"):
        ui.heading("Pickup and closing time")
        ui.pair(s.item, f"₹{a.price:,} / box")
        with st.form("terms"):
            pickup = st.text_input(
                "Public pickup area",
                s.pickup,
                max_chars=65,
                help="Use a fictional area. No personal addresses.",
            )
            date = st.date_input(
                "Order date", value=s.cutoff.date(), format="DD/MM/YYYY"
            )
            hour = st.time_input(
                "Close orders at (IST)", value=s.cutoff.time(), step=300
            )
            checked = st.checkbox(
                "I checked the count and set these boxes aside for online orders."
            )
            if st.form_submit_button(
                "Preview listing", type="primary", width="stretch", disabled=not qty
            ):
                end = datetime.combine(date, hour, tzinfo=ui.IST)
                if not pickup.strip() or end <= now() or not checked:
                    st.error("Confirm your stock, pickup area and a future cutoff.")
                else:
                    s.pickup = pickup.strip()
                    s.cutoff = end
                    new_draft()
                    go("preview")
        st.caption(
            "Reservations from other channels are not synced. Stop sales before reallocating this stock."
        )
        if st.button("Discard draft", width="stretch"):
            reset()


def preview():
    ui.progress(2)
    a = s.stock
    qty, _, value = a.calculate()
    left, right = st.columns([1, 1], gap="medium")
    with left, st.container(key="cardpreview"):
        ui.heading("Buyer preview")
        ui.listing(
            {
                "item": s.item,
                "price": a.price,
                "pack": a.pack,
                "pickup": s.pickup,
                "available": qty,
                "cutoff": s.cutoff.timestamp(),
            }
        )
    with right, st.container(key="cardapprove"):
        ui.heading("Ready to share?")
        ui.result(
            f"₹{value:,} potential", f"{quantity(qty)} at ₹{a.price:,} each if all sell"
        )
        ui.note(
            "Only the buyer preview will be public. Your note and reservations stay private. This demo cannot take payments."
        )
        if st.button("Publish demo listing", type="primary", width="stretch"):
            try:
                s.oid = store.publish(
                    s.owner,
                    s.revision,
                    s.item,
                    a.pack,
                    a.price,
                    qty,
                    s.pickup,
                    int(s.cutoff.timestamp()),
                )
            except ValueError as err:
                st.error(str(err))
            else:
                event("sale_published")
                go("share")
        if st.button("Back to review", width="stretch"):
            go("review")


def live():
    ui.progress(3)
    row = store.read(s.oid)
    if not row:
        st.error("This temporary demo has reset.")
        if st.button("Start over"):
            reset()
        return
    active = store.state(row) == "Available"
    left, right = st.columns([1.25, 1], gap="medium")
    with left, st.container(key="cardlink"):
        ui.heading("Your listing is ready" if active else store.state(row))
        url = (
            st.context.url.split("?")[0].split("#")[0].rstrip("/") + "/?offer=" + s.oid
        )
        if urlsplit(url).hostname in (
            "share.streamlit.io",
            "localhost",
        ) and "streamlit.app" in st.context.headers.get("Host", ""):
            url = "https://smartbatch-bakes.streamlit.app/?offer=" + s.oid
        if active:
            ui.note(
                "Use the copy icon on the right to share this demo link. Open it in another browser to try a test order."
            )
            st.code(url, language=None, wrap_lines=True)
            st.link_button(
                "Open buyer page",
                url,
                icon=":material/open_in_new:",
                type="primary",
                width="stretch",
            )
            if st.button("Refresh stock", width="stretch"):
                st.rerun()
            if st.button("Stop sales", width="stretch", icon=":material/pause_circle:"):
                store.stop(s.owner, s.oid)
                event("sale_stopped")
                st.rerun()
            st.caption(
                "Keep this tab open to stop sales. Seller controls are tied to this session. Demo links expire at cutoff or on a server reset."
            )
        else:
            ui.note("The buyer link is closed to new orders.")
            if st.button("Start another batch", type="primary", width="stretch"):
                reset()
        with st.expander("Review this demo run"):
            for label, elapsed in s.events:
                ui.pair(label.replace("_", " ").capitalize(), f"{elapsed:.1f} s")
            st.caption(
                "Times include pauses. Link delivery and real payment are not measured."
            )
            if s.changes:
                st.text("Edits in this session: " + ", ".join(s.changes))
    with right, st.container(key="carddetails"):
        ui.listing(row)


def buyer(oid):
    row = store.read(oid)
    if not row:
        st.warning("This demo listing is unavailable. Ask the baker for a fresh link.")
        return
    if s.get("buying") != oid:
        s.buying = oid
        s.buytoken = secrets.token_urlsafe(18)
        s.pop("receipt", None)
    left, right = st.columns([1.1, 1], gap="medium")
    with left, st.container(key="cardbuyer"):
        ui.heading("The Oven Club")
        ui.listing(row)
    with right, st.container(key="cardorder"):
        if s.get("receipt"):
            st.success("Test order confirmed. No payment was taken.")
            ui.result(f"₹{s.receipt:,}", "Simulated order total")
            st.caption("No products will be delivered. This is a demonstration.")
            if st.button("Return to listing"):
                s.pop("receipt")
                s.buytoken = secrets.token_urlsafe(18)
                st.rerun()
        elif store.state(row) != "Available":
            ui.heading(store.state(row))
            ui.note("This batch is closed to new orders.")
        else:
            ui.heading("Try a test order")
            qty = st.number_input("Boxes", 1, row["available"], 1)
            ui.pair("Total", f"₹{qty * row['price']:,}")
            ui.note("This uses demo stock only. You won’t be charged.")
            if st.button("Place test order", type="primary", width="stretch"):
                try:
                    s.receipt = store.order(oid, qty, s.buytoken)
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))
            if st.button("Refresh availability", width="stretch"):
                st.rerun()


def main():
    oid = st.query_params.get("offer")
    ui.banner(bool(oid))
    if oid:
        buyer(oid)
    else:
        init()
        if s.screen == "change":
            ui.progress(1)
            with st.container(key="cardedits"):
                ui.heading("Update your counts")
                edit_counts()
                if st.button("Cancel"):
                    go("review")
        else:
            {
                "start": start,
                "clarify": clarify,
                "manual": review,
                "review": review,
                "preview": preview,
                "share": live,
            }[s.screen]()
    ui.footer()


if __name__ == "__main__":
    main()
