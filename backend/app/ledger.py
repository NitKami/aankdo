"""Ledger / bill photo digitizer.

Turns a photo of a handwritten khata page, a bill or a printed invoice into
structured rows the owner can review, correct and save.
"""
from __future__ import annotations

from . import llm

LEDGER_SYSTEM = """You digitise photos of handwritten or printed business records from Indian small businesses:
bahi-khata / ledger pages, kachcha bills, invoices, stock registers. Text may be in English, Hindi (Devanagari)
or Hinglish. Read carefully and extract every line item.

Return JSON only, in this shape:
{
  "document_type": "bill" | "ledger" | "stock_register" | "other",
  "rows": [
    {"date": "YYYY-MM-DD or null", "customer": "string or null", "item": "string",
     "quantity": number or null, "unit": "string or null", "rate": number or null,
     "amount": number or null, "payment_mode": "Cash" | "UPI" | "Udhaar" | null}
  ],
  "total_on_page": number or null,
  "notes": "short note on anything unclear, in English",
  "confidence": "high" | "medium" | "low"
}
Rules:
- Translate item names to common English shop names but keep brand names (e.g. "चीनी" -> "Sugar").
- If only quantity and rate are written, compute amount = quantity * rate.
- If a date is written once at the top, apply it to every row. Dates in India are day/month/year.
- Words like "udhaar", "baaki", "khata", "due" mean payment_mode "Udhaar".
- Never invent rows. If the image is not a business record, return an empty rows list and explain in notes.
"""


def scan(image: bytes, mime_type: str) -> dict:
    data = llm.generate_json("Digitise this record.", system=LEDGER_SYSTEM, image=(image, mime_type))
    rows = []
    for r in data.get("rows") or []:
        if not isinstance(r, dict) or not r.get("item"):
            continue
        qty, rate, amount = r.get("quantity"), r.get("rate"), r.get("amount")
        if amount is None and qty is not None and rate is not None:
            try:
                amount = round(float(qty) * float(rate), 2)
            except (TypeError, ValueError):
                amount = None
        rows.append({
            "date": r.get("date"), "customer": r.get("customer"), "item": str(r["item"]).strip(),
            "quantity": qty, "unit": r.get("unit"), "rate": rate, "amount": amount,
            "payment_mode": r.get("payment_mode"),
        })
    extracted_total = round(sum(float(r["amount"] or 0) for r in rows), 2)
    page_total = data.get("total_on_page")
    return {
        "document_type": data.get("document_type", "other"),
        "rows": rows,
        "notes": data.get("notes", ""),
        "confidence": data.get("confidence", "medium"),
        "total_on_page": page_total,
        "extracted_total": extracted_total,
        # Cross-check: flags pages where the written total doesn't match the rows we read
        "total_matches": None if page_total in (None, 0) else abs(float(page_total) - extracted_total) < 1,
    }
