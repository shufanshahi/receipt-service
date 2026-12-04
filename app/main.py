from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from app import db
from app.models import ReceiptRequest, VoidRequest, parse_iso_date
from app.pdf import convert_to_pdf
from app.services import OUTPUT_DIR, build_context, render_receipt
from app.thanks import thank_you_note


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield


app = FastAPI(title="Donation Receipt Service", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # The default handler echoes the input back and crashes (500) on NaN or Infinity.
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/receipts")
def create_receipt(request: ReceiptRequest):
    data = request.model_dump()
    # Written before the transaction: a slow API call must not hold the database lock.
    data["thank_you_note"] = thank_you_note(data["donor_name"], [line["purpose"] for line in data["lines"]])
    path = None
    try:
        # One transaction: the number cannot be taken twice, and nothing is kept if a step fails.
        with db.transaction() as conn:
            receipt_no = db.next_receipt_number(conn=conn)
            ctx = build_context(data, receipt_no)
            path = render_receipt(ctx)
            db.save_receipt(receipt_no, ctx["donor_name"], ctx["payment_method"], ctx["payable"], str(path),
                            conn=conn, donation_date=data["donation_date"])
    except BaseException:
        if path:
            path.unlink(missing_ok=True)
        raise
    response = {"receipt_no": receipt_no, "payable": ctx["payable_display"], "file": str(path)}
    if request.include_pdf:
        # After the commit: a failed conversion must not lose the issued receipt.
        pdf_path = convert_to_pdf(path)
        response["pdf"] = str(pdf_path) if pdf_path else None
    return response


@app.get("/receipts")
def receipts():
    return db.list_receipts()


def _single_receipt(receipt_no, conn=None):
    """Return the one record with this number, or raise 404 / 409."""
    rows = db.find_receipts(receipt_no, conn=conn)
    if not rows:
        raise HTTPException(status_code=404, detail=f"Receipt {receipt_no} not found")
    if len(rows) > 1:
        raise HTTPException(status_code=409, detail=f"{len(rows)} records share {receipt_no}; repair the data first")
    return rows[0]


@app.post("/receipts/{receipt_no}/void")
def void_receipt(receipt_no: str, request: VoidRequest):
    with db.transaction() as conn:
        receipt = _single_receipt(receipt_no, conn)
        if not db.void_receipt(receipt["id"], request.reason, conn):
            raise HTTPException(status_code=409, detail=f"Receipt {receipt_no} is already void")
        return db.find_receipts(receipt_no, conn=conn)[0]


@app.get("/reports/donations")
def donations_report(date_from: Annotated[str, Query(alias="from")], date_to: Annotated[str, Query(alias="to")]):
    try:
        start, end = parse_iso_date(date_from), parse_iso_date(date_to)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=f"from/to: {error}")
    if start > end:
        raise HTTPException(status_code=422, detail="'from' must not be after 'to'")
    return {"from": date_from, "to": date_to, "payment_methods": db.donation_report(date_from, date_to)}


@app.get("/receipts/{receipt_no}/download")
def download_receipt(receipt_no: str):
    _single_receipt(receipt_no)  # must exist in the database
    path = _generated_file(f"{receipt_no}.docx")
    return FileResponse(path, filename=path.name)


def _generated_file(name: str):
    """Return the path of a receipt inside the output folder, or raise 404."""
    try:
        path = (OUTPUT_DIR / name).resolve()  # resolve() removes "..", follows links
        if path.parent == OUTPUT_DIR.resolve() and path.suffix in (".docx", ".pdf") and path.is_file():
            return path
    except (OSError, ValueError):  # over-long name or embedded null byte
        pass
    raise HTTPException(status_code=404, detail="File not found")


@app.get("/files")
def get_file(name: str):
    """Download a generated receipt by its file name, e.g. /files?name=YASS-R-12.docx"""
    path = _generated_file(name)
    return FileResponse(path, filename=path.name)
