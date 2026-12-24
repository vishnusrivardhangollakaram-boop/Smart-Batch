# Smart Batch

[Open the hosted prototype](https://smartbatch-bakes.streamlit.app/) · [Razorpay mobile Webstore reference](https://razorpay.com/docs/payments/mobile-app/accept-payments/webstore/)

A home baker writes “30 brownies” with two boxes already reserved. Does the count include the reserved boxes? Should the listing show three boxes or five? Smart Batch reads one short packing note, shows its interpretation and creates a temporary buyer link only after seller approval.

This is an independent prototype. All examples are synthetic. Use fictional inputs only. The demo has no Razorpay connection, buyer identity or payment step.

[Try the demo](#try-the-decision) · [Install](#run-locally) · [Run the tests](#automated-tests) · [Read the code](#how-it-works) · [Deploy](#deployment) · [Troubleshoot](#troubleshooting)

## Try the decision

Keep the default six brownies per box at ₹450. Select a sample and press **Prepare draft**. Use **Edit note** to compare examples.

| Sample | What changes | Expected result |
| --- | --- | --- |
| Fresh batch | 30 baked, two boxes promised | 18 pieces → 3 boxes |
| After holds | 30 remain after the two holds | 30 pieces → 5 boxes |
| Correction | Recount from 30 to 24, two boxes booked | 12 pieces → 2 boxes |
| Unclear | “2 already reserved” | Choose pieces for 4 boxes and 4 loose, or boxes for 3 boxes |
| Damage | 32 baked, one box held, two damaged | 24 pieces → 4 boxes |
| Sold out | All five boxes are booked | Publishing blocked |

Try a fresh note such as “42 brownies baked. 3 boxes reserved.” Use one count per clause and put the price and deadline in their own fields. Manual entry is available throughout the flow.

1. Check quantity, pickup area and a future cutoff in India time. Confirm that stock is set aside.
2. Preview the buyer page and publish the demo. Keep this seller tab open.
3. Copy the link to a different browser or select **Open buyer page**. Place a test order for one box.
4. Return to the seller, refresh stock and stop sales. Refresh the buyer page to see it close.

## Run locally

Use Python 3.12 and optionally install the Tesseract executable with English language data for menu photos. Streamlit Community Cloud reads packages.txt for this system dependency. No API key is needed.

```bash
git clone https://github.com/vishnusrivardhangollakaram-boop/Smart-Batch.git
cd Smart-Batch
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m streamlit run app.py
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1`. On a local server the copied link is local too. Use the hosted app when sharing between devices.

Open the local URL printed by Streamlit, usually `http://localhost:8501`. For optional photo support, install `tesseract-ocr` and `tesseract-ocr-eng` on Debian/Ubuntu or `brew install tesseract` on macOS. Verify that `tesseract --list-langs` includes `eng`. Text and manual entry work without the executable.

## Automated tests

From the repository root, with the virtual environment active, run:

```bash
python -m unittest discover -v
```

**Expected result: 25 tests, OK.** The suite passed locally with Python 3.12.16, Streamlit 1.69.0, Pillow 13.0.0 and scikit-learn 1.8.0. Version ranges for installation are in [requirements.txt](requirements.txt).

[**test_smart_batch.py**](test_smart_batch.py) is the discovery entry point. It loads the eight original regression tests from [checks.py](checks.py) and defines 17 additional tests. Each database test uses a temporary SQLite database. The tests require no network, API credentials, running Streamlit server or installed OCR executable once dependencies are installed.

| Test class | Tests | What it checks |
| --- | ---: | --- |
| `WorkflowTest` | 4 | Twelve example notes, incomplete packs, remaining stock, invalid quantities and uncertain wording |
| `OfferTest` | 4 | Publishing twice, seller ownership, simultaneous orders for the last box, stopping and expiry |
| `PackingNoteTests` | 6 | Missing units, recounts, menu changes, net quantities, unsupported notes and 324 combinations of counts and pack sizes |
| `MenuReaderTests` | 3 | Parsing simulated OCR output, rejecting conflicting prices and blocking oversized images before OCR |
| `ListingTests` | 8 | Public fields, duplicate listings, repeated orders, invalid or stale carts, stopped offers, exact cutoff and invalid publication |

The twelve notes and 324 arithmetic combinations run as subtests. They are included in the 25 tests. The OCR tests mock the Tesseract process, so use a real image for the separate end-to-end check below.

### Run a smaller group

```bash
python -m unittest -v checks
python -m unittest -v test_smart_batch.PackingNoteTests
python -m unittest -v test_smart_batch.MenuReaderTests
python -m unittest -v test_smart_batch.ListingTests
python -m unittest -v checks.OfferTest.test_last_box
```

When adding a new note, include its expected number of complete boxes or `"check"` in `checks.CASES`. For a new behaviour, add a `test_*` method with assertions for both the result and any stock change. Run discovery again before committing.

### Browser checks

Run the seller and buyer in separate tabs. Check a narrow phone viewport (360 × 800 or 390 × 844) and a desktop viewport (1366 × 900).

1. **Fresh batch.** Verify three boxes and ₹1,350 in potential sales. Leave the stock confirmation unchecked and verify that preview is blocked.
2. **Clarification.** Load **Unclear**. Choose pieces, then repeat with boxes. Confirm that the two interpretations produce different stock.
3. **Menu photo.** With Tesseract installed, upload a clear printed JPEG or PNG reading “Box of 6 INR 450”. Verify the values before saving. If the reading fails, enter them manually.
4. **Approval.** Preview, return to review and edit the quantity. Confirm that only the final approved details appear on the buyer page.
5. **Order and close.** Publish three boxes and order one. The seller should see two after refreshing. Stop sales and refresh the buyer page. Verify that it accepts no further orders.

## How it works

| File | Responsibility |
| --- | --- |
| app.py | Merchant session, clarification, manual overrides, approval and buyer views |
| workflow.py | Printed menu OCR, learned clause labels, guardrails and whole-pack arithmetic |
| store.py | SQLite transactions, idempotent approvals and orders, expiry and stop |
| ui.py and photo.py | Responsive UI components and an original AI-generated sample photograph |
| [checks.py](checks.py) | Development examples, retry, competing orders, cutoff and ownership checks |
| [test_smart_batch.py](test_smart_batch.py) | Test discovery, packing calculations, menu validation and listing integrity |
| [requirements.txt](requirements.txt) and [packages.txt](packages.txt) | Python libraries and the cloud OCR dependency |

A character TF-IDF and linear SVM pipeline learns five clause roles from 66 synthetic phrases. Pattern checks reject common unsupported inputs and ask about unresolved reservation units. Arithmetic stays in Python. The model is small, can misread unfamiliar wording and needs human review. The twelve test notes are development examples, with no claim of real-world accuracy. A clean printed menu such as “Box of 6 INR 450” can supply pack size and price. Check the reading and save explicitly.

### From a note to a listing

1. **Read.** `interpret()` accepts one product and a short note of up to 350 characters. It separates counts and normalises terms before classifying each clause as total, remaining, revision, hold or loss (damaged pieces).
2. **Resolve.** The classifier uses character sequences of length 2–5. If the top two decision scores differ by less than 0.12, the app asks for direct entry. The margin is a heuristic for ambiguity. A missing reservation unit can trigger a choice between boxes and pieces.
3. **Calculate.** `Stock.calculate()` converts boxes to pieces. A total includes reservations, while a remaining count already excludes them. Only damage still included in the count should be deducted. The seller can edit the inputs before approval.
4. **Approve.** Preview requires a pickup area, a future cutoff in IST and explicit confirmation of stock. Only **Publish demo listing** creates a buyer URL of the form `/?offer=<id>`.
5. **Reserve.** The order handler checks the current quantity, stopped flag and deadline inside a database transaction. The seller can refresh the count or close the listing.

### Worked example

For a six-piece pack priced at ₹450, a total of 30 pieces with two boxes reserved gives:

```text
reserved pieces  = 2 × 6 = 12
available pieces = 30 − 12 = 18
boxes, loose     = divmod(18, 6) = 3, 0
listed value     = 3 × ₹450 = ₹1,350
```

If 30 is already the remaining count, the same calculation starts with 30 available pieces and produces five boxes. Negative availability raises an error. Loose pieces stay off the listing. Listed value assumes every box sells. A test order moves no money.

### Images, data and retries

- **Menu input.** The server accepts JPEG and PNG files up to 5,000,000 bytes and 12 megapixels. Pillow corrects orientation and scales the image. Tesseract has a seven-second timeout. The parser expects a single pack size and whole-rupee price. Multiple prices or discount language require manual entry.
- **Database.** The default file is `smart-batch-v1.sqlite` in the operating system's temporary directory. To choose another location, set `SMART_BATCH_DB` to a writable file path before starting Streamlit. The parent directory must already exist. Keep runtime data out of Git.
- **Publishing.** Retrying an approved revision returns its existing link. The seller must stop an active offer before publishing a different one in that session.
- **Ordering.** SQLite's `BEGIN IMMEDIATE` serialises writers. A conditional update reduces stock only when enough boxes remain, the sale is open and the current time is strictly earlier than the cutoff. A repeat request with the same token, listing and quantity returns the original result. Reusing the token with a different order raises an error.
- **Visibility.** The buyer reads public listing fields only. Seller notes, menu images and the session owner identifier are excluded. Anyone with the URL can place a test order.

## Deployment

For Streamlit Community Cloud, connect the repository, select the `main` branch, choose `app.py` as the entry point and select Python 3.12. Keep both dependency files in the repository root. No secrets are required. After deployment, open the public URL in a separate browser and run the order-and-close check above.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Discovery runs zero tests | Run from the folder containing `test_smart_batch.py`. Confirm the latest files are present. |
| Python cannot import a package | Activate the same environment used for installation and rerun `python -m pip install -r requirements.txt`. |
| A note needs clarification | Give each count a unit, keep prices and dates in their own fields, or choose manual entry. |
| A photo fails | Check the Tesseract executable, image size, legibility and single price. Enter the menu manually if needed. |
| A link fails on another phone | A localhost link points at that device. Publish a fresh demo using the hosted app. |
| An offer is unavailable | Refresh the buyer page. Check for a stop, sell-out, expiry or host reset. |

## Demo boundaries

The offer contains the public item, pack, price, quantity, pickup area and cutoff. Notes and menu images are processed on the server and are excluded from the buyer page. Do not upload personal data. Only a short-lived seller session can stop its sale. Resetting or reloading that session may lose the controls. Orders and listings use a temporary SQLite file on one host. A host reset can erase them. Expiry closes sales and does not guarantee deletion.

The demo has no durable accounts, cross-channel stock sync, shared trays, forecasting or automatic publishing. A production pilot would require authenticated merchant access, persistent transactional storage, consent and independent validation against a saved calculator and manual entry.
