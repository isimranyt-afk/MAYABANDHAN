# MAYABANDHAN Quiz Question Bank Import

The Quiz API accepts admin-authenticated question batches at:

- `POST /api/admin/quiz/questions/import`
- `GET /api/admin/quiz/stats`

The import endpoint requires the existing admin session cookie. Do not expose the cookie or call this endpoint from the public client.

Send between 1 and 500 questions per request as JSON:

```json
{
  "questions": [
    {
      "category": "romance",
      "text_bn": "বাংলা প্রশ্নটি এখানে লিখুন?",
      "text_hi": "यहाँ हिंदी प्रश्न लिखें?",
      "text_en": "Write the English question here?",
      "options_bn": ["উত্তর ১", "উত্তর ২", "উত্তর ৩", "উত্তর ৪"],
      "options_hi": ["विकल्प 1", "विकल्प 2", "विकल्प 3", "विकल्प 4"],
      "options_en": ["Option 1", "Option 2", "Option 3", "Option 4"],
      "correct_index": 0
    }
  ]
}
```

Validation rules:
- Every question must have Bangla, Hindi and English text.
- Each language must have exactly four distinct, non-empty answer options.
- `correct_index` must be an integer from 0 to 3 and must point to the correct option in all three languages.
- Duplicate English question text is detected after normalization and skipped.
- The endpoint reports inserted and skipped duplicate counts.

The Quiz needs at least **7,200 active, currently eligible questions** to run five questions every ten minutes for ten days without reuse. The recommended target is **30,000**. The stats endpoint reports active count, currently eligible count, and ten-day readiness.

Do not merge/deploy the Quiz while the bank is below 7,200 eligible questions. A large bank should be imported in batches and verified before the Quiz is enabled for production.
