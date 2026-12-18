# InvoiceLens — Automated Invoice & Receipt Parser

A beginner-friendly Flask web application for invoice/receipt OCR and structured field extraction. It follows the project concept in the team PPT: input document → OCR → extraction → saved records.

## Deep-learning requirement

This project uses **EasyOCR**, which runs pretrained deep-learning text detection and text recognition models. The models are downloaded automatically the first time OCR is initialized. This is a real pretrained deep-learning component; it is not a model trained by the student team from scratch.

The field parser in this version uses transparent Python patterns and heuristics after OCR. That makes the baseline easy to test and explain. OCR and field extraction are separate tasks: good OCR does not guarantee correct fields. Review and correct results in the UI.

## Features

- Upload PDF (first 10 pages) or JPG/JPEG/PNG/WEBP/BMP
- Image preprocessing: orientation correction, grayscale, contrast, resize
- Pretrained EasyOCR deep-learning OCR (CPU mode)
- Extraction of vendor, invoice number, date, subtotal, tax, total, currency, and likely line items
- Editable extraction result and raw OCR text
- SQLite history/search and CSV export
- Upload size/type checks and friendly error messages
- Unit tests for parser logic

## Requirements

- Windows 10/11, macOS, or Linux
- Python 3.10 or 3.11 recommended
- Internet connection for the first installation/model download
- 4 GB RAM minimum; 8 GB or more is preferable for OCR

## Setup on Windows / VS Code

1. Install Python 3.10/3.11 from https://www.python.org/downloads/ and enable **Add Python to PATH**.
2. Extract this ZIP.
3. Open the extracted `automated_invoice_receipt_parser` folder in VS Code.
4. Open Terminal → New Terminal.
5. Create and activate a virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt and run:

   ```bat
   .venv\Scripts\activate.bat
   ```

6. Install libraries:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

   EasyOCR depends on PyTorch, so installation can take a while. On the first OCR run, pretrained model files are downloaded and cached.

7. Start the website:

   ```powershell
   python app.py
   ```

8. Open http://127.0.0.1:5000 in your browser.
9. Upload a clear invoice/receipt scan and review the extracted fields.

## Run tests

In the project terminal (virtual environment activated):

```powershell
pytest -q
```

The parser tests do not require OCR model downloads. Expected result: 3 tests passed.

## How it works

1. **Upload:** Flask validates extension and size.
2. **PDF/image conversion:** PyMuPDF renders PDF pages; Pillow normalizes image orientation and contrast. At most 10 PDF pages are processed.
3. **Deep-learning OCR:** EasyOCR detects text regions and recognizes text.
4. **Field extraction:** regex patterns and heuristics identify common field labels and amounts.
5. **Persistence:** results and raw OCR text are stored in local SQLite.
6. **Review/export:** user can edit key fields, browse history, and export CSV.

## Architecture

```text
User / Browser
     |
     v
Flask Web UI (upload, review, history)
     |
     v
File validation + PDF/image conversion
     |
     v
Image preprocessing (Pillow)
     |
     v
EasyOCR pretrained deep-learning models
(text detection + text recognition)
     |
     v
OCR text
     |
     v
Field extraction (vendor / ID / date / amounts / items)
     |
     v
SQLite database ----> Review/edit page
     |                       |
     +-----------------------+----> CSV export
```

## Suggested demo

1. Start the app.
2. Upload a clear printed invoice.
3. Show the raw OCR output.
4. Explain that the pretrained neural OCR model recognizes the text.
5. Show the extracted fields and correct any mistakes.
6. Save corrections, open History, search the vendor, and export CSV.

## Limitations and responsible use

- OCR accuracy depends on resolution, lighting, skew, language, and print quality.
- The default model supports English. This starter project is not a guaranteed multilingual or handwriting solution.
- Field extraction uses rules and may miss unfamiliar formats. In particular, a number near the word “total” can be misread; users should verify values.
- Line-item extraction is heuristic and may be incomplete.
- PDF files are processed locally, but extracted text is saved in the local SQLite database. Do not upload confidential documents to a shared/public deployment.
- The Flask development server is for a local academic demo, not production deployment. Set a strong `SECRET_KEY`, use a production server, add authentication, and define retention/access controls before deployment.

## Troubleshooting

- **`py` is not recognized:** reinstall Python and enable PATH, or use `python` instead of `py`.
- **PowerShell activation blocked:** use `.\.venv\Scripts\activate.bat` from Command Prompt.
- **PyTorch/EasyOCR install issue:** use Python 3.10/3.11 in a fresh virtual environment, then rerun `pip install -r requirements.txt`.
- **First OCR request is slow:** expected; models may need to download and initialize.
- **No text detected:** use a sharper, brighter scan; ensure text is not cut off.
- **Port 5000 is busy:** change `app.run(debug=True, port=5001)` and open port 5001.
- **Tests fail importing EasyOCR:** confirm dependencies were installed in the same active environment.
