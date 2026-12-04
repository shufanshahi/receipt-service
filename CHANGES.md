# Changes

## Bugs fixed

### 1. Server did not start
- **Where:** `app/services.py`, imports and `build_context`
- **Why:** It imported `format_bdt`, which does not exist in `utils.py` (the helper is called `format_money`), so importing the app raised `ImportError`.
- **How:** Import and call `format_money`.

### 2. Quantity ignored (2 x 1,500 showed 1,500)
- **Where:** `app/utils.py`, `line_total`
- **Why:** It returned the unit amount and never used `quantity`; the subtotal is built on it, so the totals were wrong too.
- **How:** Return `amount * quantity`.

### 3. 10% discount showed only 10% of the amount
- **Where:** `app/utils.py`, `apply_discount`
- **Why:** It returned the discount itself (`subtotal * percent / 100`) instead of the amount left to pay.
- **How:** Multiply by `(100 - percent) / 100`.

### 4. Dates crashed or were wrong
- **Where:** `app/utils.py`, `parse_date`
- **Why:** The format was `%Y-%d-%m`, so day and month were swapped: days above 12 raised an error and the others printed a different date.
- **How:** Parse with `%Y-%m-%d`.

### 5. Amount in words crashed for 12, 1,015 and similar
- **Where:** `app/utils.py`, `_below_thousand`
- **Why:** `TEENS` was defined but never used, so 10-19 fell through to `ONES[n]`, which only has indexes 0-9 (`IndexError`).
- **How:** Added a branch that takes the word from `TEENS`.

### 6. Receipt without notes crashed
- **Where:** `app/services.py`, `build_context`
- **Why:** `notes` is optional and arrives as `None`, but `.strip()` was called on it directly.
- **How:** Fall back to an empty string; the template then omits the Notes line.

### 7. Same receipt number repeated after YASS-R-999
- **Where:** `app/db.py`, `next_receipt_number`
- **Why:** `MAX(receipt_no)` compared text, where `YASS-R-999` is greater than `YASS-R-1000`, so the answer was always 999 + 1.
- **How:** Take the maximum of the numeric part, cast to integer.

### 8. Line Total column was empty
- **Where:** `templates/receipt_template.docx`, line table
- **Why:** The template used `{{ line.total }}` but the code provides `line_total`; Jinja renders an unknown name as empty text.
- **How:** Renamed the tag to `{{ line.line_total }}`.

### 9. A donor's later receipt showed their first donation (unreported)
- **Where:** `app/services.py`, `build_context`
- **Why:** Results were cached by donor name alone, so a second donation (or another donor with the same name) got the cached amounts, date and lines.
- **How:** Removed the cache; building the context is cheap.

### 10. SECURITY: `/files` could read any file on the server (unreported)
- **Where:** `app/main.py`, `get_file`
- **Why:** The caller's `name` was joined to the output folder unchecked, so `../receipts.db` (all donor data) or an absolute path such as `/etc/passwd` was returned.
- **How:** Resolve the path and serve it only if it is an existing `.docx` directly inside `output/`; otherwise 404. The URL format used by the website is unchanged.

### 11. SECURITY/INTEGRITY: `&`, `<`, `>` in input damaged the document (unreported)
- **Where:** `app/services.py`, `render_receipt`
- **Why:** `docxtpl` does not escape values by default, so user text was inserted as raw Word XML: text was silently lost, the file could be corrupted, and a caller could inject their own content into a financial document.
- **How:** Render with `autoescape=True`.

### 12. Money rounded wrongly (2.675 became 2.67) (unreported)
- **Where:** `app/utils.py`, money helpers
- **Why:** Binary floats cannot hold 2.675 exactly (it is 2.67499999...), and `round()`/f-strings round that stored value.
- **How:** Calculate with `Decimal(str(value))` and `ROUND_HALF_UP`. The unit amount is rounded before multiplying, so the printed figures always add up.

### 13. Simultaneous requests could get the same receipt number (unreported)
- **Where:** `app/main.py`, `create_receipt`; `app/db.py`
- **Why:** The number was read, then the file rendered, then the row inserted, with no lock. Two requests could read the same maximum, and the second file overwrote the first. A failed save also left an orphan file.
- **How:** Read the number, render and insert inside one `BEGIN IMMEDIATE` transaction; on failure roll back and delete the file. Creation is therefore serialised, which is acceptable at this volume.

### 14. Amount in words crashed from 1,000,000 (unreported)
- **Where:** `app/utils.py`, `amount_in_words`
- **Why:** Only thousands were handled, so `n // 1000` could reach 1000 or more and index past the end of `ONES`.
- **How:** Handle Billion, Million and Thousand groups recursively (the same grouping as the printed figures).

### 15. Amount in words disagreed with the figure when there were paisa (unreported)
- **Where:** `app/utils.py`, `amount_in_words`
- **Why:** `int(amount)` dropped the fraction, so a receipt for 12.50 said only "Twelve". The old docstring shows this was intended, but a financial document should not state two different amounts.
- **How:** Add `and ... Paisa` when the fraction is not zero. Whole amounts read as before.

### 16. Receipt printed `Discount: 10.0%` (unreported)
- **Where:** `app/services.py`, `build_context`
- **Why:** The request model stores the percentage as a float and it was printed unformatted.
- **How:** Format it with `:g`.

## Extensions

### Input validation (done)
Invalid requests return 422 naming the field; nothing is stored and no number is used (`app/models.py`).
- Besides the required rules: blank line purposes and unprintable control characters are rejected; amount is limited to 0.01 - 1,000,000,000 and quantity to 10,000.
- Compatibility: `payment_method` is case-insensitive; a blank `email` or `notes` counts as not given.
- A custom 422 handler was needed because FastAPI's default one returns 500 when the input contains `NaN`/`Infinity`.
- "Not in the future" uses the server's local date.

### Tax exemption line (done)
Optional `tax_certificate_no`. The template has a `{%p if %}` block directly under the donor line, so without a value no paragraph is produced.

### Database migration (done)
On startup `db.migrate` adds `status`, `void_reason`, `voided_at` and `donation_date` with `ALTER TABLE`, in one transaction. Existing values are not touched and old rows become `active`. A database that has rows is first copied to `receipts.db.bak-<timestamp>`. Running it again does nothing.
- A unique index on `receipt_no` is created only when there are no duplicates (the production copy has some).
- Old rows keep `donation_date` empty; it is not guessed.

### Voiding (done)
`POST /receipts/{receipt_no}/void` with `{"reason": "..."}`: 200 with the updated record, 404 unknown, 409 already void, 422 missing reason. The row is kept, so its number can never be issued again. A number shared by several legacy records also returns 409, because it is unclear which donor is meant.

### Finance report (done)
`GET /reports/donations?from=&to=` groups and sums in SQL over `active` receipts, both dates included. It filters on the donation date; records from before the migration only have `created_at`, so that date is used for them. Payment methods with no receipts are not listed.

### Download (done)
`GET /receipts/{receipt_no}/download` looks the number up in the database, then serves `output/<number>.docx` through the same safety check as `/files`: 404 if the record or file is missing, 409 if several records share the number (the single file cannot be attributed to one donor). Voided receipts can still be downloaded and are not marked as void in the document.

## Data quality in `legacy_receipts.db` (repair script done)
**Problem:** four records (ids 4-7: Nusrat Jahan, Kamal Uddin, Farzana Akter, Rahim Uddin) all have `YASS-R-1000` and the same file path (caused by bug 7).
**Impact:** the number does not identify a donation, so finance and audit cannot reconcile it. Each new document overwrote the previous one, so at most the last donor's file survives: three donors' documents are lost. Line items are not stored, so they cannot be regenerated.
**Repair:** `python -m scripts.repair_duplicates receipts.db` reports only; add `--apply` (service stopped) to back up and repair. The earliest record keeps 1000, the others get new numbers and keep the old one in `original_receipt_no`. No row is deleted and totals are unchanged. The shared file is renamed so it is no longer served. Finance should re-issue those four receipts.
It is not run automatically, because renumbering issued financial documents needs a human decision. Totals created before these fixes could also be wrong (bugs 2, 3 and 12), but cannot be checked without line items, so they were not altered.

## Bonus

### AI thank-you note (done; not tried against the real API)
`app/thanks.py` asks Claude (`claude-opus-5-5`, official `anthropic` SDK) for one sentence when `ANTHROPIC_API_KEY` is set. With no key, an error, a timeout (10 s), a refusal or an unsuitable reply (empty, too long, contains digits) the fixed sentence is used. Only the first name and purposes are sent. The call is made before the database transaction so it cannot block other requests. Tested with a fake client.

### Optional PDF (done)
Send `"include_pdf": true` to `POST /receipts`; the response then has `pdf`, downloadable with `/files?name=<number>.pdf`. Requires LibreOffice on the server. The receipt is committed first, so a failed conversion returns `"pdf": null` and the receipt still exists. Conversions run one at a time (within one server process).

## Scope, assumptions and limits
**Done:** all 8 reported bugs, further unreported bugs, the five extensions and the three bonus items.

**Not done / known limits**
- No authentication on any endpoint; `GET /receipts` shows every donor and server file paths.
- Line items are still not stored, so a lost document cannot be rebuilt.
- Voided receipts remain downloadable and the document is not marked void.
- Legacy documents are not in this repository, so downloading old receipts returns 404.
- The thank-you note was not tried against the real API (no key was used).

**Running it**
- Tests: `pytest`. New optional dependency use: `ANTHROPIC_API_KEY` (thank-you note), LibreOffice (PDF).
- The first start on an old database upgrades it and leaves `receipts.db.bak-<timestamp>` next to it. Roll back by restoring that file.
