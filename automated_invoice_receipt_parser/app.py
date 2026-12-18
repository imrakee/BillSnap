import os
import re
import sqlite3
import uuid
import csv
import io
from datetime import datetime
from pathlib import Path

import easyocr
import fitz
import numpy as np
from PIL import Image, ImageOps, ImageEnhance
from flask import Flask, render_template, request, redirect, url_for, flash, send_file, jsonify
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
DB_PATH = BASE_DIR / "invoices.db"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "bmp", "pdf"}
MAX_UPLOAD_MB = 12

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
UPLOAD_DIR.mkdir(exist_ok=True)

# EasyOCR uses pretrained deep-learning text detection/recognition models.
# Models are downloaded on first run, so the first OCR request can take longer.
_reader = None

def get_reader():
    global _reader
    if _reader is None:
        _reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _reader

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_filename TEXT NOT NULL,
                document_type TEXT,
                vendor_name TEXT,
                invoice_number TEXT,
                invoice_date TEXT,
                subtotal TEXT,
                tax_amount TEXT,
                total_amount TEXT,
                currency TEXT,
                items_json TEXT,
                extracted_text TEXT,
                created_at TEXT NOT NULL
            )
        """)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def prepare_image(pil_image):
    """Lightweight preprocessing: orientation, grayscale, contrast, resize."""
    image = ImageOps.exif_transpose(pil_image).convert("RGB")
    image = ImageOps.grayscale(image)
    image = ImageEnhance.Contrast(image).enhance(1.5)
    max_side = 2200
    if max(image.size) > max_side:
        scale = max_side / max(image.size)
        image = image.resize((int(image.width * scale), int(image.height * scale)))
    return image.convert("RGB")

def file_to_images(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        doc = fitz.open(path)
        pages = []
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            pages.append(prepare_image(img))
            if len(pages) >= 10:
                break
        doc.close()
        return pages
    return [prepare_image(Image.open(path))]

def perform_ocr(path):
    reader = get_reader()
    chunks = []
    for page_no, image in enumerate(file_to_images(path), start=1):
        results = reader.readtext(np.array(image), detail=0, paragraph=False)
        page_text = "\n".join(str(item).strip() for item in results if str(item).strip())
        chunks.append(f"[Page {page_no}]\n{page_text}")
    return "\n\n".join(chunks).strip()

def first_match(patterns, text, flags=re.IGNORECASE | re.MULTILINE):
    for pattern in patterns:
        match = re.search(pattern, text, flags)
        if match:
            return match.group(1).strip(" \t:#-") if match.lastindex else match.group(0).strip()
    return ""

def normalize_amount(raw):
    if raw is None:
        return ""
    raw = str(raw).strip()
    if not raw:
        return ""

    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative = True
        raw = raw[1:-1]

    raw = raw.replace(" ", "").replace("−", "-").replace("–", "-").replace("—", "-")
    raw = raw.replace("₹", "").replace("$", "").replace("€", "").replace("£", "")
    raw = raw.replace("Rs.", "").replace("INR", "").replace("USD", "").replace("EUR", "").replace("GBP", "")
    raw = raw.replace("( ", "").replace(" )", "")

    # Keep only plausible numeric punctuation while handling common currency styles.
    raw = re.sub(r"[^\d,.\-]", "", raw)
    if raw.count("-") > 1:
        raw = raw.replace("-", "")
    if raw.startswith("-") and raw.count("-") == 1:
        negative = True
        raw = raw[1:]
    if not raw or raw in {"-", ".", ","}:
        return ""

    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        if len(parts[-1]) == 2:
            raw = "".join(parts[:-1]) + "." + parts[-1]
        else:
            raw = "".join(parts)

    if raw.count(".") > 1 and "," not in raw:
        head, tail = raw.rsplit(".", 1)
        if len(tail) <= 2:
            raw = head.replace(".", "") + "." + tail

    if negative and not raw.startswith("-"):
        raw = "-" + raw
    return raw

def extract_amount(patterns, text):
    raw = first_match(patterns, text)
    return normalize_amount(raw)

def parse_document(text, filename=""):
    """Baseline field extraction from OCR text. Review fields before relying on them."""
    lines = [re.sub(r"\s+", " ", x).strip() for x in text.splitlines()]
    lines = [x for x in lines if x and not x.startswith("[Page ")]
    cleaned = "\n".join(lines)

    vendor = first_match([
        r"(?im)^\s*(?:vendor|supplier|merchant|seller)\s*[:\-]\s*(.+)$",
        r"(?im)^\s*(?:sold\s+by|billed\s+by)\s*[:\-]?\s*(.+)$",
    ], cleaned)
    if not vendor:
        # Heuristic: first short non-generic line is a possible vendor name.
        skip = ("invoice", "receipt", "tax invoice", "bill to", "ship to", "date", "phone", "email")
        for line in lines[:8]:
            if len(line) >= 3 and len(line) <= 70 and not any(k in line.lower() for k in skip):
                if not re.search(r"\b\d{2,}\b", line) or re.search(r"[A-Za-z]", line):
                    vendor = line
                    break

    invoice_number = first_match([
        r"\b(?:invoice\s*(?:no|number|#)|inv\s*(?:no|#)|receipt\s*(?:no|number|#)|bill\s*(?:no|#))\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\/\-]{1,})",
        r"\b(?:document\s*id|reference\s*no)\s*[:#\-]?\s*([A-Z0-9][A-Z0-9\/\-]{1,})",
    ], cleaned)
    date = first_match([
        r"\b(?:invoice\s*)?date\s*[:\-]?\s*(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})",
        r"\b(?:invoice\s*)?date\s*[:\-]?\s*(\d{4}[\/\-]\d{1,2}[\/\-]\d{1,2})",
        r"\bdate\s*[:\-]?\s*([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
    ], cleaned)

    total = extract_amount([
        r"\b(?:grand\s+total|total\s+amount|amount\s+due|balance\s+due|total)\s*[:\-]?\s*(?:INR|Rs\.?|₹|\$|USD|EUR)?\s*([\-]?\d[\d,]*(?:\.\d{1,2})?)",
    ], cleaned)
    tax = extract_amount([
        r"\b(?:total\s+tax|tax\s+amount|gst|vat|sales\s+tax|tax)\s*[:\-]?\s*(?:INR|Rs\.?|₹|\$|USD|EUR)?\s*([\-]?\d[\d,]*(?:\.\d{1,2})?)",
    ], cleaned)
    subtotal = extract_amount([
        r"\b(?:sub\s*total|subtotal|net\s+amount)\s*[:\-]?\s*(?:INR|Rs\.?|₹|\$|USD|EUR)?\s*([\-]?\d[\d,]*(?:\.\d{1,2})?)",
    ], cleaned)

    currency = ""
    for token, code in [("₹", "INR"), ("Rs.", "INR"), ("INR", "INR"), ("$", "USD"), ("USD", "USD"), ("€", "EUR"), ("EUR", "EUR"), ("£", "GBP")]:
        if token.lower() in cleaned.lower():
            currency = code
            break

    doc_type = "Receipt" if re.search(r"\breceipt\b|\bcash memo\b", cleaned, re.I) or Path(filename).stem.lower().startswith("receipt") else "Invoice"
    items = []
    # Conservative line-item heuristic: line has a description and a trailing price.
    for line in lines:
        if re.search(r"\b(sub\s*total|subtotal|grand total|amount due|tax|gst|vat|total)\b", line, re.I):
            continue
        m = re.match(r"^(.{2,}?)\s+(?:x\s*)?(\d+(?:\.\d+)?)?\s*(?:₹|Rs\.?|INR|\$)?\s*(\d[\d,]*(?:\.\d{2})?)$", line, re.I)
        if m:
            desc = m.group(1).strip(" :-")
            qty = m.group(2) or ""
            amount = normalize_amount(m.group(3))
            if desc and len(desc) < 100:
                items.append({"description": desc, "quantity": qty, "amount": amount})

    return {
        "document_type": doc_type,
        "vendor_name": vendor,
        "invoice_number": invoice_number,
        "invoice_date": date,
        "subtotal": subtotal,
        "tax_amount": tax,
        "total_amount": total,
        "currency": currency,
        "items": items,
        "extracted_text": text,
    }

def save_record(filename, fields):
    import json
    with get_db() as conn:
        cur = conn.execute("""
            INSERT INTO invoices
            (original_filename, document_type, vendor_name, invoice_number, invoice_date,
             subtotal, tax_amount, total_amount, currency, items_json, extracted_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            filename, fields["document_type"], fields["vendor_name"], fields["invoice_number"],
            fields["invoice_date"], fields["subtotal"], fields["tax_amount"], fields["total_amount"],
            fields["currency"], json.dumps(fields["items"]), fields["extracted_text"],
            datetime.now().isoformat(timespec="seconds")
        ))
        return cur.lastrowid

@app.route("/")
def index():
    with get_db() as conn:
        recent = conn.execute("SELECT * FROM invoices ORDER BY id DESC LIMIT 5").fetchall()
        count = conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    return render_template("index.html", recent=recent, count=count)

@app.route("/upload", methods=["POST"])
def upload():
    if "document" not in request.files:
        flash("Choose an invoice or receipt file first.", "error")
        return redirect(url_for("index"))
    file = request.files["document"]
    if not file.filename:
        flash("Choose a file first.", "error")
        return redirect(url_for("index"))
    if not allowed_file(file.filename):
        flash("Unsupported file type. Upload PNG, JPG, WEBP, BMP, or PDF.", "error")
        return redirect(url_for("index"))
    safe_name = secure_filename(file.filename)
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    path = UPLOAD_DIR / stored_name
    file.save(path)
    try:
        text = perform_ocr(path)
        if not text:
            flash("No text was detected. Try a clearer scan or image.", "error")
            return redirect(url_for("index"))
        fields = parse_document(text, safe_name)
        record_id = save_record(safe_name, fields)
        return redirect(url_for("detail", record_id=record_id))
    except Exception as exc:
        app.logger.exception("Document processing failed")
        flash("Processing failed. Check that the file is valid and try again. Details: " + str(exc)[:180], "error")
        return redirect(url_for("index"))
    finally:
        # Keep uploaded originals out of the public static directory. Remove after processing.
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

@app.route("/invoice/<int:record_id>")
def detail(record_id):
    import json
    with get_db() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE id=?", (record_id,)).fetchone()
    if row is None:
        flash("Invoice record not found.", "error")
        return redirect(url_for("index"))
    record = dict(row)
    record["items"] = json.loads(record.pop("items_json") or "[]")
    return render_template("detail.html", record=record)

@app.route("/invoice/<int:record_id>/update", methods=["POST"])
def update(record_id):
    keys = ["document_type", "vendor_name", "invoice_number", "invoice_date", "subtotal", "tax_amount", "total_amount", "currency"]
    values = [request.form.get(k, "").strip() for k in keys]
    with get_db() as conn:
        exists = conn.execute("SELECT id FROM invoices WHERE id=?", (record_id,)).fetchone()
        if not exists:
            flash("Invoice record not found.", "error")
            return redirect(url_for("index"))
        conn.execute("""UPDATE invoices SET document_type=?, vendor_name=?, invoice_number=?, invoice_date=?,
            subtotal=?, tax_amount=?, total_amount=?, currency=? WHERE id=?""", (*values, record_id))
    flash("Record updated.", "success")
    return redirect(url_for("detail", record_id=record_id))

@app.route("/history")
def history():
    q = request.args.get("q", "").strip()
    with get_db() as conn:
        if q:
            rows = conn.execute("""SELECT * FROM invoices WHERE vendor_name LIKE ? OR invoice_number LIKE ?
                OR original_filename LIKE ? ORDER BY id DESC""", (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
        else:
            rows = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
    return render_template("history.html", rows=rows, q=q)

@app.route("/export.csv")
def export_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Filename", "Type", "Vendor", "Invoice number", "Date", "Subtotal", "Tax", "Total", "Currency", "Created"])
    with get_db() as conn:
        rows = conn.execute("SELECT id, original_filename, document_type, vendor_name, invoice_number, invoice_date, subtotal, tax_amount, total_amount, currency, created_at FROM invoices ORDER BY id DESC").fetchall()
    for row in rows:
        writer.writerow(list(row))
    mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)
    return send_file(mem, mimetype="text/csv", as_attachment=True, download_name="invoice_records.csv")

@app.errorhandler(413)
def too_large(_error):
    flash(f"File too large. Maximum upload size is {MAX_UPLOAD_MB} MB.", "error")
    return redirect(url_for("index"))

@app.route("/health")
def health():
    return jsonify({"status": "ok", "ocr": "EasyOCR pretrained deep-learning model; initialized on first processing request"})

init_db()

if __name__ == "__main__":
    app.run(debug=True)
