#!/bin/sh
# DOCX -> PDF with lossless images (equations stay crisp; JPEG photos pass through).
# Set SOFFICE to the LibreOffice binary if it is not on PATH.
cd "$(dirname "$0")/out" && rm -f Rakshak_EL_Report.pdf && ${SOFFICE:-soffice} --headless --convert-to 'pdf:writer_pdf_Export:{"UseLosslessCompression":{"type":"boolean","value":"true"},"ReduceImageResolution":{"type":"boolean","value":"false"}}' Rakshak_EL_Report.docx >/dev/null 2>&1; pdfinfo Rakshak_EL_Report.pdf | grep Pages
