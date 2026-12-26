"""Robust amount extraction for payment-receipt OCR text.

Only extracts amounts tied to a currency marker or an explicit payment label;
it deliberately does not guess from arbitrary long digit strings such as UTRs.
"""
import re
from decimal import Decimal, InvalidOperation

_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯०१२३४५६७८९", "01234567890123456789")
_CURRENCY = r"(?:₹|rs\.?|inr|rupees?)"
_NUMBER = r"([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)"

def extract_payment_amount(text):
    value = str(text or "").translate(_DIGITS).replace("\u00a0", " ")
    value = value.replace("＄", "$")
    # Currency before or after the value (common PhonePe / UPI layouts).
    patterns = (
        rf"{_CURRENCY}\s*[:：-]?\s*{_NUMBER}",
        rf"{_NUMBER}\s*{_CURRENCY}",
        rf"(?:amount|paid|total|payment|transaction amount|you paid|sent)\s*[:：=-]?\s*(?:{_CURRENCY}\s*)?{_NUMBER}",
    )
    for pattern in patterns:
        match = re.search(pattern, value, re.I)
        if match:
            raw = match.group(1)
            try:
                return Decimal(raw.replace(",", "")).quantize(Decimal("0.01"))
            except InvalidOperation:
                pass

    # OCR often places the label and amount on adjacent lines. Accept a
    # bare amount only when it is on the same or immediately following line
    # as an explicit payment label, never from an arbitrary numeric line.
    lines = [re.sub(r"\s+", " ", line).strip() for line in value.splitlines()]
    for index, line in enumerate(lines):
        if re.search(r"\b(amount|paid|total|payment|you paid|sent)\b", line, re.I):
            candidate = line
            if index + 1 < len(lines):
                candidate += " " + lines[index + 1]
            match = re.search(_NUMBER, candidate)
            if match:
                try:
                    return Decimal(match.group(1).replace(",", "")).quantize(Decimal("0.01"))
                except InvalidOperation:
                    pass
    return None
