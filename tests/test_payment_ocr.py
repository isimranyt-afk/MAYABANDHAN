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
