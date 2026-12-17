try:
    import fitz
    print("fitz available", fitz.__doc__)
except Exception as e:
    print("fitz unavailable", repr(e))
try:
    import pdfplumber
    print("pdfplumber available")
except Exception as e:
    print("pdfplumber unavailable", repr(e))
