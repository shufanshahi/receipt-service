# Notes

## How `POST /receipts` works (as inherited)

1. FastAPI (`app/main.py: create_receipt`) parses the JSON into `ReceiptRequest` (`app/models.py`); only types are checked.
2. `db.next_receipt_number()` reads the highest existing `receipt_no` and adds one.
3. `services.build_context()` returns a cached context if the donor name was seen before; otherwise it builds one.
4. Building it uses `app/utils.py` for line totals, subtotal, discount, date and amount in words.
5. `services.render_receipt()` fills `templates/receipt_template.docx` with `docxtpl` and saves `output/<receipt_no>.docx`.
6. `db.save_receipt()` inserts number, donor, method, total, file path and time into `receipts.db`.
7. The response returns the number, the formatted payable amount and the file path; `GET /files?name=` downloads it.

## What looked risky

- Number is read first and saved last, with no transaction or unique constraint: two requests can share a number and overwrite each other's file.
- The cache is keyed only on donor name, so a later donation can print an earlier one's figures.
- `/files` joins caller input to a path: any file on the server can be read.
- Template values are not escaped, so `&` or `<` in a name damages the document.
- Money is handled as binary floats; there is no input validation; line items are never stored, so receipts cannot be rebuilt.
- No authentication on any endpoint, and `GET /receipts` exposes every donor and server file paths.
- No schema versioning or backup for a production database.
