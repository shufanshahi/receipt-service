"""Optional PDF copy of a receipt, made with LibreOffice."""

import logging
import shutil
import subprocess
import threading

_ONE_AT_A_TIME = threading.Lock()  # parallel LibreOffice runs share a profile and fail


def convert_to_pdf(docx_path):
    """Return the PDF path, or None if it could not be made. Never raises."""
    program = shutil.which("soffice") or shutil.which("libreoffice")
    pdf_path = docx_path.with_suffix(".pdf")
    try:
        if program:
            with _ONE_AT_A_TIME:
                pdf_path.unlink(missing_ok=True)  # never report an old file as the new one
                subprocess.run(
                    [program, "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
                    check=True, capture_output=True, timeout=120,
                )
            if pdf_path.is_file():
                return pdf_path
    except (OSError, subprocess.SubprocessError):
        pass
    logging.getLogger(__name__).warning("Could not create a PDF for %s", docx_path.name)
    return None
