from app.payment_ocr import extract_payment_amount

def test_rupee_amount():
    assert extract_payment_amount("Paid successfully\n₹ 99.00") == 99

def test_rs_amount():
    assert extract_payment_amount("Amount: Rs. 179") == 179

def test_inr_amount():
    assert extract_payment_amount("INR 249.00") == 249

def test_adjacent_label_and_amount():
    assert extract_payment_amount("Amount Paid\n399") == 399

def test_indian_digits():
    assert extract_payment_amount("₹ ৪৯৯") == 499

def test_does_not_guess_utr():
    assert extract_payment_amount("UPI transaction ID 123456789012") is None

from app.subscriptions import _extract_utr, _has_success_status


def test_success_status_is_required():
    assert _has_success_status("Payment Successful")
    assert _has_success_status("SUCCESS")
    assert not _has_success_status("Payment Pending")
    assert not _has_success_status("Payment Failed")


def test_extract_utr_only_from_labeled_transaction_reference():
    assert _extract_utr("UTR: 123456789012") == "123456789012"
    assert _extract_utr("UPI Transaction ID: abc123456789") == "ABC123456789"
    assert _extract_utr("UTR No. 123456789012") == "123456789012"
    assert _extract_utr("UPI Ref No: 123456789012") == "123456789012"
    assert _extract_utr("UTR: ১২৩৪৫৬৭৮৯০১২") == "123456789012"
    assert _extract_utr("random number 123456789012") is None
