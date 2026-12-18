import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import app, parse_document, normalize_amount

def test_extracts_common_invoice_fields():
    sample = """ACME OFFICE SUPPLIES
Invoice No: INV-2026-014
Date: 21/10/2026
Subtotal: Rs. 1,000.00
GST: Rs. 180.00
Grand Total: Rs. 1,180.00"""
    result = parse_document(sample, "invoice_sample.txt")
    assert result["vendor_name"] == "ACME OFFICE SUPPLIES"
    assert result["invoice_number"] == "INV-2026-014"
    assert result["invoice_date"] == "21/10/2026"
    assert result["subtotal"] == "1000.00"
    assert result["tax_amount"] == "180.00"
    assert result["total_amount"] == "1180.00"

def test_amount_normalization():
    assert normalize_amount("₹ 1,234.50") == "1234.50"
    assert normalize_amount("1.234,50") == "1234.50"
    assert normalize_amount("(₹ 1,234.50)") == "-1234.50"
    assert normalize_amount("-1.234,50") == "-1234.50"

def test_document_type_receipt():
    result = parse_document("Corner Shop\nReceipt No: R123\nTotal: 25.00", "receipt.png")
    assert result["document_type"] == "Receipt"

def test_detail_template_renders_items_from_record():
    record = {
        "id": 1,
        "original_filename": "receipt.png",
        "created_at": "2026-10-26T12:00:00",
        "document_type": "Receipt",
        "vendor_name": "Corner Shop",
        "invoice_number": "R123",
        "invoice_date": "",
        "subtotal": "",
        "tax_amount": "",
        "total_amount": "25.00",
        "currency": "",
        "items": [],
        "extracted_text": "Corner Shop\nReceipt No: R123\nTotal: 25.00",
    }
    with app.test_request_context("/invoice/1"):
        rendered = app.jinja_env.get_template("detail.html").render(record=record)

    assert "0 found" in rendered
    assert "No line items confidently matched." in rendered
