# MAYABANDHAN Quiz question bank

The Quiz bank is generated and seeded automatically by the application during database initialization. No Admin Panel upload or manual point-award workflow is required.

- 7,200 localized question records are created in Bangla, Hindi, and English.
- Each question contains four localized answer options and a stored correct answer.
- All users receive the same five-question set for each ten-minute round.
- Global round reservation enforces the ten-day no-repeat window.
- A correct answer awards five points automatically; an incorrect answer awards zero.
- The question bank is independent of Referral rewards and membership badges.

The generated seed migration is idempotent and is recorded as `generated_bank_7200_v1`.
