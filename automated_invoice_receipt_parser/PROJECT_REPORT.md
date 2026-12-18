# AUTOMATED INVOICE & RECEIPT PARSER
## Project Report

**Team No.:** 21  
**Institution:** Meenakshi Sundararajan Engineering College  
**Department:** Computer Science and Engineering  
**Team members (as listed in supplied PPT):**
- Rahul B.S. — Reg. No. 243115243084
- Rakesh E. — Reg. No. 243115243087
- Navin R. — Reg. No. 243115243307

---

## Abstract

Automated Invoice and Receipt Parser is a web-based document processing system that reads invoices and receipts and extracts useful fields such as vendor name, invoice number, date, subtotal, tax, total amount, and possible purchased items. The application accepts scanned PDFs and image files, preprocesses each page, and applies EasyOCR pretrained deep-learning models for text detection and recognition. A field-extraction layer organizes recognized text into structured fields. Extracted records can be reviewed, corrected, saved in an SQLite database, searched, and exported as CSV. The system aims to reduce repetitive manual entry and improve the speed of financial document organization. Since OCR and field extraction can make mistakes, the interface supports human review before records are used.

## 1. Introduction

Invoices and receipts contain essential transaction details but are frequently received as paper documents, scans, images, or PDFs. Manually entering each field into a digital system takes time and may introduce transcription errors. Document layouts also vary between vendors. This project combines image preprocessing, pretrained deep-learning OCR, field extraction, a web interface, and a database to simplify the initial data-entry process.

## 2. Problem statement

Manual invoice and receipt processing is repetitive, slow for large volumes, and vulnerable to data-entry mistakes. OCR-only solutions may return text without identifying which text represents the vendor, invoice number, tax, or final total. A practical system should read documents, organize common fields, let users verify the results, and preserve records for later search and export.

## 3. Objectives

1. Accept common invoice and receipt image/PDF formats.
2. Improve input images through basic preprocessing.
3. use pretrained deep-learning OCR to recognize text.
4. Extract common invoice/receipt fields from OCR text.
5. Display extracted information in an editable web interface.
6. Save, search, and export processed records.
7. Test field extraction using repeatable sample cases.

## 4. Literature review

- **Optical Character Recognition (OCR):** OCR converts text visible in document images into machine-readable characters.
- **Deep-learning OCR:** Neural networks can learn visual text patterns and improve text detection/recognition compared with simple fixed templates. EasyOCR supplies pretrained deep-learning models.
- **Document layout understanding:** Layout-aware systems use the position and context of text to understand document structure. This starter version does not implement a dedicated layout-aware transformer.
- **Named Entity Recognition (NER):** NER labels text spans such as organizations, dates, or monetary values. The current baseline uses field labels and rules rather than a separately trained NER model.

## 5. Existing system

In a manual workflow, employees inspect invoices and enter the details into spreadsheets or accounting software. Basic OCR can turn document images into text, after which users or fixed rules search for values.

### Disadvantages
- High manual effort.
- Slow processing for many documents.
- Risk of transcription errors.
- Different vendor layouts make fixed rules brittle.
- Blurry scans and handwriting can reduce OCR quality.
- OCR text alone does not always reveal the meaning of each field.

## 6. Proposed system

The user uploads an image or PDF through a Flask web application. The file is validated, PDF pages are rendered to images, and image preprocessing is applied. EasyOCR's pretrained deep-learning models recognize text. Python extraction rules identify common field labels and amounts. The result page shows both the extracted fields and raw OCR text. Users can correct key values and save them to SQLite. History and CSV export support later access.

## 7. System architecture

```text
Browser / User
   -> Flask upload page
   -> File validation
   -> PDF rendering / image preprocessing
   -> EasyOCR deep-learning text detection and recognition
   -> Recognized OCR text
   -> Field extraction rules
   -> Structured fields + raw text
   -> SQLite storage
   -> Review/edit, history search, CSV export
```

## 8. Modules

### 8.1 Upload module
Accepts PDF and common image formats, checks the file extension and upload size, and generates a safe server-side filename.

### 8.2 Image preprocessing module
Corrects EXIF orientation, converts images to grayscale, increases contrast, and resizes oversized images.

### 8.3 Deep-learning OCR module
EasyOCR initializes pretrained text-detection and text-recognition neural networks. It identifies text regions and returns recognized text. CPU inference is configured for compatibility with ordinary laptops.

### 8.4 Field extraction module
Uses regular expressions and line heuristics to extract vendor, invoice number, date, subtotal, tax, total, currency, and likely line items. The rules are intentionally transparent and can be extended for more invoice formats.

### 8.5 Database module
SQLite stores the filename, extracted fields, line-item JSON, raw OCR text, and processing timestamp.

### 8.6 Review and export module
Users can correct key fields, search stored records, inspect raw OCR text, and download a CSV file.

## 9. Hardware and software requirements

**Hardware:** Modern laptop/desktop, 4 GB RAM minimum (8 GB recommended), disk space for Python packages and OCR model files.  
**Software:** Windows/macOS/Linux, Python 3.10 or 3.11, VS Code or another editor, Flask, EasyOCR/PyTorch, Pillow, PyMuPDF, NumPy, SQLite, pytest, and a modern browser.

## 10. Testing plan

| Test ID | Input/action | Expected result |
|---|---|---|
| T1 | Upload a clear JPG invoice | OCR runs and result page opens |
| T2 | Upload a PDF | Pages are rendered and OCR text is produced |
| T3 | Upload an unsupported extension | Helpful validation message |
| T4 | Upload an empty form | User is asked to choose a file |
| T5 | Extract labelled invoice fields from sample OCR text | Parser returns expected fields |
| T6 | Edit vendor/total and save | Updated values appear on the detail page |
| T7 | Search by vendor or invoice number | Matching records appear |
| T8 | Export CSV | CSV file downloads with stored records |
| T9 | Upload an unclear/blank image | No-text or processing message appears |

## 11. Evaluation

Run `pytest -q` to test the deterministic extraction functions. For OCR evaluation, collect a set of representative invoice/receipt scans and manually write ground-truth values. Compare OCR text using character error rate (CER) or word error rate (WER), and compare each extracted field using exact-match accuracy. Record document count, scan quality, field accuracy, and common error types. Do not report invented accuracy values: measure them on your actual test set.

Suggested field accuracy:

**Field accuracy (%) = (number of correctly extracted field values / total ground-truth field values) × 100**

## 12. Advantages

- Reduces repetitive typing for common fields.
- Uses a pretrained deep-learning OCR component.
- Supports multiple image formats and PDF documents.
- Gives users the option to review and correct results.
- Keeps records searchable in SQLite.
- CSV export supports spreadsheet-based workflows.
- Modular design allows later replacement of the field extraction component.

## 13. Limitations

The current field extraction layer is rule-based, not a trained invoice-field classifier. Vendor layouts, OCR errors, ambiguous amount labels, handwritten documents, and multilingual documents can reduce accuracy. A future version could fine-tune LayoutLMv3 or another document-understanding model on labelled invoice data and evaluate it against this baseline.

## 14. Future enhancement

1. Fine-tune a layout-aware document model using labelled invoice fields.
2. Add multilingual OCR and handwriting support.
3. Improve line-item table detection.
4. Add user authentication and role-based access.
5. Add duplicate invoice detection.
6. Add validation rules for subtotal + tax versus total.
7. Add encrypted storage and configurable data retention for sensitive documents.
8. Evaluate performance on a labelled dataset and report field-level metrics.

## 15. Conclusion

The project demonstrates a complete baseline web workflow for automated invoice and receipt processing. It combines pretrained deep-learning OCR with field extraction, user review, SQLite storage, search, and CSV export. It reduces repetitive data entry for common formats while keeping human verification in the loop. Testing on representative real documents is necessary to measure actual accuracy and determine which fields require more advanced document-understanding models.

## References

1. EasyOCR documentation and source: https://github.com/JaidedAI/EasyOCR
2. Flask documentation: https://flask.palletsprojects.com/
3. PyMuPDF documentation: https://pymupdf.readthedocs.io/
4. Pillow documentation: https://pillow.readthedocs.io/
5. SQLite documentation: https://www.sqlite.org/docs.html
