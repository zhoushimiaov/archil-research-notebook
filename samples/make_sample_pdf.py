#!/usr/bin/env python3
"""Regenerate the brief-02 sample PDF.

The PDF is a binary, so it is not committed to the repo. Run this once
(needs reportlab) to create samples/inbox/brief-02-hillside-library.pdf
before running the agent on the samples:

    pip install reportlab
    python samples/make_sample_pdf.py

The Chinese twin of the same brief lives in samples/src/.
"""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

LINES = [
    ("Hillside Library - Concept Design Brief (sample)", True),
    ("", False),
    ("Project: Hillside Library", False),
    ("Site: terraced mid-slope platform on the south side of Qingyun Hill", False),
    ("Location: 300 m east of the south entrance of Qingyun Hill park", False),
    ("Site area: 3,400 sqm", False),
    ("Gross floor area: 2,100 sqm", False),
    ("", False),
    ("Program: Open reading area 800 sqm, 60,000 books. Children's reading", False),
    ("and community activity rooms 350 sqm. Hillside trail station and", False),
    ("viewing platform.", False),
    ("", False),
    ("Requirements:", True),
    ("- The building must follow the terraced slopes; retaining walls", False),
    ("  must not exceed 3 metres.", False),
    ("- Barrier-free access must reach every reading level.", False),
    ("- The roof must serve as public activity space.", False),
    ("", False),
    ("Schedule:", True),
    ("- Prequalification deadline: 2027-01-10", False),
    ("- Submission deadline: 2027-03-01 15:00", False),
    ("- Site visit: 2027-01-18 10:00, meet at the park south entrance", False),
]


def main() -> None:
    out = Path(__file__).parent / "inbox" / "brief-02-hillside-library.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(out), pagesize=A4)
    y = A4[1] - 72
    for text, bold in LINES:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 12 if bold else 11)
        c.drawString(72, y, text)
        y -= 20
    c.showPage()
    c.save()
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
